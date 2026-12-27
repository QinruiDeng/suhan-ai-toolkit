#!/usr/bin/env python3
"""Build a bounded, read-only inventory of a research repository without importing it."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import tokenize


# Specific phrases get more weight than shared terms like "agent" or "flow".
DOMAINS = {
    "Embodied AI / Robotics / VLN / VLA": "embodied ai|robotics|robot|vln|vla|vision language navigation|vision language action|habitat|manipulation|navigation",
    "3D Vision / Gaussian Splatting / NeRF": "3d vision|gaussian splatting|3dgs|nerf|radiance field|point cloud|3d reconstruction|gaussian rasterization",
    "Generative / Diffusion / Flow": "diffusion|ddpm|ddim|flow matching|rectified flow|denoising|generative|score matching|latent diffusion|flow",
    "LLM / Reasoning / Agent": "llm|llms|large language model|reasoning|chain of thought|agent|agents|tool use|llama|rag",
    "Multimodal / VLM": "multimodal|multi modal|vlm|vlms|vision language model|image text|llava|visual question answering|vqa|clip",
    "Vision Detection / Segmentation": "object detection|semantic segmentation|instance segmentation|segmentation|detection|yolo|detr|mask rcnn|bounding box",
    "RL / Control": "reinforcement learning|rl|control|ppo|dqn|actor critic|policy gradient|bellman|q learning|reward",
    "Graph / Time-Series / Tabular": "graph neural network|gnn|gcn|graph|time series|forecasting|tabular|xgboost",
    "General Deep Learning": "deep learning|pytorch|torch|tensorflow|neural network|transformer|keras",
}
GENERAL = "General Deep Learning"
CONFIG = {".yaml", ".yml", ".toml", ".json"}
RESULT = {".csv", ".json", ".jsonl", ".log"}
SKIP = {".git", ".venv", "venv", "__pycache__", "node_modules", "build", "dist", ".tox", ".cache"}
METRIC = re.compile(r"\b(?:accuracy|acc|precision|recall|f1(?:[-_]score)?|auc|auroc|mAP|AP50|m?iou|psnr|ssim|lpips|fid|bleu|rouge|perplexity|rmse|mae|mse|spl|ndtw|success[_ ]rate|reward|loss)\b", re.I)
DATASET = re.compile(r"\b(?:ImageNet|COCO|CIFAR[-_]?(?:10|100)|MNIST|ScanNet|KITTI|Habitat|R2R|Matterport3D|HM3D|nuScenes|SQuAD|MMLU|LibriSpeech|Waymo|OpenImages|ADE20K)\b", re.I)
MATH = re.compile(r"attention|(?:^|_)gat(?:e|ing)|softmax|einsum|kl_?div|(?:^|_)ode|(?:^|_)flow|diffusion|bellman|contrastive|matmul|cosine_similarity|logsumexp|cross_entropy|info_?nce|regulariz|objective|entropy|(?:^|_)normalize$", re.I)
LOSS = re.compile(r"loss|criterion", re.I)


def files(root, output):
    for directory, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        for name in sorted(names, key=lambda n: (not n.lower().startswith("readme"), n)):
            path = Path(directory, name)
            if path.suffix.lower() not in CONFIG | RESULT | {".py", ".sh", ".bash"} and not (
                    path.stem.lower() == "readme" and path.suffix.lower() in {"", ".md", ".rst", ".txt"}):
                continue
            if not path.is_symlink() and path.is_file() and path != output:
                yield path


def infer_domain(hits):
    def score(area):
        return sum((1 if k in {"flow", "agent", "control", "graph", "clip"} else 2 + k.count(" "))
                   * min(3, len(paths)) for k, paths in hits[area].items())

    specific = [area for area in DOMAINS if area != GENERAL and hits[area]]
    ranked = sorted(specific, key=score, reverse=True) or [GENERAL]
    area = ranked[0]
    terms = sorted(hits[area], key=lambda k: (-len(hits[area][k]), -len(k), k))
    evidence = Counter(p for k in terms for p in hits[area][k])
    weight = score(area)
    return dict(primary_area=area, subtopics=ranked[1:4], keywords=terms,
                confidence=round(weight / (2 + sum(map(score, ranked))), 3),
                evidence_files=sorted(evidence, key=lambda p: (-evidence[p], p)))


def expression(node):
    return ast.unparse(node)[:180]


def model_info(node, file):
    methods = {m.name: m for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
    bases = [expression(b) for b in node.bases]
    forward = methods.get("forward")
    if not forward and not any(b.split(".")[-1] in {"Module", "Model", "LightningModule", "Layer", "PreTrainedModel"} for b in bases):
        return None
    parts = []
    if "__init__" in methods:
        for stmt in ast.walk(methods["__init__"]):
            if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and isinstance(stmt.value, ast.Call):
                for target in stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]:
                    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "self":
                        parts.append(target.attr)
    ops = []
    if forward:
        for op in ast.walk(forward):
            if isinstance(op, ast.Call):
                ops.append(expression(op.func))
            elif isinstance(op, ast.BinOp):
                ops.append(type(op.op).__name__)
    return dict(name=node.name, file=file, line=node.lineno, bases=bases,
                submodules=list(dict.fromkeys(parts)), forward_ops=list(dict.fromkeys(ops)),
                forward_signature=f"forward({ast.unparse(forward.args)})" if forward else None)


def inspect_python(source, file):
    tree = ast.parse(source, filename=file)
    models, candidates, stages = [], [], []
    for node in ast.walk(tree):
        is_class = isinstance(node, ast.ClassDef)
        if not is_class and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if is_class:
            model = model_info(node, file)
            if model:
                models.append(model)
        name = node.name
        if re.match(r"^(?:preprocess|encode|decode|train|evaluate|predict|infer|postprocess|sample|forward)", name, re.I):
            stages.append(dict(name=name, file=file, line=node.lineno))
        loss = LOSS.search(name) or (is_class and any(LOSS.search(expression(b)) for b in node.bases))
        # Attribute the operation to the enclosing method, avoiding duplicate class entries.
        operations = set()
        if not is_class:
            for part in ast.walk(node):
                if isinstance(part, ast.Call):
                    function = expression(part.func)
                    if function == "unicodedata.normalize":
                        continue
                    callee = function.split(".")[-1]
                    if MATH.search(callee) or LOSS.search(callee):
                        operations.add(callee)
                elif isinstance(part, ast.BinOp) and isinstance(part.op, ast.MatMult):
                    operations.add("@")
        if not (loss or operations or MATH.search(name)):
            continue
        if loss or operations - {"softmax", "normalize", "sigmoid"}:
            presentation = "numbered_equation"
            reason = "Explicit objective or composite mathematical operation"
        elif operations or re.search("gate|softmax|normaliz", name, re.I):
            presentation = "inline_symbol"
            reason = "Local weighting or normalization"
        else:
            presentation = "prose_only"
            reason = "Name suggests a procedure without an identifiable formula"
        candidates.append(dict(name=name, file=file, line=node.lineno,
                               kind="loss" if loss else "math", recommended_presentation=presentation,
                               rationale=f"{reason}: {', '.join(sorted(operations)) or name}"))
    # Search identifiers and imports, not embedded datasets, test fixtures or keyword lists.
    symbols = [ast.get_docstring(tree) or ""]
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.alias)):
            symbols.append(node.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            symbols.append(node.module)
        elif isinstance(node, ast.Name):
            symbols.append(node.id)
        elif isinstance(node, ast.Attribute):
            symbols.append(node.attr)
    return models, candidates, stages, " ".join(symbols)


def analyze(root, max_files=400, output=None):
    root = Path(root).resolve()
    models, math, stages = [], [], []
    hits = defaultdict(lambda: defaultdict(set))
    datasets, metrics = set(), set()
    experiments = {k: [] for k in ("train_scripts", "eval_scripts", "configs", "result_files",
                                    "readme_reported_tables_or_metrics")}
    for index, path in enumerate(files(root, output)):
        if index >= max_files:
            break
        file, suffix = path.relative_to(root).as_posix(), path.suffix.lower()
        readme = path.name.lower().startswith("readme")
        try:
            if suffix == ".py":
                with tokenize.open(path) as stream:
                    content = stream.read(2_000_001)
                if len(content) > 2_000_000:
                    continue
                found, formulas, pipeline, symbols = inspect_python(content, file)
                models.extend(found)
                math.extend(formulas)
                stages.extend(pipeline)
            else:
                with path.open("rb") as stream:
                    content = stream.read(65536).decode("utf-8", "replace")
        except (OSError, ValueError, SyntaxError, RecursionError, LookupError):
            continue
        if suffix in {".py", ".sh", ".bash"}:
            for key, pattern in (("train_scripts", r"train(?:er|ing)?|pretrain|finetune|fine_tune|fit"),
                                 ("eval_scripts", r"eval(?:uate|uation)?|test|benchmark|infer(?:ence)?|predict")):
                if re.search(r"(?:^|[_.-])(?:" + pattern + r")(?:$|[_.-])", path.stem, re.I):
                    experiments[key].append(file)
        result = suffix in RESULT and (suffix != ".json" or
                 re.search(r"result|metric|prediction|score|output|eval|history|report|log", file, re.I)
                 or (METRIC.search(content) and not re.search("config|setting|param", file, re.I)))
        if result:
            experiments["result_files"].append(file)
        elif suffix in CONFIG:
            experiments["configs"].append(file)
        if readme:
            experiments["readme_reported_tables_or_metrics"].extend(
                line.strip()[:300] for line in content.splitlines()
                if line.count("|") >= 2 or METRIC.search(line))
        sample = file + "\n" + content[:65536]
        metrics.update(m.group().lower() for m in METRIC.finditer(sample.replace("_", " ")))
        datasets.update(m.group() for m in DATASET.finditer(sample.replace("_", " ")))
        if suffix in CONFIG and not result:
            datasets.update(re.findall(r"""(?im)\b(?:dataset|dataset_name|data_set)["']?\s*[:=]\s*["']?([\w./-]+)""", content))
        evidence = file + " " + symbols if suffix == ".py" else sample
        # Preserve mixed-case acronyms such as NeRF alongside split CamelCase names.
        expanded = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", evidence)
        normalized = " " + re.sub(r"[\W_]+", " ", (evidence + " " + expanded).lower()) + " "
        for area, words in DOMAINS.items():
            for term in words.split("|"):
                if " " + term + " " in normalized:
                    hits[area][term].add(file)
    experiments.update(datasets_detected=sorted(datasets), metrics_detected=sorted(metrics))
    figures = []
    if models or stages:
        components = models or stages
        figures.append(dict(figure_id="fig:architecture", kind="architecture" if models else "pipeline",
                            source_files=sorted({c["file"] for c in components}),
                            key_components=[c["name"] for c in components]))
    if experiments["result_files"]:
        figures.append(dict(figure_id="fig:results", kind="metric_comparison",
                            source_files=experiments["result_files"], key_components=sorted(metrics)))
    gaps = []
    for category, available, required in (
        ("architecture", models or stages, ["module definitions", "forward data flow"]),
        ("quantitative", experiments["result_files"] and metrics, ["metric names", "per-run results"]),
        ("qualitative", False, ["example inputs", "outputs", "ground truth"])):
        gaps.append(dict(category=category, status="candidate" if available else "needs_review",
                         rationale="Source evidence found" if available else "Insufficient evidence in scanned sources",
                         required_data=required))
    return dict(schema_version="3.0", repo_root=str(root), project_name=root.name,
                inferred_domain=infer_domain(hits), architecture_graph=dict(model_classes=models, pipeline_stages=stages),
                losses_and_math_candidates=math, figure_candidates=figures,
                existing_experiments=experiments, viz_gap_signals=gaps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_dir", type=Path)
    parser.add_argument("--out", type=Path, default=Path("repo_fact_sheet.json"))
    parser.add_argument("--max-files", type=int, default=400)
    args = parser.parse_args()
    if not args.repo_dir.is_dir() or args.max_files < 1:
        parser.error("expected a repository directory and a positive --max-files")
    try:
        sheet = analyze(args.repo_dir, args.max_files, args.out.resolve())
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(sheet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Build a bounded, read-only inventory of a research repository without importing it."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import heapq
import json
import os
from pathlib import Path
import re
import tokenize


# Specific phrases get more weight than shared terms like "agent" or "flow".
DOMAINS = {
    "Embodied AI / Robotics / VLN / VLA": "embodied ai|robotics|robot|vln|vla|vision language navigation|vision and language navigation|vision language action|habitat|manipulation|navigation|grasp|mujoco|isaac|uav|drone|citynav|waypoint|navgym|aerial navigation|r2r|airsim|maniskill|sim2real",
    "3D Vision / Gaussian Splatting / NeRF": "3d vision|gaussian splatting|3dgs|nerf|radiance field|point cloud|3d reconstruction|gaussian rasterization",
    "Generative / Diffusion / Flow": "diffusion|ddpm|ddim|dpm|sd3|dit|flow matching|rectified flow|denoising|generative|score matching|latent diffusion|flow",
    "LLM / Reasoning / Agent": "llm|llms|large language model|reasoning|chain of thought|agent|agents|tool use|llama|rag",
    "Multimodal / VLM": "multimodal|multi modal|vlm|vlms|vision language model|image text|llava|visual question answering|vqa|clip",
    "Vision Detection / Segmentation": "object detection|semantic segmentation|instance segmentation|segmentation|detection|yolo|detr|mask rcnn|bounding box",
    "RL / Control": "reinforcement learning|rl|control|grpo|ppo|rlhf|dqn|actor critic|policy gradient|bellman|q learning|reward|rewards|advantage|advantages",
    "Graph / Time-Series / Tabular": "graph neural network|gnn|gcn|graph|time series|forecasting|tabular|xgboost",
    "General Deep Learning": "deep learning|pytorch|torch|tensorflow|neural network|transformer|keras|ema|lora",
}
GENERAL = "General Deep Learning"
CONFIG = {".yaml", ".yml", ".toml", ".json", ".ini", ".cfg"}
CONFIG_DIRS = {"config", "configs", "conf"}
DATASET_DIRS = {"dataset", "datasets"}
DATASET_HELPERS = set("__init__ base utils common transforms registry builder sampler collate dataset datasets "
                      "misc helpers factory loader dataloader wrapper config constants types "
                      "episode episodes generate generator trajectory trajectories mturk_trajectory "
                      "preprocess prepare download split splits parser reader writer io schema record records "
                      "annotation annotations benchmark eval evaluate metrics metric vis visualize visualization".split())
NON_RESULTS = DATASET_DIRS | {"data", "test_cases", "tests", "assets", "examples", "data_examples", "data_jsonl"}
NON_RESULT_NAMES = {"mapping.json", "example.json", "sample.json", "demo.json", "schema.json",
                    "package.json", "tsconfig.json"}
VENDOR_CONTAINERS = {"third_party", "thirdparty", "vendor", "external", "extern", "submodules", "deps"}
VENDOR_FRAMEWORKS = ("llama-factory", "llamafactory", "open-r1", "open_r1", "transformers", "diffusers",
                     "mmcv", "mmdetection", "mmsegmentation", "verl", "megatron", "deepspeed", "detectron2",
                     "accelerate", "peft", "trl", "vllm", "sglang", "ultralytics")
VENDOR_PATCH_SUFFIXES = ("_patch", "-patch", "_wrapper", "-wrapper", "_adapter", "-adapter",
                         "_utils", "-utils", "_plugin", "-plugin")
RESULT = {".csv", ".json", ".jsonl", ".log"}
SKIP = {".git", ".venv", "venv", "__pycache__", "node_modules", "build", "dist", ".tox", ".cache",
        "tmp", ".ask-sol"}
METRIC = re.compile(r"\b(?:accuracy|acc|precision|recall|f1(?:[-_]score)?|auc|auroc|mAP|AP50|m?iou|psnr|ssim|lpips|fid|bleu|rouge|perplexity|rmse|mae|mse|spl|ndtw|success[_ ]rate|reward|loss)\b", re.I)
DATASET = re.compile(r"\b(?:ImageNet|COCO|CIFAR[-_]?(?:10|100)|MNIST|ScanNet|KITTI|Habitat|R2R|Matterport3D|HM3D|nuScenes|SQuAD|MMLU|LibriSpeech|Waymo|OpenImages|ADE20K)\b", re.I)
MATH = re.compile(r"attention|(?:^|_)gat(?:e|ing)|softmax|einsum|kl_?div|(?:^|_)ode|(?:^|_)flow|diffusion|bellman|contrastive|matmul|cosine_similarity|logsumexp|cross_entropy|info_?nce|regulariz|objective|entropy|(?:^|_)normalize$", re.I)
LOSS = re.compile(r"loss|criterion", re.I)
MATH_TARGET = re.compile(r"loss|objective|kl|advantage|policy|(?:positive|negative)_prediction|reward|ema|gate|attn|score|velocity", re.I)
MATH_CALL = re.compile(r"mean|sum|std|var|norm|min|max|exp|log|pow|clamp|where|sign|sigmoid|update|compute_\w+|calculate_\w+", re.I)
HELPER = re.compile(r"__init__|transform|resize|normalize|preprocess|collate|load|save|plot|log", re.I)
VIZ = {
    "pareto_efficiency": (r"pareto|efficiency|(?:latency|flops|throughput) vs (?:accuracy|quality)",
                          ["per-model accuracy or quality", "matched latency, FLOPs or memory"]),
    "ablation_breakdown": (r"ablat(?:e|ion)s?|component breakdown",
                           ["component toggles", "baseline and variant metrics"]),
    "feature_or_attention_viz": (r"(?:feature|attention|attn) (?:maps?|viz|visualization|heatmaps?)|grad cam",
                                 ["sample inputs", "layer features or attention weights"]),
    "failure_case_analysis": (r"failure (?:cases?|analysis)|error analysis|failed examples",
                              ["failed predictions", "reference targets", "error types"]),
    "sensitivity_curve": (r"sensitivity|(?:parameter|hyperparameter|param|hp) sweep|sweep",
                          ["varied parameter values", "scores at fixed settings"]),
    "scaling_or_convergence": (r"scaling(?! (?:factor|coefficient|constant))|convergence|(?:training|learning|loss|train) curves?|training history",
                               ["steps or resource budgets", "corresponding loss or validation scores"]),
    "qualitative_comparison": (r"qualitative|side by side|(?:sample|image|prediction) comparison",
                               ["shared inputs", "baseline outputs", "method outputs"]),
}


def _matches_vendor_name(name):
    lower = name.lower()
    if any(lower == c or lower.startswith((c + "-", c + "_")) for c in VENDOR_CONTAINERS):
        return True
    if lower.endswith(VENDOR_PATCH_SUFFIXES):
        return False
    return any(lower == fw or lower.startswith((fw + "-", fw + "_")) for fw in VENDOR_FRAMEWORKS)


def detect_vendored_dirs(root):
    root = Path(root)
    found = []
    for directory, dirs, names in os.walk(root):
        path = Path(directory)
        relative = path.relative_to(root)
        if relative.parts:
            markers = {"setup.py", "setup.cfg", "pyproject.toml", ".git"}
            package = bool(markers.intersection(names) or ".git" in dirs)
            is_patch = path.name.lower().endswith(VENDOR_PATCH_SUFFIXES)
            if _matches_vendor_name(path.name) or (
                    not is_patch and package
                    and any(n.upper().startswith("LICENSE") and (path / n).is_file() for n in names)):
                found.append(relative.as_posix())
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")] if len(relative.parts) < 2 else []
    return sorted(found)


def _is_vendored(file, vendored):
    parts = Path(file).parts[:-1]
    if vendored is None:
        return any(_matches_vendor_name(part) for part in parts[:2])
    return any("/".join(parts[:i]) in vendored for i in range(1, min(2, len(parts)) + 1))


def _walk_files(root, output, datasets=None, exclude=()):
    for directory, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith(".")
                         and Path(directory, d) not in exclude)
        if datasets is not None and Path(directory).name.lower() in DATASET_DIRS:
            datasets.update(d for d in dirs if not Path(directory, d).is_symlink())
        for name in sorted(names, key=lambda n: (not n.lower().startswith("readme"), n)):
            path = Path(directory, name)
            if path.suffix.lower() not in CONFIG | RESULT | {".py", ".sh", ".bash"} and not (
                    path.stem.lower() == "readme" and path.suffix.lower() in {"", ".md", ".rst", ".txt"}):
                continue
            if not path.is_symlink() and path.is_file() and path != output:
                yield path


def files(root, output, datasets=None, max_files=400, vendored=None):
    if max_files <= 0:
        return
    root = Path(root)
    vendored = detect_vendored_dirs(root) if vendored is None else vendored
    # Traverse each vendored tree once, even when a nested package was also detected.
    roots = [root / d for d in vendored if Path(d).parent.as_posix() not in vendored]
    remaining = max_files
    task_terms = set()
    for path in _walk_files(root, output, datasets, set(roots)):
        yield path
        remaining -= 1
        if remaining <= 0:
            return
        if roots:
            task_terms.update(re.findall(r"[a-z][a-z0-9]{3,}", path.stem.lower()))

    if not roots:
        return
    task_terms.difference_update({"train", "test", "eval", "main", "init", "config", "utils", "model"})
    task_terms.update(DOMAINS["Embodied AI / Robotics / VLN / VLA"].split("|"))

    def priority(path):
        stem = path.stem.lower()
        script = path.suffix.lower() == ".py" and stem != "__init__"
        example = any(p.lower() in {"examples", "tests", "test"} for p in path.relative_to(root).parts)
        task = any(t in task_terms for t in re.findall(r"[a-z][a-z0-9]+", stem))
        return (not script, not task, example or stem.startswith("test_"), path)

    candidates = (p for directory in roots for p in _walk_files(directory, output))
    yield from heapq.nsmallest(min(remaining, 120, max_files // 3), candidates, key=priority)


def path_weight(file, vendored=None):
    if _is_vendored(file, vendored):
        return 0.15
    path = Path(file.lower())
    if re.search(r"scorer|metric|eval|test|util", path.as_posix()):
        return 0.5
    if (any(part.startswith(("train", "solver", "agent", "policy")) for part in path.parts)
            or set(path.parts[:-1]) & ({"scripts", "models", "core"} | CONFIG_DIRS)):
        return 1.5
    return 1


def infer_domain(hits, vendored=None):
    weights = {p: path_weight(p, vendored) for terms in hits.values() for paths in terms.values() for p in paths}

    # Cap repeated signals at the three strongest files, independent of traversal order.
    def support(paths):
        return sum(sorted((weights[p] for p in paths), reverse=True)[:3])

    def score(area):
        return sum((1 if k in {"flow", "agent", "control", "graph", "clip"} else 2 + k.count(" "))
                   * support(paths) for k, paths in hits[area].items())

    specific = [area for area in DOMAINS if area != GENERAL and hits[area]]
    ranked = sorted(specific, key=score, reverse=True) or [GENERAL]
    area = ranked[0]
    terms = sorted(hits[area], key=lambda k: (-support(hits[area][k]), -len(k), k))
    evidence = Counter(p for k in terms for p in hits[area][k])
    share = score(area) / (2 + sum(map(score, ranked)))
    return dict(primary_area=area, subtopics=ranked[1:4], keywords=terms,
                confidence="high" if share >= 0.65 else "medium" if share >= 0.4 else "low",
                evidence_files=sorted(evidence, key=lambda p: (-weights[p] * evidence[p], p)))


def expression(node):
    return ast.unparse(node)[:180]


class ForwardOperationVisitor(ast.NodeVisitor):
    """Record calls and operators after their operands have been evaluated."""

    def __init__(self):
        self.operations = []

    def visit_Call(self, node):
        self.generic_visit(node)
        self.operations.append(expression(node.func))

    def visit_BinOp(self, node):
        self.generic_visit(node)
        self.operations.append(type(node.op).__name__)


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
        visitor = ForwardOperationVisitor()
        visitor.visit(forward)
        ops.extend(visitor.operations)
    return dict(name=node.name, file=file, line=node.lineno, bases=bases,
                submodules=list(dict.fromkeys(parts)), forward_ops=list(dict.fromkeys(ops)),
                forward_signature=f"forward({ast.unparse(forward.args)})" if forward else None)


def scope_nodes(node):
    """Keep nested definitions separate so each operation has a single owner."""
    for child in ast.iter_child_nodes(node):
        if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            yield child
            yield from scope_nodes(child)


def math_targets(stmt):
    if isinstance(stmt, ast.Assign):
        targets = stmt.targets
    else:
        targets = [stmt.target]
    if not isinstance(stmt, ast.AugAssign) and not isinstance(stmt.value, (ast.BinOp, ast.UnaryOp, ast.Call, ast.IfExp)):
        return
    for target in targets:
        for part in ast.walk(target):
            if not isinstance(part, (ast.Name, ast.Attribute)) or not isinstance(part.ctx, ast.Store):
                continue
            name = part.id if isinstance(part, ast.Name) else part.attr
            if not MATH_TARGET.search(name) or name.endswith(("_path", "_filepath", "_fn", "_metadata")):
                continue
            # Score/reward collection and EMA construction alone do not describe a formula.
            if (isinstance(stmt.value, ast.Call) and not isinstance(stmt, ast.AugAssign)
                    and re.search(r"score|reward|ema", name, re.I) and not LOSS.search(name)):
                callee = expression(stmt.value.func).split(".")[-1]
                if not (MATH.search(callee) or MATH_CALL.fullmatch(callee)
                        or any(isinstance(n, ast.BinOp) for n in ast.walk(stmt.value))):
                    continue
            yield name


def inspect_python(source, file):
    tree = ast.parse(source, filename=file)
    models, candidates, stages = [], [], []
    for node in ast.walk(tree):
        is_class = isinstance(node, ast.ClassDef)
        if not is_class and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Module)):
            continue
        if is_class:
            model = model_info(node, file)
            if model:
                models.append(model)
        name = "<module>" if node is tree else node.name
        if re.match(r"^(?:preprocess|encode|decode|train|evaluate|predict|infer|postprocess|sample|forward)", name, re.I):
            stages.append(dict(name=name, file=file, line=node.lineno))
        if HELPER.search(name):
            continue
        loss = LOSS.search(name) or (is_class and any(LOSS.search(expression(b)) for b in node.bases))
        # Attribute the operation to the enclosing method, avoiding duplicate class entries.
        operations = set()
        if not is_class:
            for part in scope_nodes(node):
                if isinstance(part, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
                    operations.update(math_targets(part))
                elif node is tree:
                    continue
                elif isinstance(part, ast.Call):
                    function = expression(part.func)
                    if function == "unicodedata.normalize":
                        continue
                    callee = function.split(".")[-1]
                    if MATH.search(callee) or LOSS.search(callee):
                        operations.add(callee)
                elif isinstance(part, ast.BinOp) and isinstance(part.op, ast.MatMult):
                    operations.add("@")
        if any(LOSS.search(op) for op in operations):
            loss = True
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
        candidates.append(dict(name=name, file=file, line=1 if node is tree else node.lineno,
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


def _is_dataset_python_module(source):
    """Return True if a datasets/*.py file defines or registers a dataset (or is an empty stub)."""
    if not source.strip():
        return True
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            bases = [expression(b).lower() for b in node.bases]
            methods = {m.name for m in node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
            if (any("dataset" in b for b in bases) or "dataset" in node.name.lower()
                    or ("__getitem__" in methods and "__len__" in methods) or "sample_episode" in methods):
                return True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if re.search(r"(?:load|build|get|make)_.*dataset|sample_episode", node.name, re.I):
                return True
    return False


def analyze(root, max_files=400, output=None):
    root = Path(root).resolve()
    models, math, stages = [], [], []
    hits = defaultdict(lambda: defaultdict(set))
    datasets, metrics = set(), set()
    experiments = {k: [] for k in ("train_scripts", "eval_scripts", "configs", "result_files",
                                    "readme_reported_tables_or_metrics")}
    viz_sources = {}
    vendored = detect_vendored_dirs(root)
    vendor_set = set(vendored)
    for path in files(root, output, datasets, max_files, vendored):
        file, suffix = path.relative_to(root).as_posix(), path.suffix.lower()
        vendor = _is_vendored(file, vendor_set)
        folders = set(Path(file.lower()).parts[:-1])
        config_path = bool(folders & CONFIG_DIRS) or "config" in path.stem.lower()
        python_config = suffix == ".py" and config_path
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
        if (not vendor and suffix == ".py" and folders & DATASET_DIRS
                and path.stem.lower() not in DATASET_HELPERS and _is_dataset_python_module(content)):
            datasets.add(path.stem.lower())
        if suffix in {".py", ".sh", ".bash"}:
            for key, pattern in (("train_scripts", r"train(?:er|ing)?|pretrain|finetune|fine_tune|fit"),
                                 ("eval_scripts", r"eval(?:uate|uation)?|test|benchmark|infer(?:ence)?|predict")):
                if re.search(r"(?:^|[_.-])(?:" + pattern + r")(?:$|[_.-])", path.stem, re.I):
                    experiments[key].append(file)
        eligible = not vendor and path.name.lower() not in NON_RESULT_NAMES and not folders & NON_RESULTS
        result = eligible and suffix in RESULT and (
            suffix != ".json" or (not config_path and (
                re.search(r"result|metric|prediction|score|output|eval|history|report|log", file, re.I)
                or (METRIC.search(content) and not re.search("setting|param", file, re.I)))))
        if result:
            experiments["result_files"].append(file)
        elif python_config or suffix in CONFIG:
            experiments["configs"].append(file)
        if readme and not vendor:
            experiments["readme_reported_tables_or_metrics"].extend(
                line.strip()[:300] for line in content.splitlines()
                if line.count("|") >= 2 or METRIC.search(line))
        sample = file + "\n" + content[:65536]
        if not vendor:
            metrics.update(m.group().lower() for m in METRIC.finditer(sample.replace("_", " ")))
            datasets.update(m.group() for m in DATASET.finditer(sample.replace("_", " ")))
            if suffix in CONFIG and not result:
                names = re.findall(r"""(?im)\b(?:dataset|dataset_name|data_set)["']?\s*[:=]\s*["']?([^\s'",}\]]+)""", content)
                datasets.update(n for n in names if re.fullmatch(r"[\w-]+(?:[./][\w-]+)*", n)
                                and Path(n).suffix.lower() not in CONFIG)
        evidence = file + " " + symbols if suffix == ".py" and not python_config else sample
        # Preserve mixed-case acronyms such as NeRF alongside split CamelCase names.
        expanded = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", evidence)
        normalized = " " + re.sub(r"[\W_]+", " ", (evidence + " " + expanded).lower()) + " "
        if not vendor and not readme and not folders & NON_RESULTS:
            for category, (pattern, _) in VIZ.items():
                if category not in viz_sources and re.search(r"\b(?:" + pattern + r")\b", normalized):
                    viz_sources[category] = file
            if result:
                fields = set(normalized.split())
                if fields & {"latency", "flops", "throughput"} and fields & {"accuracy", "acc", "fid", "psnr", "quality"}:
                    viz_sources.setdefault("pareto_efficiency", file)
                if fields & {"step", "epoch", "iteration"} and METRIC.search(normalized):
                    viz_sources.setdefault("scaling_or_convergence", file)
        for area, words in DOMAINS.items():
            for term in words.split("|"):
                if " " + term + " " in normalized:
                    # Singular and plural spellings are one signal per file.
                    key = term[:-1] if term in {"advantages", "rewards"} else term
                    hits[area][key].add(file)
    # Files arrive project-first. Keep at most five secondary examples per populated list.
    for entries in (models, math, stages):
        first_vendor = next((i for i, item in enumerate(entries) if _is_vendored(item["file"], vendor_set)), None)
        if first_vendor:
            del entries[first_vendor + 5:]
    unique = {name.casefold(): name for name in sorted(datasets)}
    experiments.update(datasets_detected=sorted(unique.values()), metrics_detected=sorted(metrics))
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
    for category, (_, required) in VIZ.items():
        source = viz_sources.get(category)
        topic = category.replace("_", " ")
        gaps.append(dict(category=category, status="present_in_repo" if source else "missing_recommended",
                         rationale=(f"Found {topic} evidence in {source}" if source else
                                    f"No {topic} script, configuration or result found. Collect " + ", ".join(required)),
                         required_data=required))
    return dict(schema_version="3.1", repo_root=str(root), project_name=root.name, vendored_dirs_detected=vendored,
                inferred_domain=infer_domain(hits, vendor_set), architecture_graph=dict(model_classes=models, pipeline_stages=stages),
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

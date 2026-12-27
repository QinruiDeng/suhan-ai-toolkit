#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import repo_analyzer as analyzer


class RepoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_ast_no_execution_or_imports(self):
        self.put("broken.py", "class Oops(")
        self.put("net.py", """raise RuntimeError("must not run")
class Encoder(nn.Module):
    def __init__(self, channels):
        self.proj: nn.Module = nn.Linear(channels, 2)
    def forward(self, x, mask=None):
        return self.proj(x) @ x
class RankingLoss(nn.Module):
    def forward(self, x):
        return F.kl_div(x, x)
def contrastive_loss(x):
    return torch.einsum('i,i->', x, x)
def gate(x):
    return x.softmax(-1)
def diffusion_schedule():
    pass
def unrelated():
    return 'attention'
""")
        self.put("bad_encoding.py", "# coding: no_such_codec\n")
        sheet = analyzer.analyze(self.root)
        net = sheet["architecture_graph"]["model_classes"][0]
        self.assertEqual((net["name"], net["file"], net["line"]), ("Encoder", "net.py", 2))
        self.assertEqual(net["bases"], ["nn.Module"])
        self.assertEqual(net["submodules"], ["proj"])
        self.assertIn("self.proj", net["forward_ops"])
        self.assertIn("mask=None", net["forward_signature"])
        self.assertTrue(sheet["architecture_graph"]["pipeline_stages"])
        candidates = {c["name"]: c for c in sheet["losses_and_math_candidates"]}
        self.assertEqual(candidates["RankingLoss"]["kind"], "loss")
        self.assertIn("einsum", candidates["contrastive_loss"]["rationale"])
        self.assertEqual(candidates["contrastive_loss"]["recommended_presentation"], "numbered_equation")
        self.assertEqual(candidates["gate"]["recommended_presentation"], "inline_symbol")
        self.assertEqual(candidates["diffusion_schedule"]["recommended_presentation"], "prose_only")
        self.assertNotIn("unrelated", candidates)
        self.assertEqual(sheet["figure_candidates"][0]["source_files"], ["net.py"])

    def test_nested_forward_calls_are_postorder(self):
        self.put("nested.py", """class Nested(nn.Module):
    def forward(self, x):
        return decode(encode(x))
""")
        model = analyzer.analyze(self.root)["architecture_graph"]["model_classes"][0]
        self.assertEqual(model["forward_ops"], ["encode", "decode"])

    def test_tmp_and_hidden_review_directories_are_excluded_from_results(self):
        self.put("tmp/eval.json", "accuracy")
        self.put(".ask-sol/eval.json", "accuracy")
        self.put(".git/eval.json", "accuracy")
        self.put("results/eval.json", "accuracy")
        self.assertEqual(analyzer.analyze(self.root)["existing_experiments"]["result_files"], ["results/eval.json"])

    def test_domains_and_evidence(self):
        for phrase, area in (("VLN VLA", "Embodied"), ("Gaussian Splatting", "3D Vision"),
                             ("NeRF", "3D Vision"), ("flow_matching", "Generative"), ("chain-of-thought", "LLM"),
                             ("llava", "Multimodal"), ("ObjectDetection", "Vision Detection"),
                             ("PPO", "RL"), ("time-series", "Graph"), ("PyTorch", "General")):
            with self.subTest(phrase=phrase):
                self.put("README.md", phrase)
                d = analyzer.analyze(self.root)["inferred_domain"]
                self.assertTrue(d["primary_area"].startswith(area), d)
                self.assertEqual(d["evidence_files"], ["README.md"])
                self.assertTrue(d["keywords"])
                self.assertIn(d["confidence"], {"high", "medium", "low"})

    def test_weighted_core_and_scorers(self):
        for path in ("train_sd3.py", "trainer.py", "scripts/run.py", "models/net.py", "core/run.py",
                     "config/base.py", "solver_ode.py", "agent.py", "policy_net.py"):
            self.assertEqual(analyzer.path_weight(path), 1.5)
        for path in ("scripts/evaluation.py", "clip_scorer.py", "tests/run.py", "metric.py", "utils.py"):
            self.assertEqual(analyzer.path_weight(path), 0.5)
        for i in range(7):
            self.put(f"clip_scorer_{i}.py", "import vlm, multimodal, clip")
        self.put("scripts/train_sd3.py", "import rectified_flow, grpo")
        domain = analyzer.analyze(self.root)["inferred_domain"]
        self.assertEqual(domain["primary_area"], "Generative / Diffusion / Flow")
        self.assertIn("RL / Control", domain["subtopics"])
        self.assertIn("sd3", domain["keywords"])
        self.assertIn("rectified flow", domain["keywords"])

    def test_configs_dataset_directories_and_excluded_results(self):
        configs = ["config/base.py", "config/nft.py", "src/configs/net.py", "conf/a.py",
                   "run_config.py", "params.ini", "params.cfg", "configs/metrics.json"]
        for name in configs:
            self.put(name, "")
        for folder in ("dataset", "datasets", "data", "test_cases", "tests", "assets", "examples"):
            self.put(f"src/{folder}/test_metadata.jsonl", "")
            self.put(f"src/{folder}/scores.csv", "")
        for folder in ("dataset/geneval", "dataset/ocr", "datasets/pickscore", "datasets/drawbench",
                       "dataset/.hidden", "dataset/__pycache__", "dataset/ocr/nested"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.put("dataset/geneval/train_metadata.jsonl", "")
        self.put("results/eval.jsonl", "")
        exp = analyzer.analyze(self.root)["existing_experiments"]
        self.assertCountEqual(exp["configs"], configs)
        self.assertEqual(exp["result_files"], ["results/eval.jsonl"])
        self.assertEqual(exp["datasets_detected"], ["drawbench", "geneval", "ocr", "pickscore"])

    def test_inline_training_math_grouped_by_scope(self):
        names = ("policy_loss", "positive_x0_loss", "negative_x0_loss", "kl_div_loss", "advantages",
                 "positive_prediction", "implicit_negative_prediction", "objective", "reward", "ema",
                 "gate", "attn", "score", "velocity")
        source = "def main(x):\n" + "".join(f"    {name} = x * x\n" for name in names)
        source += """    policy_loss += x
    def inner():
        kl: float = x.mean()
    def get_image_transform():
        return cross_entropy(x)
"""
        self.put("scripts/train_dit.py", source)
        found = analyzer.analyze(self.root)["losses_and_math_candidates"]
        self.assertEqual([c["name"] for c in found], ["main", "inner"])
        self.assertEqual(found[0]["recommended_presentation"], "numbered_equation")
        self.assertEqual(found[0]["kind"], "loss")
        self.assertCountEqual(found[0]["rationale"].split(": ")[1].split(", "), names)
        self.assertIn("kl", found[1]["rationale"])

    def test_helpers_never_numbered(self):
        helpers = ("__init__", "get_image_transform", "resize", "normalize", "preprocess", "collate",
                   "load_weights", "save", "plot_scores", "log_metrics")
        self.put("train.py", "".join(f"def {name}(x):\n    loss = F.cross_entropy(x)\n" for name in helpers))
        for c in analyzer.analyze(self.root)["losses_and_math_candidates"]:
            self.assertEqual(c["recommended_presentation"], "prose_only")

    def test_visualization_contract_and_evidence(self):
        sources = {"pareto_efficiency": "results/pareto.csv", "ablation_breakdown": "config/ablation.yaml",
                   "feature_or_attention_viz": "scripts/attention_maps.py", "failure_case_analysis": "failures.py",
                   "sensitivity_curve": "run_sweep.sh", "scaling_or_convergence": "logs/convergence.jsonl",
                   "qualitative_comparison": "qualitative.py"}
        self.put("README.md", "Plan: ablation, scaling and qualitative comparisons.")
        self.put("dataset/pareto.csv", "latency,accuracy")
        self.put("pipeline.py", "def decode(x): return x / config.scaling_factor")
        missing = analyzer.analyze(self.root)["viz_gap_signals"]
        self.assertCountEqual([g["category"] for g in missing], sources.keys())
        for g in missing:
            self.assertEqual(g["status"], "missing_recommended")
            self.assertTrue(g["rationale"] and g["required_data"])
        for name in sources.values():
            self.put(name, "def failure_case_analysis(): pass" if name == "failures.py" else "")
        for g in analyzer.analyze(self.root)["viz_gap_signals"]:
            self.assertEqual(g["status"], "present_in_repo", g)
            self.assertIn(sources[g["category"]], g["rationale"])
            self.assertTrue(g["required_data"])

    def test_visualization_from_result_columns(self):
        self.put("results.csv", "model,accuracy,latency\nA,0.92,4.1\nB,0.89,3.9\n")
        self.put("metrics.jsonl", '{"epoch": 1, "loss": 0.25}\n')
        gaps = analyzer.analyze(self.root)["viz_gap_signals"]
        self.assertEqual({g["category"] for g in gaps if g["status"] == "present_in_repo"},
                         {"pareto_efficiency", "scaling_or_convergence"})

    def test_model_name_evidence_without_fixture_strings(self):
        self.put("model.py", "class NeRFRenderer(nn.Module): pass\nfixture = 'VLN VLA robot'\n")
        domain = analyzer.analyze(self.root)["inferred_domain"]
        self.assertEqual(domain["keywords"], ["nerf"])
        self.assertEqual(domain["evidence_files"], ["model.py"])

    def test_non_math_helpers(self):
        self.put("utils.py", "import unicodedata\n"
                            "def normalized(title): return unicodedata.normalize('NFKC', title).lower()\n"
                            "def aggregate_workflow(names): return list(map(normalized, names))\n"
                            "def main():\n"
                            "    scores = defaultdict(list)\n"
                            "    scores_filepath = os.path.join(folder, filename)\n"
                            "    scorer = ImageScorer()\n"
                            "    reward_tensor = torch.as_tensor(values).float()\n"
                            "    all_scores, _ = scoring_fn(images, prompts)\n"
                            "    rewards_future = executor.submit(reward_fn)\n")
        self.assertFalse(analyzer.analyze(self.root)["losses_and_math_candidates"])

    def test_inventory_and_bounded_result_reads(self):
        self.put("README.md", "| Model | PSNR |\n| Ours | 28 |")
        for path in ("train.py", "run_eval.sh", "cfg.json", "params.toml", "results/score.json",
                     "run.log", "test.jsonl", "large.ckpt", "model.safetensors"):
            self.put(path, "")
        self.put("config.yaml", "dataset: MyData\n")
        self.put("out.csv", "SSIM,accuracy\n" + "0" * 70000 + "\nperplexity")
        original = Path.open

        def guard(path, *args, **kwargs):
            self.assertNotIn(path.suffix, (".ckpt", ".safetensors"))
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", guard):
            sheet = analyzer.analyze(self.root)
        exp = sheet["existing_experiments"]
        self.assertEqual(exp["train_scripts"], ["train.py"])
        self.assertEqual(exp["eval_scripts"], ["run_eval.sh"])
        self.assertEqual(exp["datasets_detected"], ["MyData"])
        self.assertEqual(len(exp["configs"]), 3)
        self.assertEqual(len(exp["result_files"]), 4)
        self.assertTrue(exp["readme_reported_tables_or_metrics"])
        self.assertEqual(exp["metrics_detected"], ["accuracy", "psnr", "ssim"])
        self.assertTrue(sheet["viz_gap_signals"])

    def test_budget_skip_symlinks_and_fallback(self):
        self.put(".venv/agent.py", "class X(nn.Module): pass")
        target = self.put("b.py", "class X(nn.Module): pass")
        (self.root / "0.py").symlink_to(target)
        self.put("a.py", "pass")
        data = analyzer.analyze(self.root, max_files=1)
        self.assertFalse(data["architecture_graph"]["model_classes"])
        self.assertEqual(data["inferred_domain"]["primary_area"], "General Deep Learning")
        self.assertEqual(len(analyzer.analyze(self.root)["architecture_graph"]["model_classes"]), 1)

    def test_vendored_detection_depth_names_and_package_markers(self):
        expected = ["LLaMA-Factory", "src/Open-R1-tools", "src/third_party", "VeNdOr"]
        for folder in expected + ["one/two/transformers", "src/mytransformers"]:
            self.put(folder + "/module.py", "")
        for index, marker in enumerate(("setup.py", "setup.cfg", "pyproject.toml", ".git")):
            folder = f"pkg{index}"
            self.put(f"{folder}/{marker}", "")
            self.put(f"{folder}/LICENSE.md", "")
            expected.append(folder)
        self.put("setup.py", "")
        self.put("LICENSE", "")
        self.put("src/setup.py", "")
        self.put("assets/LICENSE", "")
        self.put("nested/.git/config", "")
        self.put("nested/license.txt", "")
        expected.append("nested")
        self.assertEqual(analyzer.detect_vendored_dirs(self.root), sorted(expected))
        self.assertEqual(analyzer.path_weight("nested/train.py", expected), 0.15)
        self.assertEqual(analyzer.path_weight("src/Open-R1-tools/core/run.py"), 0.15)
        self.assertEqual(analyzer.path_weight("one/two/transformers/model.py"), 1)

    def test_project_first_budget_and_task_priority(self):
        for i in range(305):
            self.put(f"LLaMA-Factory/examples/template{i}.yaml", "model: llama")
        for i in range(12):
            self.put(f"LLaMA-Factory/src/a{i}.py", "import llm, reasoning")
        task = self.put("open-r1-multimodal/src/grpo_jsonl_citynav.py", "import llm")
        owned = [self.put(p, "import drone, vln, uav, waypoint") for p in
                 ("eval.py", "gsamllavanav/z.py", "navgym/agent.py")]
        for limit, expected in ((2, 2), (3, 3), (4, 4), (9, 6), (400, 123)):
            paths = list(analyzer.files(self.root, None, max_files=limit))
            self.assertEqual(len(paths), expected)
            self.assertEqual(paths[:3], owned[:limit])
            if limit > 3:
                self.assertEqual(paths[3], task)
        sheet = analyzer.analyze(self.root, max_files=9)
        self.assertEqual(sheet["inferred_domain"]["primary_area"], "Embodied AI / Robotics / VLN / VLA")
        self.assertIn("eval.py", sheet["existing_experiments"]["eval_scripts"])

    def test_navigation_phrases_and_framework_prefixes(self):
        for keyword in ("UAV", "drone", "VLN", "CityNav", "waypoint", "NavGym", "aerial navigation",
                        "vision-and-language navigation", "R2R", "AirSim", "Habitat", "ManiSkill", "sim2real"):
            with self.subTest(keyword=keyword):
                self.put("README.md", keyword)
                domain = analyzer.analyze(self.root)["inferred_domain"]
                self.assertEqual(domain["primary_area"], "Embodied AI / Robotics / VLN / VLA")
        for prefix in ("thirdparty external extern submodules deps llamafactory open_r1 transformers diffusers "
                       "mmcv mmdetection mmsegmentation verl megatron deepspeed detectron2 accelerate peft "
                       "trl vllm sglang ultralytics").split():
            self.assertEqual(analyzer.path_weight(f"src/{prefix.upper()}-fork/train.py"), 0.15)

    def test_vendored_architecture_and_loss_noise_is_bounded(self):
        code = "class Encoder(nn.Module):\n    def forward(self, x): return x\ndef model_loss(x): return x"
        self.put("z/core.py", code)
        for i in range(12):
            self.put(f"external/pkg{i}.py", code)
        sheet = analyzer.analyze(self.root)
        graph = sheet["architecture_graph"]
        for items, owned in ((graph["model_classes"], ["Encoder"]),
                             (graph["pipeline_stages"], ["Encoder", "forward"]),
                             (sheet["losses_and_math_candidates"], ["model_loss"])):
            self.assertEqual([item["name"] for item in items[:len(owned)]], owned)
            self.assertEqual([item["file"] for item in items[:len(owned)]], ["z/core.py"] * len(owned))
            secondary = items[len(owned):]
            self.assertEqual(len(secondary), 5)
            self.assertTrue(all(item["file"].startswith("external/") for item in secondary))

    def test_result_exclusions_and_dataset_stems(self):
        for path in ("vendor/log.csv", "evaluation/mapping.json", "data_examples/results.jsonl",
                     "data_jsonl/eval.json", "examples/output.csv", "src/deps/metrics.log"):
            self.put(path, '{"accuracy": 1}')
        for name in ("mapping", "example", "sample", "demo", "schema", "package", "tsconfig"):
            self.put(f"results/{name}.json", '{"loss": 1}')
        self.put("evaluation/scores.json", '{"loss": 1}')
        for name in ("__init__ base utils common transforms registry builder sampler collate dataset datasets "
                     "misc helpers factory loader dataloader wrapper config constants types ISAID paco_part").split():
            self.put(f"src/datasets/{name}.py", "")
        self.put("dataset/isaid.py", "")
        self.put("dataset/lung.py", "")
        self.put("vendor/datasets/noise.py", "import MNIST")
        self.put("config.yaml", "dataset: /data/shz/run/rec.yaml\ndataset: rec.yml\ndataset_name: settings.json\n"
                                "data_set: ISAiD\ndataset: relative/config.yaml\ndataset: MyData")
        exp = analyzer.analyze(self.root)["existing_experiments"]
        self.assertEqual(exp["result_files"], ["evaluation/scores.json"])
        self.assertCountEqual(exp["datasets_detected"], ["isaid", "paco_part", "lung", "MyData"])

    def test_cli_contract_and_errors(self):
        cmd = [sys.executable, "-B", str(SCRIPTS / "repo_analyzer.py"), str(self.root)]
        subprocess.run(cmd, cwd=self.root, check=True)
        path = self.root / "repo_fact_sheet.json"
        subprocess.run(cmd, cwd=self.root, check=True)
        data = json.loads(path.read_text())
        self.assertEqual(data["schema_version"], "3.1")
        self.assertEqual(set(data), {"schema_version", "repo_root", "project_name", "inferred_domain",
                                     "architecture_graph", "losses_and_math_candidates", "figure_candidates",
                                     "existing_experiments", "viz_gap_signals", "vendored_dirs_detected"})
        self.assertFalse(data["existing_experiments"]["configs"])
        self.assertEqual(subprocess.run(cmd + ["--max-files", "0"], capture_output=True).returncode, 2)

    def test_patch_dir_not_vendored_and_vendor_metrics_isolated(self):
        self.put("flow_grpo/diffusers_patch/sd3_pipeline.py", "class PatchedPipe:\n    pass\n")
        self.put("flow_grpo/diffusers_patch/pyproject.toml", "[project]\nname='patch'\n")
        self.put("flow_grpo/diffusers_patch/LICENSE", "MIT\n")
        self.put("datasets/isaid.py", "class DatasetISAID(Dataset):\n    def __getitem__(self, i): return i\n    def __len__(self): return 1\n")
        self.put("dataset/episode.py", "class Episode:\n    x: int = 1\n")
        self.put("dataset/generate.py", "def build_trajectories():\n    return []\n")
        self.put("LLaMA-Factory/src/eval_bleu.py", "def compute_bleu_rouge_perplexity():\n    return 'training curves'\n")
        self.put("LLaMA-Factory/examples/README.md", "#### Computing BLEU and ROUGE Scores\n")
        self.put("train.py", "def train():\n    miou = 0.5\n    return miou\n")
        sheet = analyzer.analyze(self.root)
        self.assertEqual(sheet["vendored_dirs_detected"], ["LLaMA-Factory"])
        self.assertEqual(analyzer.path_weight("flow_grpo/diffusers_patch/sd3_pipeline.py", set(sheet["vendored_dirs_detected"])), 1)
        self.assertEqual(sheet["existing_experiments"]["datasets_detected"], ["isaid"])
        self.assertEqual(sheet["existing_experiments"]["metrics_detected"], ["miou"])
        self.assertEqual(sheet["existing_experiments"]["readme_reported_tables_or_metrics"], [])
        scaling = next(g for g in sheet["viz_gap_signals"] if g["category"] == "scaling_or_convergence")
        self.assertEqual(scaling["status"], "missing_recommended")


if __name__ == "__main__":
    unittest.main()

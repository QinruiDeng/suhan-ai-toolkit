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
                self.assertTrue(0 < d["confidence"] <= 1)

    def test_model_name_evidence_without_fixture_strings(self):
        self.put("model.py", "class NeRFRenderer(nn.Module): pass\nfixture = 'VLN VLA robot'\n")
        domain = analyzer.analyze(self.root)["inferred_domain"]
        self.assertEqual(domain["keywords"], ["nerf"])
        self.assertEqual(domain["evidence_files"], ["model.py"])

    def test_non_math_helpers(self):
        self.put("utils.py", "import unicodedata\n"
                            "def normalized(title): return unicodedata.normalize('NFKC', title).lower()\n"
                            "def aggregate_workflow(names): return list(map(normalized, names))\n")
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

    def test_cli_contract_and_errors(self):
        cmd = [sys.executable, "-B", str(SCRIPTS / "repo_analyzer.py"), str(self.root)]
        subprocess.run(cmd, cwd=self.root, check=True)
        path = self.root / "repo_fact_sheet.json"
        subprocess.run(cmd, cwd=self.root, check=True)
        data = json.loads(path.read_text())
        self.assertEqual(data["schema_version"], "3.0")
        self.assertEqual(set(data), {"schema_version", "repo_root", "project_name", "inferred_domain",
                                     "architecture_graph", "losses_and_math_candidates", "figure_candidates",
                                     "existing_experiments", "viz_gap_signals"})
        self.assertFalse(data["existing_experiments"]["configs"])
        self.assertEqual(subprocess.run(cmd + ["--max-files", "0"], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()

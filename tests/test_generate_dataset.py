"""Offline tests for the dataset pipeline: a scripted fake model replaces the API."""

import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audit_verifier import find_schedule  # noqa: E402
from generate_dataset import (  # noqa: E402
    ModelCallError,
    export,
    load_dotenv,
    parse_args,
    run,
    run_one,
)
from lab_environment import build_prompt, make_task  # noqa: E402

PROMPT_TO_TASK = {
    build_prompt(make_task(seed, difficulty)): make_task(seed, difficulty)
    for difficulty in ("easy", "medium", "hard")
    for seed in range(5)
}


def solver_model(prompt: str) -> str:
    """Answer correctly by solving the task whose prompt was sent."""
    return json.dumps({"start": find_schedule(PROMPT_TO_TASK[prompt])})


class ScriptedModel:
    """Cycle through a correct answer, a fenced (invalid JSON) answer and an API error."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self, prompt: str) -> str:
        self.calls += 1
        if self.calls % 3 == 0:
            raise ModelCallError("HTTP 429: rate limited")
        if self.calls % 3 == 2:
            return f"```json\n{solver_model(prompt)}\n```"
        return solver_model(prompt)


class RunOneTest(unittest.TestCase):
    def test_logs_verdict_of_correct_answer(self) -> None:
        row = run_one(solver_model, 0, "easy", 0, "fake")
        self.assertEqual(row["status"], "graded")
        self.assertTrue(row["passed"])
        self.assertEqual(row["reason"], "ok")
        self.assertEqual(row["task_id"], "easy-0")

    def test_api_error_is_logged_but_not_graded(self) -> None:
        def broken(prompt: str) -> str:
            raise ModelCallError("HTTP 500: boom")

        row = run_one(broken, 0, "easy", 0, "fake")
        self.assertEqual(row["status"], "api_error")
        self.assertIsNone(row["passed"])
        self.assertIn("HTTP 500", row["detail"])


class LoadDotenvTest(unittest.TestCase):
    def test_fills_missing_vars_without_overriding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text('# comment\nLAB19_A="from-file"\nLAB19_B=from-file\n', encoding="utf-8")
            with unittest.mock.patch.dict(os.environ, {"LAB19_B": "from-env"}):
                load_dotenv(path)
                self.assertEqual(os.environ["LAB19_A"], "from-file")
                self.assertEqual(os.environ["LAB19_B"], "from-env")


class PipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, model) -> None:
        args = parse_args(
            ["--data-dir", str(self.data_dir), "run", "--provider", "ollama", "--model", "fake",
             "--difficulties", "easy", "--num-seeds", "2", "--runs-per-task", "3", "--delay", "0"]
        )
        run(args, model_fn=model)

    def _read_jsonl(self, name: str) -> list[dict]:
        text = (self.data_dir / name).read_text(encoding="utf-8")
        return [json.loads(line) for line in text.splitlines()]

    def _export(self, *extra: str) -> dict:
        export(parse_args(["--data-dir", str(self.data_dir), "export", *extra]))
        return json.loads((self.data_dir / "stats.json").read_text(encoding="utf-8"))

    def test_resume_retries_only_api_errors(self) -> None:
        self._run(ScriptedModel())
        first = self._read_jsonl("runs.jsonl")
        self.assertEqual(len(first), 6)
        self.assertEqual(sum(row["status"] == "api_error" for row in first), 2)

        self._run(solver_model)
        second = self._read_jsonl("runs.jsonl")
        self.assertEqual(len(second), 8)
        self.assertTrue(all(row["passed"] for row in second[6:]))

    def test_export_counts_match_log(self) -> None:
        self._run(ScriptedModel())
        stats = self._export("--fail-per-reason", "1")

        self.assertEqual(stats["total_attempts"], 6)
        self.assertEqual(stats["api_errors"], 2)
        self.assertEqual(stats["passed"], 2)
        self.assertEqual(stats["failed"], 2)
        self.assertEqual(stats["pass_rate"], 0.5)
        self.assertEqual(stats["fail_reasons"], {"invalid_json": 2})
        self.assertEqual(stats["tasks_mixed_pass_fail"], 2)
        dataset = self._read_jsonl("dataset.jsonl")
        rejected = self._read_jsonl("rejected.jsonl")
        self.assertEqual(len(dataset), stats["dataset"]["kept_samples"])
        self.assertTrue(all(sample["verdict"]["passed"] for sample in dataset))
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["verdict"]["reason"], "invalid_json")

    def test_export_drops_duplicate_pass_answers(self) -> None:
        self._run(solver_model)
        stats = self._export()
        self.assertEqual(stats["passed"], 6)
        self.assertEqual(stats["dataset"]["kept_samples"], 2)
        self.assertEqual(stats["dataset"]["duplicate_pass_dropped"], 4)


if __name__ == "__main__":
    unittest.main()

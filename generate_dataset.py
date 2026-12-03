"""Run a free model on scheduling tasks, log every attempt, and export the dataset.

Subcommands:
  run     call the model on each (seed, difficulty) several times; append to the log
  export  read the log, write PASS samples, a few FAIL samples and stats computed from it
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from lab_environment import DIFFICULTIES, build_prompt, make_task, verify

# OpenAI-compatible chat-completions endpoints with a free tier or local runtime.
PROVIDERS = {
    "github": ("https://models.github.ai/inference/chat/completions", "GITHUB_TOKEN"),
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "GEMINI_API_KEY",
    ),
    "ollama": ("http://localhost:11434/v1/chat/completions", None),
    # Paid API: only free if the account still has trial credit.
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
}
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_BACKOFF_SECONDS = 60
REQUEST_TIMEOUT_SECONDS = 120
DEFAULT_DATA_DIR = Path("data")
LOG_NAME = "runs.jsonl"


class ModelCallError(Exception):
    """The model could not be reached or returned no usable message."""


ModelFn = Callable[[str], str]


def load_dotenv(path: Path) -> None:
    """Fill missing environment variables from KEY=value lines; real env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.strip().partition("=")
        if sep and name and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def make_model_fn(provider: str, model: str, temperature: float, max_retries: int) -> ModelFn:
    load_dotenv(Path(".env"))
    url, key_env = PROVIDERS[provider]
    headers = {"Content-Type": "application/json"}
    if key_env:
        key = os.environ.get(key_env)
        if not key:
            raise SystemExit(f"Set {key_env} to use provider '{provider}'.")
        headers["Authorization"] = f"Bearer {key}"

    def call(prompt: str) -> str:
        body = json.dumps(
            {
                "model": model,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode()
        for attempt in range(max_retries + 1):
            request = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                    payload = json.load(response)
                break
            except urllib.error.HTTPError as error:
                detail = error.read().decode(errors="replace")[:300]
                if error.code not in RETRYABLE_STATUS or attempt == max_retries:
                    raise ModelCallError(f"HTTP {error.code}: {detail}") from error
                wait = _retry_after(error) or min(2 ** (attempt + 1), MAX_BACKOFF_SECONDS)
                print(f"  HTTP {error.code}, retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt == max_retries:
                    raise ModelCallError(f"Network error: {error}") from error
                time.sleep(min(2 ** (attempt + 1), MAX_BACKOFF_SECONDS))
        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise ModelCallError(f"Unexpected payload: {str(payload)[:300]}") from error
        if not isinstance(content, str):
            raise ModelCallError(f"Message content is not text: {content!r}"[:300])
        return content

    return call


def _retry_after(error: urllib.error.HTTPError) -> int | None:
    value = error.headers.get("Retry-After") if error.headers else None
    try:
        return min(int(value), MAX_BACKOFF_SECONDS) if value else None
    except ValueError:
        return None


def read_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def run_one(model_fn: ModelFn, seed: int, difficulty: str, attempt: int, model: str) -> dict:
    """Call the model once and grade the raw response. API failures are not graded."""
    task = make_task(seed, difficulty)
    started = time.perf_counter()
    record = {
        "task_id": task.id,
        "seed": seed,
        "difficulty": difficulty,
        "attempt": attempt,
        "model": model,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    try:
        raw = model_fn(build_prompt(task))
    except ModelCallError as error:
        return {
            **record,
            "status": "api_error",
            "raw_response": None,
            "passed": None,
            "reason": None,
            "detail": str(error),
            "latency_s": round(time.perf_counter() - started, 2),
        }
    verdict = verify(task, raw)
    return {
        **record,
        "status": "graded",
        "raw_response": raw,
        **asdict(verdict),
        "latency_s": round(time.perf_counter() - started, 2),
    }


def run(args: argparse.Namespace, model_fn: ModelFn | None = None) -> int:
    log_path = args.data_dir / LOG_NAME
    args.data_dir.mkdir(parents=True, exist_ok=True)
    model_fn = model_fn or make_model_fn(
        args.provider, args.model, args.temperature, args.max_retries
    )
    done = {
        (row["task_id"], row["model"], row["attempt"])
        for row in read_log(log_path)
        if row["status"] == "graded"
    }
    with log_path.open("a", encoding="utf-8") as log:
        for difficulty in args.difficulties:
            for seed in range(args.seed_start, args.seed_start + args.num_seeds):
                for attempt in range(args.runs_per_task):
                    if (f"{difficulty}-{seed}", args.model, attempt) in done:
                        continue
                    row = run_one(model_fn, seed, difficulty, attempt, args.model)
                    log.write(json.dumps(row, ensure_ascii=False) + "\n")
                    log.flush()
                    outcome = row["reason"] if row["status"] == "graded" else "API_ERROR"
                    print(f"{row['task_id']:<10} #{attempt} {outcome}")
                    time.sleep(args.delay)
    return 0


def _response_key(row: dict) -> str:
    """Identical schedules for the same task count once, whatever the whitespace."""
    starts = json.loads(row["raw_response"])["start"]
    canonical = json.dumps(starts, sort_keys=True)
    return hashlib.sha256(f"{row['task_id']}|{canonical}".encode()).hexdigest()[:16]


def summarize(rows: list[dict]) -> dict:
    graded = [row for row in rows if row["status"] == "graded"]
    passed = [row for row in graded if row["passed"]]
    outcomes_by_task = defaultdict(set)
    for row in graded:
        outcomes_by_task[row["task_id"]].add(row["passed"])

    by_difficulty = {}
    for difficulty in DIFFICULTIES:
        subset = [row for row in graded if row["difficulty"] == difficulty]
        if not subset:
            continue
        wins = sum(row["passed"] for row in subset)
        by_difficulty[difficulty] = {
            "graded": len(subset),
            "passed": wins,
            "pass_rate": round(wins / len(subset), 4),
        }
    return {
        "models": sorted({row["model"] for row in rows}),
        "total_attempts": len(rows),
        "api_errors": len(rows) - len(graded),
        "graded": len(graded),
        "passed": len(passed),
        "failed": len(graded) - len(passed),
        "pass_rate": round(len(passed) / len(graded), 4) if graded else None,
        "by_difficulty": by_difficulty,
        "fail_reasons": dict(Counter(row["reason"] for row in graded if not row["passed"])),
        "tasks": len(outcomes_by_task),
        "tasks_mixed_pass_fail": sum(len(outcomes) == 2 for outcomes in outcomes_by_task.values()),
        "tasks_all_pass": sum(outcomes == {True} for outcomes in outcomes_by_task.values()),
        "tasks_all_fail": sum(outcomes == {False} for outcomes in outcomes_by_task.values()),
    }


def to_sample(row: dict) -> dict:
    task = make_task(row["seed"], row["difficulty"])
    return {
        "task_id": row["task_id"],
        "difficulty": row["difficulty"],
        "model": row["model"],
        "messages": [
            {"role": "user", "content": build_prompt(task)},
            {"role": "assistant", "content": row["raw_response"]},
        ],
        "verdict": {key: row[key] for key in ("passed", "reason", "detail")},
        "task": asdict(task),
    }


def export(args: argparse.Namespace) -> int:
    rows = read_log(args.data_dir / LOG_NAME)
    if not rows:
        raise SystemExit(f"No log rows in {args.data_dir / LOG_NAME}; run the model first.")
    graded = [row for row in rows if row["status"] == "graded"]

    kept, seen = [], set()
    for row in (row for row in graded if row["passed"]):
        key = _response_key(row)
        if key not in seen:
            seen.add(key)
            kept.append(to_sample(row))

    rejected, per_reason = [], Counter()
    for row in (row for row in graded if not row["passed"]):
        if per_reason[row["reason"]] < args.fail_per_reason:
            per_reason[row["reason"]] += 1
            rejected.append(to_sample(row))

    stats = summarize(rows)
    stats["dataset"] = {
        "kept_samples": len(kept),
        "duplicate_pass_dropped": stats["passed"] - len(kept),
        "failed_dropped": stats["failed"],
        "rejected_examples_saved": len(rejected),
    }
    _write_jsonl(args.data_dir / "dataset.jsonl", kept)
    _write_jsonl(args.data_dir / "rejected.jsonl", rejected)
    (args.data_dir / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return 0


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    commands = parser.add_subparsers(dest="command", required=True)

    run_parser = commands.add_parser("run", help="call the model and append graded attempts to the log")
    run_parser.add_argument("--provider", choices=PROVIDERS, required=True)
    run_parser.add_argument("--model", required=True)
    run_parser.add_argument("--difficulties", nargs="+", choices=DIFFICULTIES, default=list(DIFFICULTIES))
    run_parser.add_argument("--seed-start", type=int, default=0)
    run_parser.add_argument("--num-seeds", type=int, default=10)
    run_parser.add_argument("--runs-per-task", type=int, default=4)
    run_parser.add_argument("--temperature", type=float, default=0.7)
    run_parser.add_argument("--delay", type=float, default=4.0, help="seconds between calls")
    run_parser.add_argument("--max-retries", type=int, default=3)

    export_parser = commands.add_parser("export", help="build dataset files and stats from the log")
    export_parser.add_argument("--fail-per-reason", type=int, default=3)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    return run(args) if args.command == "run" else export(args)


if __name__ == "__main__":
    raise SystemExit(main())

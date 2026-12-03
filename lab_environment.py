"""Generate and verify schedules for one shared lab workstation."""

import argparse
import json
import random
import sys
from dataclasses import asdict, dataclass
from typing import NamedTuple


@dataclass(frozen=True)
class Job:
    id: str
    duration: int
    earliest_start: int
    deadline: int
    prerequisites: tuple[str, ...] = ()


@dataclass(frozen=True)
class Task:
    id: str
    horizon: int
    maintenance: tuple[int, int] | None
    jobs: tuple[Job, ...]


@dataclass(frozen=True)
class Verdict:
    passed: bool
    reason: str
    detail: str


class Difficulty(NamedTuple):
    jobs: int
    max_duration: int
    dependencies: int
    maintenance_duration: int


DIFFICULTIES = {
    "easy": Difficulty(4, 2, 1, 0),
    "medium": Difficulty(6, 3, 3, 2),
    "hard": Difficulty(8, 3, 5, 3),
}


def make_task(seed: int, difficulty: str = "medium") -> Task:
    """Use a feasible schedule to construct constraints, then discard it."""
    settings = DIFFICULTIES[difficulty]
    rng = random.Random(seed)
    job_ids = [f"J{index:02d}" for index in range(1, settings.jobs + 1)]
    rng.shuffle(job_ids)

    timeline = {}
    maintenance = None
    cursor = 0
    for index, job_id in enumerate(job_ids):
        if settings.maintenance_duration and index == settings.jobs // 2:
            maintenance = (cursor, cursor + settings.maintenance_duration)
            cursor = maintenance[1]
        start = cursor + rng.randint(0, 1)
        duration = rng.randint(1, settings.max_duration)
        timeline[job_id] = (start, duration)
        cursor = start + duration

    horizon = cursor + 2
    possible_dependencies = [
        (previous, current)
        for index, current in enumerate(job_ids)
        for previous in job_ids[:index]
    ]
    dependencies = rng.sample(possible_dependencies, settings.dependencies)

    jobs = []
    for job_id in sorted(job_ids):
        start, duration = timeline[job_id]
        jobs.append(
            Job(
                id=job_id,
                duration=duration,
                earliest_start=max(0, start - rng.randint(1, 4)),
                deadline=min(horizon, start + duration + rng.randint(1, 4)),
                prerequisites=tuple(
                    sorted(previous for previous, current in dependencies if current == job_id)
                ),
            )
        )
    return Task(f"{difficulty}-{seed}", horizon, maintenance, tuple(jobs))


def build_prompt(task: Task) -> str:
    maintenance = "None"
    if task.maintenance is not None:
        start, end = task.maintenance
        maintenance = f"[{start}, {end})"
    lines = [
        "Schedule every job on a single shared workstation.",
        f"The planning horizon is [0, {task.horizon}); one slot is 30 minutes.",
        f"The workstation is unavailable during maintenance: {maintenance}.",
        "Choose one integer start slot per job. A job runs without interruption "
        "from start (included) to start + duration (excluded).",
        "Each start must be at or after earliest_start and each finish must be at "
        "or before deadline. Jobs must not overlap each other or maintenance. "
        "Each prerequisite must finish before or exactly when its dependent job starts.",
        "",
        "Job | Duration | Earliest start | Deadline | Prerequisites",
    ]
    for job in task.jobs:
        prerequisites = ", ".join(job.prerequisites) or "None"
        lines.append(
            f"{job.id} | {job.duration} | {job.earliest_start} | {job.deadline} | {prerequisites}"
        )
    lines.extend(
        (
            "",
            'Return only a JSON object with one "start" field mapping each listed job ID '
            'to its integer start slot, for example {"start":{"J00":0}} for a hypothetical '
            "one-job task. Do not include Markdown or any other text.",
        )
    )
    return "\n".join(lines)


def _unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key!r}.")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}.")


def verify(task: Task, raw_output: str) -> Verdict:
    """Grade the raw model response and report the first failed rule."""
    try:
        response = json.loads(
            raw_output,
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_constant,
        )
    except (ValueError, RecursionError) as error:
        return Verdict(False, "invalid_json", str(error))

    if not isinstance(response, dict) or set(response) != {"start"}:
        return Verdict(False, "invalid_schema", 'Expected one top-level field named "start".')
    starts = response["start"]
    if not isinstance(starts, dict):
        return Verdict(False, "invalid_schema", '"start" must be an object.')

    expected_ids = {job.id for job in task.jobs}
    if starts.keys() != expected_ids:
        missing = sorted(expected_ids - starts.keys())
        extra = sorted(starts.keys() - expected_ids)
        return Verdict(False, "job_ids", f"Missing jobs: {missing}. Extra jobs: {extra}.")

    intervals = []
    finishes = {}
    for job in task.jobs:
        start = starts[job.id]
        if type(start) is not int:
            return Verdict(False, "start_type", f"{job.id} start must be an integer slot.")
        latest_start = job.deadline - job.duration
        if not job.earliest_start <= start <= latest_start:
            return Verdict(
                False,
                "job_window",
                f"{job.id} must start between {job.earliest_start} and {latest_start} inclusive.",
            )
        finish = start + job.duration
        if task.maintenance is not None:
            maintenance_start, maintenance_end = task.maintenance
            if start < maintenance_end and maintenance_start < finish:
                return Verdict(False, "maintenance", f"{job.id} overlaps workstation maintenance.")
        intervals.append((start, finish, job.id))
        finishes[job.id] = finish

    intervals.sort()
    for (_, previous_finish, previous_id), (start, _, job_id) in zip(
        intervals, intervals[1:]
    ):
        if start < previous_finish:
            return Verdict(False, "overlap", f"{previous_id} and {job_id} overlap.")

    for job in task.jobs:
        for prerequisite in job.prerequisites:
            if finishes[prerequisite] > starts[job.id]:
                return Verdict(
                    False, "prerequisite", f"{prerequisite} must finish before {job.id} starts."
                )
    return Verdict(True, "ok", "All scheduling constraints passed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, description in (
        ("task", "print the task and model prompt as JSON"),
        ("verify", "grade a model response read from standard input"),
    ):
        subparser = commands.add_parser(command, help=description)
        subparser.add_argument("--seed", type=int, required=True)
        subparser.add_argument("--difficulty", choices=DIFFICULTIES, default="medium")

    args = parser.parse_args()
    task = make_task(args.seed, args.difficulty)
    if args.command == "task":
        print(json.dumps({"task": asdict(task), "prompt": build_prompt(task)}, indent=2))
        return 0

    verdict = verify(task, sys.stdin.read())
    print(json.dumps(asdict(verdict)))
    return 0 if verdict.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

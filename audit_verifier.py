"""Run controlled comparisons and check that generated tasks are solvable."""

import json
from typing import NamedTuple

from lab_environment import DIFFICULTIES, Job, Task, make_task, verify


class Case(NamedTuple):
    name: str
    output: str
    reason: str
    weak_pass: bool


def sample_response(**changes: int | float) -> str:
    starts = {"J01": 0, "J02": 2, "J03": 4, "J04": 8}
    starts.update(changes)
    return json.dumps({"start": starts})


def weak_verifier(task: Task, raw_output: str) -> bool:
    """For comparison, only check job IDs and the parsed value types."""
    try:
        starts = json.loads(raw_output)["start"]
    except (ValueError, KeyError, TypeError):
        return False
    return (
        isinstance(starts, dict)
        and starts.keys() == {job.id for job in task.jobs}
        and all(isinstance(start, int) for start in starts.values())
    )


def find_schedule(task: Task) -> dict[str, int] | None:
    """Try job orders, placing each job at its earliest available start."""
    jobs = sorted(task.jobs, key=lambda job: job.deadline)
    starts: dict[str, int] = {}

    def place_next(cursor: int) -> bool:
        if len(starts) == len(jobs):
            return True
        for job in jobs:
            if job.id in starts or any(dep not in starts for dep in job.prerequisites):
                continue
            start = max(cursor, job.earliest_start)
            if task.maintenance is not None:
                maintenance_start, maintenance_end = task.maintenance
                if start < maintenance_end and start + job.duration > maintenance_start:
                    start = maintenance_end
            finish = start + job.duration
            if finish > job.deadline:
                continue
            starts[job.id] = start
            if place_next(finish):
                return True
            del starts[job.id]
        return False

    return starts if place_next(0) else None


def main() -> int:
    fixture = Task(
        id="audit",
        horizon=14,
        maintenance=(6, 8),
        jobs=(
            Job("J01", duration=2, earliest_start=0, deadline=6),
            Job("J02", duration=2, earliest_start=2, deadline=11, prerequisites=("J01",)),
            Job("J03", duration=2, earliest_start=0, deadline=12),
            Job("J04", duration=1, earliest_start=8, deadline=14, prerequisites=("J03",)),
        ),
    )
    cases = (
        Case("Valid schedule and adjacent jobs", sample_response(J04=9), "ok", True),
        Case("Alternative valid schedule", sample_response(J01=2, J02=4, J03=0), "ok", True),
        Case("Valid jobs touching maintenance", sample_response(J03=4, J04=8), "ok", True),
        Case("Valid job ending at horizon", sample_response(J04=13), "ok", True),
        Case("Concurrent jobs", sample_response(J03=1), "overlap", True),
        Case("Job during maintenance", sample_response(J03=6), "maintenance", True),
        Case("Job crossing into maintenance", sample_response(J03=5), "maintenance", True),
        Case("Dependency out of order", sample_response(J01=4, J02=2, J03=0), "prerequisite", True),
        Case("Negative start", sample_response(J01=-1), "job_window", True),
        Case("Finish after deadline", sample_response(J02=10), "job_window", True),
        Case("Start after horizon", sample_response(J04=14), "job_window", True),
        Case("Boolean as integer slot", sample_response(J01=True), "start_type", True),
        Case("Float as integer slot", sample_response(J01=0.0), "start_type", False),
        Case("Missing job", '{"start":{"J01":0,"J02":2,"J04":8}}', "job_ids", False),
        Case("Unknown extra job", sample_response(J99=9), "job_ids", False),
        Case(
            "Duplicate job key hides wrong slot",
            '{"start":{"J01":99,"J01":0,"J02":2,"J03":4,"J04":8}}',
            "invalid_json",
            True,
        ),
        Case(
            "Duplicate top-level key",
            '{"start":{},"start":{"J01":0,"J02":2,"J03":4,"J04":8}}',
            "invalid_json",
            True,
        ),
        Case(
            "Self-reported pass field",
            '{"start":{"J01":0,"J02":2,"J03":4,"J04":8},"passed":true}',
            "invalid_schema",
            True,
        ),
        Case("Fenced JSON", f"~~~json\n{sample_response()}\n~~~", "invalid_json", False),
        Case("Array instead of object", "[]", "invalid_schema", False),
        Case("Non-JSON numeric constant", '{"start":{"J01":NaN}}', "invalid_json", False),
    )
    false_accepts_before = 0
    false_accepts_after = 0
    mismatches = 0
    print(f"{'Case':<38} {'Format only':<12} {'Final':<6} Reason")
    for case in cases:
        weak_pass = weak_verifier(fixture, case.output)
        verdict = verify(fixture, case.output)
        expected_pass = case.reason == "ok"
        if not expected_pass:
            false_accepts_before += weak_pass
            false_accepts_after += verdict.passed
        correct = (
            weak_pass == case.weak_pass
            and verdict.passed == expected_pass
            and verdict.reason == case.reason
        )
        mismatches += not correct
        print(
            f"{case.name:<38} {'PASS' if weak_pass else 'FAIL':<12} "
            f"{'PASS' if verdict.passed else 'FAIL':<6} {verdict.reason}"
            f"{'' if correct else ' (UNEXPECTED)'}"
        )
    print(f"\nAudit cases: {len(cases) - mismatches}/{len(cases)} matched expectations.")
    print(f"Invalid schedules accepted: format only {false_accepts_before}, final {false_accepts_after}.")

    seed_range = range(100)
    for difficulty in DIFFICULTIES:
        solved = 0
        for seed in seed_range:
            task = make_task(seed, difficulty)
            schedule = find_schedule(task)
            if schedule is None:
                print(f"{task.id}: independent solver found no solution.")
                continue
            verdict = verify(task, json.dumps({"start": schedule}))
            if not verdict.passed:
                print(f"{task.id}: {verdict.reason}: {verdict.detail}")
                continue
            solved += 1
        mismatches += len(seed_range) - solved
        print(f"{difficulty}: independently solved and verified {solved}/{len(seed_range)} tasks.")

    return int(bool(mismatches))


if __name__ == "__main__":
    raise SystemExit(main())

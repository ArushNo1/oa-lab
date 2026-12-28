#!/usr/bin/env python3
"""Compile solution.cpp and run fixtures + hidden tests with diffs and timings."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from harness import ROOT, TEMPLATES, append_attempt, load_json, problem_dir

TIMEOUT_SEC = float(os.environ.get("OA_TIMEOUT_SEC", "2"))


def compile_problem(problem: Path) -> Path:
    build = problem / ".build"
    build.mkdir(exist_ok=True)
    binary = build / "runner"
    cmd = [
        "g++",
        "-std=c++17",
        "-O2",
        "-Wall",
        "-Wextra",
        f"-I{TEMPLATES}",
        str(problem / "solution.cpp"),
        str(problem / "driver.cpp"),
        "-o",
        str(binary),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr or proc.stdout)
        raise SystemExit("compile failed")
    return binary


def json_equal(a, b) -> bool:
    return a == b


def pretty(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False)


def run_case(binary: Path, case: dict) -> dict:
    payload = json.dumps({"args": case.get("args", [])})
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            [str(binary)],
            input=payload,
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SEC,
        )
    except subprocess.TimeoutExpired:
        ms = (time.perf_counter() - start) * 1000
        return {"ok": False, "ms": ms, "error": f"timeout after {TIMEOUT_SEC}s", "actual": None}
    ms = (time.perf_counter() - start) * 1000
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"exit {proc.returncode}").strip()
        return {"ok": False, "ms": ms, "error": err, "actual": None}
    try:
        actual = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "ms": ms, "error": "stdout was not JSON", "actual": proc.stdout}
    if case.get("ungraded") or case.get("expected") is None:
        return {"ok": True, "ms": ms, "actual": actual, "ungraded": True}
    expected = case["expected"]
    ok = json_equal(actual, expected)
    return {"ok": ok, "ms": ms, "actual": actual, "expected": expected}


def load_cases(problem: Path, hidden_only: bool, public_only: bool) -> list[tuple[str, dict]]:
    rows = []
    if not hidden_only:
        fixtures = load_json(problem / "fixtures.json")
        for case in fixtures.get("cases") or []:
            rows.append(("fixture", case))
    hidden_path = problem / "hidden_tests.json"
    if not public_only and hidden_path.exists():
        hidden = load_json(hidden_path)
        for case in hidden.get("cases") or []:
            rows.append(("hidden", case))
    return rows


def run_once(problem: Path, hidden_only: bool, public_only: bool) -> int:
    binary = compile_problem(problem)
    rows = load_cases(problem, hidden_only, public_only)
    if not rows:
        print("no test cases found")
        return 1
    failed = 0
    passed = 0
    ungraded = 0
    first_fail = None
    for suite, case in rows:
        name = case.get("name", "unnamed")
        result = run_case(binary, case)
        label = f"{suite}:{name}"
        if result.get("ungraded"):
            ungraded += 1
            print(f"UNGRADED {label}  {result['ms']:.2f} ms")
            print(pretty(result["actual"]))
            continue
        if result["ok"]:
            passed += 1
            print(f"PASS {label}  {result['ms']:.2f} ms")
            continue
        failed += 1
        print(f"FAIL {label}  {result['ms']:.2f} ms")
        if result.get("error"):
            print(result["error"])
        else:
            print("expected:")
            print(pretty(result["expected"]))
            print("actual:")
            print(pretty(result["actual"]))
        if first_fail is None:
            first_fail = {
                "case": label,
                "expected": result.get("expected"),
                "actual": result.get("actual"),
                "error": result.get("error"),
            }
    total = passed + failed
    print(f"{passed}/{total} graded passed, {failed} failed, {ungraded} ungraded")
    append_attempt(
        problem,
        {
            "ts": time.time(),
            "kind": "run",
            "passed": passed,
            "failed": failed,
            "ungraded": ungraded,
            "first_fail": first_fail,
        },
    )
    return 1 if failed else 0


def watch(problem: Path, hidden_only: bool, public_only: bool) -> None:
    watched = [problem / "solution.cpp", problem / "fixtures.json", problem / "hidden_tests.json"]
    last = None
    print("watching solution.cpp (Ctrl+C to stop)")
    while True:
        stamp = tuple(p.stat().st_mtime if p.exists() else 0 for p in watched)
        if stamp != last:
            last = stamp
            print("-" * 40)
            try:
                run_once(problem, hidden_only, public_only)
            except SystemExit as exc:
                print(exc)
        time.sleep(0.4)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local C++ OA tests")
    parser.add_argument("problem", nargs="?", default=".", help="problem slug or folder")
    parser.add_argument("--hidden-only", action="store_true")
    parser.add_argument("--public-only", action="store_true")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    problem = problem_dir(args.problem)
    if args.watch:
        watch(problem, args.hidden_only, args.public_only)
        return
    raise SystemExit(run_once(problem, args.hidden_only, args.public_only))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()

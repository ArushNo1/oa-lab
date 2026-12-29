#!/usr/bin/env python3
"""No-spoiler tutor. Default provider is the local Codex CLI."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from harness import append_attempt, load_json, problem_dir

SYSTEM_RULES = """You are a no-spoiler OA coach for a C++ practice problem.
Rules:
1. Never output full working code, a complete function body, or the final answer unless the user passed --reveal-solution.
2. Start with schema/constraint misunderstandings and the single smallest next question.
3. Escalate only to the requested tier: 1 nudge, 2 data structure/invariant, 3 pseudocode outline.
4. Suggest concrete test cases the user can add to hidden_tests.json.
5. Do not edit files. Do not run commands. Reply with the hint only.
"""

CODE_FENCE = re.compile(r"```(?:cpp|c\+\+|python)?\n(.*?)```", re.S | re.I)


def last_fail(problem: Path) -> dict | None:
    log = problem / ".attempts.jsonl"
    if not log.exists():
        return None
    last = None
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("kind") == "run" and rec.get("first_fail"):
            last = rec["first_fail"]
    return last


def build_prompt(problem: Path, tier: int, reveal: bool) -> str:
    spec = (problem / "spec.md").read_text(encoding="utf-8")
    code = (problem / "solution.cpp").read_text(encoding="utf-8")
    fail = last_fail(problem)
    reveal_line = (
        "The user explicitly requested a full solution via --reveal-solution."
        if reveal
        else "Do NOT reveal a full solution."
    )
    return "\n".join(
        [
            SYSTEM_RULES,
            reveal_line,
            f"Requested hint tier: {tier} (1=nudge, 2=invariant, 3=pseudocode outline).",
            "",
            "## spec.md",
            spec,
            "",
            "## solution.cpp",
            code,
            "",
            "## last failing diff",
            json.dumps(fail, indent=2) if fail else "(no failing run logged yet)",
        ]
    )


def looks_like_solution(text: str) -> bool:
    if re.search(r"\b(for|while)\s*\(.*\)\s*\{", text) and "return" in text:
        return True
    for block in CODE_FENCE.findall(text):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) >= 8:
            return True
        if re.search(r"\b(for|while)\b", block) and "return" in block:
            return True
    return False


def call_codex(prompt: str) -> str:
    with tempfile.NamedTemporaryFile("w+", encoding="utf-8", delete=False) as tmp:
        out_path = tmp.name
    cmd = [
        "codex",
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "-s",
        "read-only",
        "--color",
        "never",
        "-o",
        out_path,
        "-",
    ]
    model = os.environ.get("OA_TUTOR_MODEL")
    if model:
        cmd[2:2] = ["-m", model]
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True)
    text = Path(out_path).read_text(encoding="utf-8") if Path(out_path).exists() else ""
    Path(out_path).unlink(missing_ok=True)
    if proc.returncode != 0 and not text.strip():
        raise SystemExit(proc.stderr.strip() or proc.stdout.strip() or "codex exec failed")
    return text.strip() or proc.stdout.strip()


def call_command(prompt: str) -> str:
    raw = os.environ.get("OA_TUTOR_CMD")
    if not raw:
        raise SystemExit("OA_TUTOR_CMD is required when OA_TUTOR_PROVIDER=command")
    proc = subprocess.run(raw, shell=True, input=prompt, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr.strip() or "tutor command failed")
    return proc.stdout.strip()


def call_mock(prompt: str) -> str:
    return os.environ.get(
        "OA_TUTOR_MOCK_REPLY",
        "Tier hint: check whether CHARGE mutates balances after DECLINED. What should stay unchanged?",
    )


def ask_tutor(prompt: str) -> str:
    provider = os.environ.get("OA_TUTOR_PROVIDER", "codex").lower()
    if provider == "codex":
        return call_codex(prompt)
    if provider == "command":
        return call_command(prompt)
    if provider == "mock":
        return call_mock(prompt)
    raise SystemExit(f"unknown OA_TUTOR_PROVIDER: {provider}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Get a no-spoiler hint")
    parser.add_argument("problem", nargs="?", default=".")
    parser.add_argument("--tier", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--reveal-solution", action="store_true")
    args = parser.parse_args()
    problem = problem_dir(args.problem)
    prompt = build_prompt(problem, args.tier, args.reveal_solution)
    reply = ask_tutor(prompt)
    withheld = False
    if not args.reveal_solution and looks_like_solution(reply):
        reply = (
            "Hint withheld: the tutor reply looked like a full solution. "
            "Re-run for a smaller nudge, or pass --reveal-solution if you want the answer."
        )
        withheld = True
    print(reply)
    append_attempt(
        problem,
        {
            "ts": time.time(),
            "kind": "hint",
            "tier": args.tier,
            "reveal": args.reveal_solution,
            "withheld": withheld,
            "provider": os.environ.get("OA_TUTOR_PROVIDER", "codex"),
        },
    )


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()

# OA Lab

Local VS Code harness for C++ OA practice. Paste a problem spec, edit `solution.cpp`, and rerun fixtures plus hidden edge cases as many times as you want.

The tutor uses the Codex CLI by default (`codex exec`). It is instructed not to print a full solution unless you pass `--reveal-solution`.

## Setup

- Python 3
- `g++` with C++17
- [Codex CLI](https://github.com/openai/codex) logged in (`codex login`) for hints

Open this folder in VS Code. `Ctrl+Shift+B` / `Cmd+Shift+B` runs **Run Tests**.

## Commands

```bash
# Scaffold from a pasted dump
python3 cli/new_problem.py samples/split-tender.md --slug split-tender-copy
python3 cli/new_problem.py samples/split-tender.html --slug from-html
cat dump.html | python3 cli/new_problem.py --stdin --slug pasted

# Run public + hidden tests
python3 cli/run_tests.py split-tender

# Hidden only, or keep rerunning on save
python3 cli/run_tests.py split-tender --hidden-only
python3 cli/run_tests.py split-tender --watch

# Hints (tier 1 nudge, 2 invariant, 3 pseudocode outline)
python3 cli/hint.py split-tender --tier 1
python3 cli/hint.py split-tender --reveal-solution
```

## Layout

Each problem lives in `problems/<slug>/`:

- `spec.md` — statement, signature, constraints
- `solution.cpp` — your function only, no `main()`
- `driver.cpp` — generated JSON runner (do not edit)
- `fixtures.json` — public examples
- `hidden_tests.json` — edge cases
- `.attempts.jsonl` — local run/hint log

Supported signature types: `int`, `long long`, `bool`, `string`, `vector<int>`, `vector<long long>`, `vector<string>`, `vector<vector<int>>`, `vector<vector<string>>`.

## Tutor providers

| Env var | Meaning |
|---|---|
| `OA_TUTOR_PROVIDER` | `codex` (default), `command`, or `mock` |
| `OA_TUTOR_CMD` | shell command used when provider is `command`; prompt on stdin |
| `OA_TUTOR_MODEL` | optional `codex exec -m` model |
| `OA_TIMEOUT_SEC` | per-case timeout, default `2` |

## Sample

`problems/split-tender` is a gift-card / split-tender drill (`ADD_GIFTCARD`, `CHARGE`). The stub returns empty results, so tests fail until you implement the function.

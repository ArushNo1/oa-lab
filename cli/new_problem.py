#!/usr/bin/env python3
"""Scaffold a C++ problem folder from pasted HTML, text, or markdown."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from cpp_driver import default_signature, parse_signature, render_driver, render_stub
from harness import PROBLEMS, TEMPLATES, dump_json, slugify

SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "header", "footer", "button"}
CHROME = re.compile(
    r"^(submit|run code|run|reset|language|c\+\+|python|java|javascript|"
    r"sign in|log in|timer|fullscreen|next|previous|hint)$",
    re.I,
)


class HtmlToText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0
        self.in_pre = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in SKIP_TAGS:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in {"br", "p", "div", "li", "h1", "h2", "h3", "h4", "tr", "pre", "section"}:
            self.parts.append("\n")
        if tag in {"pre", "code"}:
            self.in_pre += 1
        if tag == "li":
            self.parts.append("- ")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
            return
        if tag in {"pre", "code"} and self.in_pre:
            self.in_pre -= 1
        if tag in {"p", "div", "li", "h1", "h2", "h3", "pre", "section"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        self.parts.append(data)

    def text(self) -> str:
        return "".join(self.parts)


def looks_like_html(raw: str) -> bool:
    return bool(re.search(r"</?(html|body|div|p|pre|span|h[1-6])\b", raw, re.I))


def clean_text(raw: str) -> str:
    if looks_like_html(raw):
        parser = HtmlToText()
        parser.feed(raw)
        text = parser.text()
    else:
        text = raw
    lines = []
    for line in text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        if CHROME.match(stripped):
            continue
        lines.append(line.rstrip())
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    return text


def extract_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        s = line.strip().lstrip("#").strip()
        if s and not s.lower().startswith(("input", "output", "example", "constraint")):
            return s[:80]
    return fallback


def extract_json_value(blob: str):
    blob = blob.strip()
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        pass
    m = re.search(r"(\[.*\]|\{.*\}|\".*\"|-?\d+|true|false|null)", blob, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def extract_examples(text: str) -> list[dict]:
    cases = []
    pattern = re.compile(
        r"(?:example\s*\d+\s*[:.]?\s*)?input\s*:\s*(.*?)\s*output\s*:\s*(.*?)(?=(?:example\s*\d+|input\s*:|constraints?\s*:|$))",
        re.I | re.S,
    )
    for i, match in enumerate(pattern.finditer(text), start=1):
        raw_in, raw_out = match.group(1).strip(), match.group(2).strip()
        expected = extract_json_value(raw_out)
        parsed_in = extract_json_value(raw_in)
        if parsed_in is None or expected is None:
            continue
        args = parsed_in if isinstance(parsed_in, list) and _looks_like_arg_list(raw_in, parsed_in) else [parsed_in]
        # If the whole input is a JSON array of events, wrap as a single argument.
        if isinstance(parsed_in, list) and not raw_in.strip().startswith("["):
            args = [parsed_in]
        if re.search(r"=\s*\[", raw_in):
            args = [parsed_in]
        cases.append({"name": f"example_{i}", "args": args, "expected": expected})
    return cases


def _looks_like_arg_list(raw_in: str, parsed) -> bool:
    return bool(re.search(r"arg\s*\d|arguments", raw_in, re.I))


def extract_constraints(text: str) -> str:
    m = re.search(r"constraints?\s*:?\s*(.*)$", text, re.I | re.S)
    return m.group(1).strip() if m else ""


def hidden_from_fixtures(fixtures: dict) -> dict:
    hidden = {
        "function": fixtures["function"],
        "returns": fixtures["returns"],
        "params": fixtures["params"],
        "cases": [],
    }
    params = fixtures.get("params") or []
    if params and params[0]["type"] == "vector<string>":
        hidden["cases"].append(
            {
                "name": "empty_input",
                "args": [[]],
                "expected": None,
                "ungraded": True,
            }
        )
        for case in fixtures.get("cases") or []:
            args = case.get("args") or []
            if args and isinstance(args[0], list) and args[0]:
                hidden["cases"].append(
                    {
                        "name": f"prefix_{case['name']}",
                        "args": [args[0][:1]],
                        "expected": None,
                        "ungraded": True,
                    }
                )
                break
    elif params and params[0]["type"] in {"vector<int>", "vector<long long>"}:
        hidden["cases"].append({"name": "empty_input", "args": [[]], "expected": None, "ungraded": True})
        hidden["cases"].append({"name": "single_zero", "args": [[0]], "expected": None, "ungraded": True})
    return hidden


def write_spec(path: Path, title: str, body: str, sig) -> None:
    constraints = extract_constraints(body)
    spec = [f"# {title}", "", "## Signature", "", "```cpp"]
    params = ", ".join(f"{t} {n}" for t, n in sig.params)
    spec.append(f"{sig.returns} {sig.name}({params});")
    spec += ["```", "", "## Statement", "", body.strip(), ""]
    if constraints and "Constraints" not in body:
        spec += ["## Constraints", "", constraints, ""]
    spec += [
        "## Notes",
        "",
        "- Edit `solution.cpp` only. Do not add `main()`.",
        "- Public examples live in `fixtures.json`. Extra edge cases live in `hidden_tests.json`.",
        "",
    ]
    path.write_text("\n".join(spec), encoding="utf-8")


def scaffold(raw: str, slug: str | None, source_name: str | None) -> Path:
    text = clean_text(raw)
    title = extract_title(text, slug or "problem")
    slug = slugify(slug or title)
    dest = PROBLEMS / slug
    dest.mkdir(parents=True, exist_ok=True)
    if source_name and looks_like_html(raw):
        (dest / "raw_input.html").write_text(raw, encoding="utf-8")
    elif looks_like_html(raw):
        (dest / "raw_input.html").write_text(raw, encoding="utf-8")

    sig = parse_signature(text) or parse_signature(raw) or default_signature()
    write_spec(dest / "spec.md", title, text, sig)

    cases = extract_examples(text)
    fixtures = {**sig.as_dict(), "cases": cases}
    dump_json(dest / "fixtures.json", fixtures)
    dump_json(dest / "hidden_tests.json", hidden_from_fixtures(fixtures))
    (dest / "solution.cpp").write_text(render_stub(sig), encoding="utf-8")
    (dest / "driver.cpp").write_text(render_driver(sig), encoding="utf-8")
    return dest


def main() -> None:
    parser = argparse.ArgumentParser(description="Scaffold a C++ OA problem from a pasted spec")
    parser.add_argument("path", nargs="?", help="HTML/text/markdown file; omit to read stdin")
    parser.add_argument("--slug", help="problem folder name")
    parser.add_argument("--stdin", action="store_true", help="read the spec from stdin")
    args = parser.parse_args()

    if args.stdin or not args.path:
        raw = sys.stdin.read()
        source = None
    else:
        path = Path(args.path)
        raw = path.read_text(encoding="utf-8")
        source = path.name
    if not raw.strip():
        raise SystemExit("empty spec")
    dest = scaffold(raw, args.slug, source)
    print(f"scaffolded {dest}")
    print("edit solution.cpp, then: python3 cli/run_tests.py", dest.name)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()

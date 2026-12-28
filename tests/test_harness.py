#!/usr/bin/env python3
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli"
sys.path.insert(0, str(CLI))

from cpp_driver import parse_signature, render_driver, render_stub  # noqa: E402
from new_problem import clean_text, extract_examples  # noqa: E402


class HarnessTests(unittest.TestCase):
    def test_parse_cpp_signature(self):
        sig = parse_signature("vector<string> processEvents(vector<string> events);")
        self.assertIsNotNone(sig)
        self.assertEqual(sig.name, "processEvents")
        self.assertEqual(sig.returns, "vector<string>")
        self.assertEqual(sig.params, [("vector<string>", "events")])

    def test_html_chrome_stripped(self):
        raw = (ROOT / "samples" / "split-tender.html").read_text(encoding="utf-8")
        text = clean_text(raw)
        self.assertIn("processEvents", text)
        self.assertNotIn("Timer 45:00", text)
        self.assertNotIn("<nav>", text)

    def test_extract_examples(self):
        text = (ROOT / "samples" / "split-tender.md").read_text(encoding="utf-8")
        cases = extract_examples(text)
        self.assertGreaterEqual(len(cases), 2)
        self.assertEqual(cases[0]["expected"][2], "a:40")
        self.assertEqual(cases[0]["args"][0][0], "ADD_GIFTCARD a 50")

    def test_stub_fails_and_solver_passes(self):
        problem = ROOT / "problems" / "split-tender"
        stub = subprocess.run(
            [sys.executable, str(CLI / "run_tests.py"), "split-tender", "--public-only"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(stub.returncode, 0)
        self.assertIn("FAIL", stub.stdout)
        self.assertNotIn("for (const", stub.stdout)

        original = (problem / "solution.cpp").read_text(encoding="utf-8")
        solver = r'''
#include <string>
#include <vector>
#include <sstream>
using namespace std;

vector<string> processEvents(vector<string> events) {
    vector<pair<string,int>> cards;
    vector<string> out;
    auto total = [&]() {
        int s = 0;
        for (auto& c : cards) s += c.second;
        return s;
    };
    auto find = [&](const string& id) {
        for (int i = 0; i < (int)cards.size(); ++i) if (cards[i].first == id) return i;
        return -1;
    };
    for (const string& raw : events) {
        stringstream ss(raw);
        string op; ss >> op;
        if (op == "ADD_GIFTCARD") {
            string id, extra; int amt;
            if (!(ss >> id >> amt) || (ss >> extra) || amt <= 0 || find(id) != -1) {
                out.push_back("INVALID");
                continue;
            }
            cards.push_back({id, amt});
            out.push_back("OK");
        } else if (op == "CHARGE") {
            int amt; string extra;
            if (!(ss >> amt) || (ss >> extra) || amt <= 0) {
                out.push_back("INVALID");
                continue;
            }
            if (total() < amt) {
                out.push_back("DECLINED");
                continue;
            }
            int left = amt;
            string splits;
            for (auto& c : cards) {
                if (!left) break;
                if (c.second <= 0) continue;
                int take = min(c.second, left);
                c.second -= take;
                left -= take;
                if (!splits.empty()) splits += ",";
                splits += c.first + ":" + to_string(take);
            }
            out.push_back(splits);
        } else {
            out.push_back("INVALID");
        }
    }
    return out;
}
'''
        try:
            (problem / "solution.cpp").write_text(solver, encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(CLI / "run_tests.py"), "split-tender"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("PASS hidden:multi_split", ok.stdout)
        finally:
            (problem / "solution.cpp").write_text(original, encoding="utf-8")

    def test_hint_mock_no_spoiler_and_logs(self):
        env = os.environ.copy()
        env["OA_TUTOR_PROVIDER"] = "mock"
        env["OA_TUTOR_MOCK_REPLY"] = "```cpp\nvector<string> processEvents(vector<string> events) {\n  for (auto e : events) {\n    return events;\n  }\n  return {};\n}\n```"
        proc = subprocess.run(
            [sys.executable, str(CLI / "hint.py"), "split-tender", "--tier", "1"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Hint withheld", proc.stdout)
        log = ROOT / "problems" / "split-tender" / ".attempts.jsonl"
        self.assertTrue(log.exists())
        last = json.loads(log.read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["kind"], "hint")
        self.assertTrue(last["withheld"])

    def test_scaffold_from_markdown(self):
        slug = "scaffold-check"
        dest = ROOT / "problems" / slug
        if dest.exists():
            for p in dest.rglob("*"):
                if p.is_file():
                    p.unlink()
        proc = subprocess.run(
            [
                sys.executable,
                str(CLI / "new_problem.py"),
                str(ROOT / "samples" / "split-tender.md"),
                "--slug",
                slug,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        fixtures = json.loads((dest / "fixtures.json").read_text(encoding="utf-8"))
        self.assertEqual(fixtures["function"], "processEvents")
        self.assertGreaterEqual(len(fixtures["cases"]), 2)
        self.assertTrue((dest / "solution.cpp").exists())
        self.assertTrue((dest / "driver.cpp").exists())


if __name__ == "__main__":
    unittest.main()

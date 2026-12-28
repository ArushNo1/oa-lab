"""Parse a C++ function signature and emit a JSON stdin/stdout driver."""

from __future__ import annotations

import re
from dataclasses import dataclass

SUPPORTED = {
    "int",
    "long long",
    "bool",
    "string",
    "vector<int>",
    "vector<long long>",
    "vector<string>",
    "vector<vector<int>>",
    "vector<vector<string>>",
}

SIG_RE = re.compile(
    r"(?:^|\n)\s*(?:inline\s+)?(?:static\s+)?"
    r"(?P<ret>(?:std::)?(?:vector\s*<[^;{}()]+>|int|long\s+long|bool|string|void))"
    r"\s+(?P<name>[A-Za-z_]\w*)\s*\((?P<args>[^;{}]*)\)\s*;?",
    re.MULTILINE,
)


@dataclass
class Signature:
    returns: str
    name: str
    params: list[tuple[str, str]]  # (type, name)

    def as_dict(self) -> dict:
        return {
            "function": self.name,
            "returns": self.returns,
            "params": [{"name": n, "type": t} for t, n in self.params],
        }


def normalize_type(raw: str) -> str:
    s = raw.replace("std::", "")
    s = s.replace("const", "")
    s = s.replace("&", "")
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace(" <", "<").replace("< ", "<").replace(" >", ">").replace("> ", ">")
    s = s.replace("long long", "long long")
    compact = s.replace(" ", "")
    mapping = {
        "int": "int",
        "longlong": "long long",
        "bool": "bool",
        "string": "string",
        "vector<int>": "vector<int>",
        "vector<longlong>": "vector<long long>",
        "vector<string>": "vector<string>",
        "vector<vector<int>>": "vector<vector<int>>",
        "vector<vector<string>>": "vector<vector<string>>",
        "void": "void",
    }
    if compact not in mapping:
        raise ValueError(f"unsupported C++ type: {raw.strip()}")
    return mapping[compact]


def parse_params(args: str) -> list[tuple[str, str]]:
    args = args.strip()
    if not args or args == "void":
        return []
    params: list[tuple[str, str]] = []
    depth = 0
    current = []
    parts = []
    for ch in args:
        if ch == "<":
            depth += 1
        elif ch == ">":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
    if current:
        parts.append("".join(current).strip())
    for i, part in enumerate(parts):
        part = re.sub(r"\s+", " ", part).strip()
        tokens = part.split(" ")
        if len(tokens) == 1:
            typ, name = normalize_type(tokens[0]), f"arg{i}"
        else:
            name = tokens[-1].lstrip("*&")
            typ = normalize_type(" ".join(tokens[:-1]))
            if not re.match(r"^[A-Za-z_]\w*$", name):
                typ, name = normalize_type(part), f"arg{i}"
        params.append((typ, name))
    return params


def parse_signature(text: str) -> Signature | None:
    for match in SIG_RE.finditer(text):
        name = match.group("name")
        if name in {"if", "for", "while", "switch", "return", "main"}:
            continue
        try:
            returns = normalize_type(match.group("ret"))
            params = parse_params(match.group("args"))
        except ValueError:
            continue
        if returns == "void":
            continue
        if any(t not in SUPPORTED for t, _ in params):
            continue
        return Signature(returns, name, params)
    return None


def default_signature() -> Signature:
    return Signature("vector<string>", "solve", [("vector<string>", "input")])


def cpp_type(typ: str) -> str:
    return {
        "int": "int",
        "long long": "long long",
        "bool": "bool",
        "string": "std::string",
        "vector<int>": "std::vector<int>",
        "vector<long long>": "std::vector<long long>",
        "vector<string>": "std::vector<std::string>",
        "vector<vector<int>>": "std::vector<std::vector<int>>",
        "vector<vector<string>>": "std::vector<std::vector<std::string>>",
    }[typ]


def emit_from_json(typ: str, expr: str) -> str:
    if typ == "int":
        return f"json_int({expr})"
    if typ == "long long":
        return f"json_ll({expr})"
    if typ == "bool":
        return f"json_bool({expr})"
    if typ == "string":
        return f"json_string({expr})"
    if typ == "vector<int>":
        return f"from_vec_int({expr})"
    if typ == "vector<long long>":
        return f"from_vec_ll({expr})"
    if typ == "vector<string>":
        return f"from_vec_string({expr})"
    if typ == "vector<vector<int>>":
        return f"from_vec_vec_int({expr})"
    if typ == "vector<vector<string>>":
        return f"from_vec_vec_string({expr})"
    raise ValueError(typ)


def emit_to_json(typ: str, expr: str) -> str:
    if typ == "int" or typ == "long long":
        return f"Json::number({expr})"
    if typ == "bool":
        return f"Json::boolean({expr})"
    if typ == "string":
        return f"Json::str({expr})"
    if typ == "vector<int>":
        return f"to_vec_int({expr})"
    if typ == "vector<long long>":
        return f"to_vec_ll({expr})"
    if typ == "vector<string>":
        return f"to_vec_string({expr})"
    if typ == "vector<vector<int>>":
        return f"to_vec_vec_int({expr})"
    if typ == "vector<vector<string>>":
        return f"to_vec_vec_string({expr})"
    raise ValueError(typ)


HELPERS = r'''
static std::vector<int> from_vec_int(const Json& j) {
    if (j.type != Json::ARR) throw std::runtime_error("expected vector<int>");
    std::vector<int> out;
    for (const auto& x : j.a) out.push_back(json_int(x));
    return out;
}
static std::vector<long long> from_vec_ll(const Json& j) {
    if (j.type != Json::ARR) throw std::runtime_error("expected vector<long long>");
    std::vector<long long> out;
    for (const auto& x : j.a) out.push_back(json_ll(x));
    return out;
}
static std::vector<std::string> from_vec_string(const Json& j) {
    if (j.type != Json::ARR) throw std::runtime_error("expected vector<string>");
    std::vector<std::string> out;
    for (const auto& x : j.a) out.push_back(json_string(x));
    return out;
}
static std::vector<std::vector<int>> from_vec_vec_int(const Json& j) {
    if (j.type != Json::ARR) throw std::runtime_error("expected vector<vector<int>>");
    std::vector<std::vector<int>> out;
    for (const auto& x : j.a) out.push_back(from_vec_int(x));
    return out;
}
static std::vector<std::vector<std::string>> from_vec_vec_string(const Json& j) {
    if (j.type != Json::ARR) throw std::runtime_error("expected vector<vector<string>>");
    std::vector<std::vector<std::string>> out;
    for (const auto& x : j.a) out.push_back(from_vec_string(x));
    return out;
}
static Json to_vec_int(const std::vector<int>& v) {
    Json j = Json::arr();
    for (int x : v) j.a.push_back(Json::number(x));
    return j;
}
static Json to_vec_ll(const std::vector<long long>& v) {
    Json j = Json::arr();
    for (long long x : v) j.a.push_back(Json::number(x));
    return j;
}
static Json to_vec_string(const std::vector<std::string>& v) {
    Json j = Json::arr();
    for (const auto& x : v) j.a.push_back(Json::str(x));
    return j;
}
static Json to_vec_vec_int(const std::vector<std::vector<int>>& v) {
    Json j = Json::arr();
    for (const auto& row : v) j.a.push_back(to_vec_int(row));
    return j;
}
static Json to_vec_vec_string(const std::vector<std::vector<std::string>>& v) {
    Json j = Json::arr();
    for (const auto& row : v) j.a.push_back(to_vec_string(row));
    return j;
}
'''


def render_driver(sig: Signature) -> str:
    decl_params = ", ".join(f"{cpp_type(t)} {n}" for t, n in sig.params)
    reads = []
    call_args = []
    for i, (typ, name) in enumerate(sig.params):
        reads.append(
            f"    {cpp_type(typ)} {name} = {emit_from_json(typ, f'args.a.at({i})')};"
        )
        call_args.append(name)
    body_read = "\n".join(reads)
    call = f"{sig.name}({', '.join(call_args)})"
    return f"""#include "oa_json.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

{HELPERS}

{cpp_type(sig.returns)} {sig.name}({decl_params});

int main() {{
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string raw((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
    try {{
        Json root = json_parse(raw);
        const Json& args = root.at("args");
        if (args.type != Json::ARR) throw std::runtime_error("args must be an array");
        if (args.a.size() != {len(sig.params)}) throw std::runtime_error("wrong arity");
{body_read}
        {cpp_type(sig.returns)} result = {call};
        std::cout << json_dump({emit_to_json(sig.returns, "result")}) << "\\n";
        return 0;
    }} catch (const std::exception& ex) {{
        std::cerr << "driver error: " << ex.what() << "\\n";
        return 2;
    }}
}}
"""


def render_stub(sig: Signature) -> str:
    params = ", ".join(f"{cpp_type(t)} {n}" for t, n in sig.params)
    zero = {
        "int": "0",
        "long long": "0",
        "bool": "false",
        "string": '""',
        "vector<int>": "{}",
        "vector<long long>": "{}",
        "vector<string>": "{}",
        "vector<vector<int>>": "{}",
        "vector<vector<string>>": "{}",
    }[sig.returns]
    ret = cpp_type(sig.returns)
    return f"""#include <string>
#include <vector>

// Implement the function from spec.md. Do not add main().
{ret} {sig.name}({params}) {{
    return {zero};
}}
"""

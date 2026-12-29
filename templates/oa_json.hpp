#pragma once
// Minimal JSON for the OA driver: objects, arrays, strings, ints, bools, null.
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

struct Json {
    enum Type { NUL, BOOL, NUM, STR, ARR, OBJ } type = NUL;
    bool b = false;
    std::string num;
    std::string s;
    std::vector<Json> a;
    std::vector<std::pair<std::string, Json>> o;

    static Json null() { return {}; }
    static Json boolean(bool v) {
        Json j;
        j.type = BOOL;
        j.b = v;
        return j;
    }
    static Json number(long long v) {
        Json j;
        j.type = NUM;
        j.num = std::to_string(v);
        return j;
    }
    static Json str(std::string v) {
        Json j;
        j.type = STR;
        j.s = std::move(v);
        return j;
    }
    static Json arr() {
        Json j;
        j.type = ARR;
        return j;
    }
    static Json obj() {
        Json j;
        j.type = OBJ;
        return j;
    }

    const Json& at(const std::string& key) const {
        for (const auto& kv : o) {
            if (kv.first == key) return kv.second;
        }
        throw std::runtime_error("missing key: " + key);
    }
};

inline void json_skip(const std::string& in, size_t& i) {
    while (i < in.size() && std::isspace(static_cast<unsigned char>(in[i]))) ++i;
}

inline Json json_parse_value(const std::string& in, size_t& i);

inline std::string json_parse_string(const std::string& in, size_t& i) {
    if (i >= in.size() || in[i] != '"') throw std::runtime_error("expected string");
    ++i;
    std::string out;
    while (i < in.size()) {
        char c = in[i++];
        if (c == '"') return out;
        if (c == '\\') {
            if (i >= in.size()) throw std::runtime_error("bad escape");
            char e = in[i++];
            switch (e) {
                case '"':
                case '\\':
                case '/': out.push_back(e); break;
                case 'b': out.push_back('\b'); break;
                case 'f': out.push_back('\f'); break;
                case 'n': out.push_back('\n'); break;
                case 'r': out.push_back('\r'); break;
                case 't': out.push_back('\t'); break;
                case 'u': {
                    if (i + 4 > in.size()) throw std::runtime_error("bad unicode");
                    unsigned code = 0;
                    for (int k = 0; k < 4; ++k) {
                        char h = in[i++];
                        code <<= 4;
                        if (h >= '0' && h <= '9') code |= static_cast<unsigned>(h - '0');
                        else if (h >= 'a' && h <= 'f') code |= static_cast<unsigned>(h - 'a' + 10);
                        else if (h >= 'A' && h <= 'F') code |= static_cast<unsigned>(h - 'A' + 10);
                        else throw std::runtime_error("bad unicode");
                    }
                    if (code < 0x80) out.push_back(static_cast<char>(code));
                    else if (code < 0x800) {
                        out.push_back(static_cast<char>(0xC0 | (code >> 6)));
                        out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
                    } else {
                        out.push_back(static_cast<char>(0xE0 | (code >> 12)));
                        out.push_back(static_cast<char>(0x80 | ((code >> 6) & 0x3F)));
                        out.push_back(static_cast<char>(0x80 | (code & 0x3F)));
                    }
                    break;
                }
                default: throw std::runtime_error("bad escape");
            }
        } else {
            out.push_back(c);
        }
    }
    throw std::runtime_error("unterminated string");
}

inline Json json_parse_value(const std::string& in, size_t& i) {
    json_skip(in, i);
    if (i >= in.size()) throw std::runtime_error("unexpected end of json");
    char c = in[i];
    if (c == 'n') {
        if (in.compare(i, 4, "null") != 0) throw std::runtime_error("bad null");
        i += 4;
        return Json::null();
    }
    if (c == 't') {
        if (in.compare(i, 4, "true") != 0) throw std::runtime_error("bad true");
        i += 4;
        return Json::boolean(true);
    }
    if (c == 'f') {
        if (in.compare(i, 5, "false") != 0) throw std::runtime_error("bad false");
        i += 5;
        return Json::boolean(false);
    }
    if (c == '"') return Json::str(json_parse_string(in, i));
    if (c == '[') {
        ++i;
        Json j = Json::arr();
        json_skip(in, i);
        if (i < in.size() && in[i] == ']') {
            ++i;
            return j;
        }
        while (true) {
            j.a.push_back(json_parse_value(in, i));
            json_skip(in, i);
            if (i < in.size() && in[i] == ',') {
                ++i;
                continue;
            }
            if (i < in.size() && in[i] == ']') {
                ++i;
                return j;
            }
            throw std::runtime_error("bad array");
        }
    }
    if (c == '{') {
        ++i;
        Json j = Json::obj();
        json_skip(in, i);
        if (i < in.size() && in[i] == '}') {
            ++i;
            return j;
        }
        while (true) {
            json_skip(in, i);
            std::string key = json_parse_string(in, i);
            json_skip(in, i);
            if (i >= in.size() || in[i] != ':') throw std::runtime_error("expected colon");
            ++i;
            j.o.emplace_back(std::move(key), json_parse_value(in, i));
            json_skip(in, i);
            if (i < in.size() && in[i] == ',') {
                ++i;
                continue;
            }
            if (i < in.size() && in[i] == '}') {
                ++i;
                return j;
            }
            throw std::runtime_error("bad object");
        }
    }
    if (c == '-' || std::isdigit(static_cast<unsigned char>(c))) {
        size_t start = i;
        if (in[i] == '-') ++i;
        if (i >= in.size() || !std::isdigit(static_cast<unsigned char>(in[i]))) {
            throw std::runtime_error("bad number");
        }
        while (i < in.size() && std::isdigit(static_cast<unsigned char>(in[i]))) ++i;
        if (i < in.size() && (in[i] == '.' || in[i] == 'e' || in[i] == 'E')) {
            throw std::runtime_error("only integer json numbers are supported");
        }
        Json j;
        j.type = Json::NUM;
        j.num = in.substr(start, i - start);
        return j;
    }
    throw std::runtime_error("bad json value");
}

inline Json json_parse(const std::string& in) {
    size_t i = 0;
    Json j = json_parse_value(in, i);
    json_skip(in, i);
    if (i != in.size()) throw std::runtime_error("trailing json");
    return j;
}

inline std::string json_escape(const std::string& s) {
    std::string out = "\"";
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (c < 0x20) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", c);
                    out += buf;
                } else {
                    out.push_back(static_cast<char>(c));
                }
        }
    }
    out.push_back('"');
    return out;
}

inline std::string json_dump(const Json& j) {
    switch (j.type) {
        case Json::NUL: return "null";
        case Json::BOOL: return j.b ? "true" : "false";
        case Json::NUM: return j.num;
        case Json::STR: return json_escape(j.s);
        case Json::ARR: {
            std::string out = "[";
            for (size_t i = 0; i < j.a.size(); ++i) {
                if (i) out += ",";
                out += json_dump(j.a[i]);
            }
            out += "]";
            return out;
        }
        case Json::OBJ: {
            std::string out = "{";
            for (size_t i = 0; i < j.o.size(); ++i) {
                if (i) out += ",";
                out += json_escape(j.o[i].first);
                out += ":";
                out += json_dump(j.o[i].second);
            }
            out += "}";
            return out;
        }
    }
    return "null";
}

inline int json_int(const Json& j) {
    if (j.type != Json::NUM) throw std::runtime_error("expected int");
    return std::stoi(j.num);
}
inline long long json_ll(const Json& j) {
    if (j.type != Json::NUM) throw std::runtime_error("expected long long");
    return std::stoll(j.num);
}
inline bool json_bool(const Json& j) {
    if (j.type != Json::BOOL) throw std::runtime_error("expected bool");
    return j.b;
}
inline std::string json_string(const Json& j) {
    if (j.type != Json::STR) throw std::runtime_error("expected string");
    return j.s;
}

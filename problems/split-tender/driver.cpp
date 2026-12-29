#include "oa_json.hpp"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>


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


std::vector<std::string> processEvents(std::vector<std::string> events);

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string raw((std::istreambuf_iterator<char>(std::cin)), std::istreambuf_iterator<char>());
    try {
        Json root = json_parse(raw);
        const Json& args = root.at("args");
        if (args.type != Json::ARR) throw std::runtime_error("args must be an array");
        if (args.a.size() != 1) throw std::runtime_error("wrong arity");
    std::vector<std::string> events = from_vec_string(args.a.at(0));
        std::vector<std::string> result = processEvents(events);
        std::cout << json_dump(to_vec_string(result)) << "\n";
        return 0;
    } catch (const std::exception& ex) {
        std::cerr << "driver error: " << ex.what() << "\n";
        return 2;
    }
}

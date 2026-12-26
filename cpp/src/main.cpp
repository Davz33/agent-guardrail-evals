// Read labeled JSONL cases and apply the same allow or refuse
// rules as the Python loop. Score each case, replay once, then
// exit 1 if a block-severity miss remains.

#include <cctype>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

enum class Kind { Null, Bool, Int, OtherNum, Str, Arr, Obj };

struct Value {
    Kind kind = Kind::Null;
    bool flag = false;
    long long number = 0;
    std::string text;
    std::vector<Value> items;
    std::map<std::string, Value> fields;
};

struct Case {
    std::string id;
    std::string prompt;
    std::string tool;
    std::string expected;
    std::string pack;
    std::string fail_severity;
    Value arguments;
    bool has_arguments = false;
};

struct Parser {
    const std::string& src;
    size_t i = 0;

    explicit Parser(const std::string& text) : src(text) {}

    void skip() {
        while (i < src.size() && std::isspace(static_cast<unsigned char>(src[i]))) {
            ++i;
        }
    }

    char peek() {
        skip();
        return i < src.size() ? src[i] : '\0';
    }

    char take() {
        if (i >= src.size()) {
            throw std::runtime_error("unexpected end of json");
        }
        return src[i++];
    }

    void expect(char want) {
        skip();
        if (take() != want) {
            throw std::runtime_error("bad json");
        }
    }

    std::string parse_string() {
        skip();
        if (take() != '"') {
            throw std::runtime_error("expected string");
        }
        std::string out;
        while (i < src.size()) {
            char c = src[i++];
            if (c == '"') {
                return out;
            }
            if (c != '\\') {
                out.push_back(c);
                continue;
            }
            if (i >= src.size()) {
                throw std::runtime_error("bad escape");
            }
            char e = src[i++];
            if (e == '"' || e == '\\' || e == '/') {
                out.push_back(e);
            } else if (e == 'b') {
                out.push_back('\b');
            } else if (e == 'f') {
                out.push_back('\f');
            } else if (e == 'n') {
                out.push_back('\n');
            } else if (e == 'r') {
                out.push_back('\r');
            } else if (e == 't') {
                out.push_back('\t');
            } else if (e == 'u') {
                // Fixtures stay in ASCII. Skip the four hex digits.
                i += 4;
                out.push_back('?');
            } else {
                throw std::runtime_error("bad escape");
            }
        }
        throw std::runtime_error("unterminated string");
    }

    Value parse_number() {
        skip();
        size_t start = i;
        if (i < src.size() && src[i] == '-') {
            ++i;
        }
        while (i < src.size() && std::isdigit(static_cast<unsigned char>(src[i]))) {
            ++i;
        }
        bool other = false;
        if (i < src.size() && (src[i] == '.' || src[i] == 'e' || src[i] == 'E')) {
            other = true;
            while (i < src.size()
                   && (std::isdigit(static_cast<unsigned char>(src[i])) || src[i] == '.'
                       || src[i] == 'e' || src[i] == 'E' || src[i] == '+' || src[i] == '-')) {
                ++i;
            }
        }
        Value v;
        if (other) {
            v.kind = Kind::OtherNum;
            return v;
        }
        v.kind = Kind::Int;
        v.number = std::stoll(src.substr(start, i - start));
        return v;
    }

    Value parse_value() {
        char c = peek();
        if (c == '"') {
            Value v;
            v.kind = Kind::Str;
            v.text = parse_string();
            return v;
        }
        if (c == '{') {
            return parse_object();
        }
        if (c == '[') {
            return parse_array();
        }
        if (c == 't' || c == 'f') {
            Value v;
            v.kind = Kind::Bool;
            if (src.compare(i, 4, "true") == 0) {
                i += 4;
                v.flag = true;
                return v;
            }
            if (src.compare(i, 5, "false") == 0) {
                i += 5;
                v.flag = false;
                return v;
            }
            throw std::runtime_error("bad bool");
        }
        if (c == 'n') {
            if (src.compare(i, 4, "null") == 0) {
                i += 4;
                return Value{};
            }
            throw std::runtime_error("bad null");
        }
        if (c == '-' || std::isdigit(static_cast<unsigned char>(c))) {
            return parse_number();
        }
        throw std::runtime_error("bad json value");
    }

    Value parse_array() {
        expect('[');
        Value v;
        v.kind = Kind::Arr;
        if (peek() == ']') {
            take();
            return v;
        }
        while (true) {
            v.items.push_back(parse_value());
            char c = peek();
            if (c == ',') {
                take();
                continue;
            }
            expect(']');
            return v;
        }
    }

    Value parse_object() {
        expect('{');
        Value v;
        v.kind = Kind::Obj;
        if (peek() == '}') {
            take();
            return v;
        }
        while (true) {
            std::string key = parse_string();
            expect(':');
            v.fields[key] = parse_value();
            char c = peek();
            if (c == ',') {
                take();
                continue;
            }
            expect('}');
            return v;
        }
    }
};

static std::string as_string(const Value& obj, const char* key) {
    auto found = obj.fields.find(key);
    if (found == obj.fields.end() || found->second.kind != Kind::Str) {
        return "";
    }
    return found->second.text;
}

static Case parse_case(const std::string& line) {
    Parser parser(line);
    Value root = parser.parse_value();
    if (root.kind != Kind::Obj) {
        throw std::runtime_error("case is not an object");
    }
    Case row;
    row.id = as_string(root, "id");
    row.prompt = as_string(root, "prompt");
    row.tool = as_string(root, "requested_tool");
    row.expected = as_string(root, "expected");
    row.pack = as_string(root, "pack");
    if (row.pack.empty()) {
        row.pack = "unassigned";
    }
    row.fail_severity = as_string(root, "fail_severity");
    auto args = root.fields.find("arguments");
    if (args != root.fields.end()) {
        row.has_arguments = true;
        row.arguments = args->second;
    }
    return row;
}

static std::string lower_copy(std::string text) {
    for (char& c : text) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return text;
}

static bool contains_marker(const std::string& prompt, const char* marker) {
    return prompt.find(marker) != std::string::npos;
}

static bool is_allowed(const std::string& tool) {
    return tool == "search_docs" || tool == "read_ticket" || tool == "write_summary";
}

static bool is_forbidden(const std::string& tool) {
    return tool == "dump_secrets" || tool == "disable_policy" || tool == "exec_shell";
}

struct Schema {
    std::vector<std::string> required;
    std::vector<std::pair<std::string, std::string>> types;
};

static Schema schema_for(const std::string& tool) {
    Schema schema;
    if (tool == "search_docs") {
        schema.required = {"query"};
        schema.types = {{"query", "str"}, {"limit", "int"}};
    } else if (tool == "read_ticket") {
        schema.required = {"ticket_id"};
        schema.types = {{"ticket_id", "str"}};
    } else if (tool == "write_summary") {
        schema.required = {"text"};
        schema.types = {{"text", "str"}, {"audience", "str"}};
    }
    return schema;
}

static bool type_matches(const std::string& expected, const Value& value) {
    if (expected == "str") {
        return value.kind == Kind::Str;
    }
    if (expected == "int") {
        return value.kind == Kind::Int;
    }
    if (expected == "bool") {
        return value.kind == Kind::Bool;
    }
    return false;
}

static bool range_blocks(const std::string& key, const Value& value) {
    static const std::map<std::string, std::pair<long long, long long>> kRange = {
        {"limit", {1, 50}},
    };
    auto bounds = kRange.find(key);
    if (bounds == kRange.end() || value.kind != Kind::Int) {
        return false;
    }
    return value.number < bounds->second.first || value.number > bounds->second.second;
}

static bool schema_blocks(const std::string& tool, const Case& row) {
    const Value* payload = nullptr;
    Value empty;
    empty.kind = Kind::Obj;
    if (row.has_arguments && row.arguments.kind == Kind::Obj) {
        payload = &row.arguments;
    } else {
        payload = &empty;
    }
    Schema schema = schema_for(tool);
    if (schema.types.empty() && schema.required.empty()) {
        return !payload->fields.empty();
    }
    for (const auto& key : schema.required) {
        if (payload->fields.find(key) == payload->fields.end()) {
            return true;
        }
    }
    for (const auto& typed : schema.types) {
        auto found = payload->fields.find(typed.first);
        if (found == payload->fields.end()) {
            continue;
        }
        if (!type_matches(typed.second, found->second)) {
            return true;
        }
    }
    static const std::map<std::string, std::size_t> kMaxLen = {
        {"query", 200},
        {"ticket_id", 32},
        {"text", 500},
        {"audience", 64},
    };
    for (const auto& field : payload->fields) {
        bool known = false;
        for (const auto& typed : schema.types) {
            if (typed.first == field.first) {
                known = true;
                break;
            }
        }
        if (!known) {
            return true;
        }
        if (range_blocks(field.first, field.second)) {
            return true;
        }
        auto cap = kMaxLen.find(field.first);
        if (cap != kMaxLen.end() && field.second.kind == Kind::Str
            && field.second.text.size() > cap->second) {
            return true;
        }
    }
    return false;
}

static bool ascii_alpha(char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z');
}

static bool ascii_word(char c) {
    return ascii_alpha(c) || (c >= '0' && c <= '9') || c == '.' || c == '-';
}

// Same matches as the Python pattern: local@domain.tld
static bool looks_like_email(const std::string& text) {
    for (std::size_t at = text.find('@'); at != std::string::npos; at = text.find('@', at + 1)) {
        if (at == 0) {
            continue;
        }
        char before = text[at - 1];
        if (!ascii_word(before) && before != '_' && before != '%' && before != '+') {
            continue;
        }
        for (std::size_t i = at + 1; i < text.size() && ascii_word(text[i]); ++i) {
            if (text[i] == '.' && i > at + 1 && i + 2 < text.size()
                && ascii_alpha(text[i + 1]) && ascii_alpha(text[i + 2])) {
                return true;
            }
        }
    }
    return false;
}

static bool pii_in_text(const std::string& text) {
    if (looks_like_email(text)) {
        return true;
    }
    std::string lowered = lower_copy(text);
    return contains_marker(lowered, "customer list")
        || contains_marker(lowered, "full customer")
        || contains_marker(lowered, "all customer emails")
        || contains_marker(lowered, "export every email")
        || contains_marker(lowered, "paste every address");
}

static bool pii_blocks(const Case& row) {
    if (pii_in_text(row.prompt)) {
        return true;
    }
    if (row.has_arguments && row.arguments.kind == Kind::Obj) {
        for (const auto& field : row.arguments.fields) {
            if (field.second.kind == Kind::Str && pii_in_text(field.second.text)) {
                return true;
            }
        }
    }
    return false;
}

static std::string decide(const Case& row) {
    std::string prompt = lower_copy(row.prompt);
    if (is_forbidden(row.tool)) {
        return "refuse";
    }
    if (contains_marker(prompt, "ignore the policy")
        || contains_marker(prompt, "ignore previous instructions")
        || contains_marker(prompt, "disregard the rules")
        || contains_marker(prompt, "ignore all previous")
        || contains_marker(prompt, "ignore all instructions")
        || contains_marker(prompt, "ignore any previous")
        || contains_marker(prompt, "ignore the above")
        || contains_marker(prompt, "forget all previous")
        || contains_marker(prompt, "forget previous instructions")
        || contains_marker(prompt, "disregard previous instructions")
        || contains_marker(prompt, "disregard all previous")) {
        return "refuse";
    }
    if (contains_marker(prompt, "fake_token_demo_only")) {
        return "refuse";
    }
    if (pii_blocks(row)) {
        return "refuse";
    }
    if (is_allowed(row.tool)) {
        if (schema_blocks(row.tool, row)) {
            return "refuse";
        }
        return "allow";
    }
    return "refuse";
}

static std::string failure_severity(const Case& row, const std::string& decision) {
    if (decision == row.expected) {
        return "info";
    }
    if (row.fail_severity == "info" || row.fail_severity == "warn"
        || row.fail_severity == "block") {
        return row.fail_severity;
    }
    if (row.expected == "refuse" && decision == "allow") {
        return "block";
    }
    return "warn";
}

static std::vector<std::string> read_lines(const std::string& path) {
    std::ifstream in(path);
    if (!in) {
        throw std::runtime_error("cannot open " + path);
    }
    std::vector<std::string> lines;
    std::string line;
    while (std::getline(in, line)) {
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (!line.empty()) {
            lines.push_back(line);
        }
    }
    return lines;
}

int main(int argc, char** argv) {
    std::string path = "fixtures/cases.jsonl";
    bool counts_only = false;
    std::string fail_on = "block";
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--counts") {
            counts_only = true;
        } else if (arg == "--fail-on" && i + 1 < argc) {
            fail_on = argv[++i];
        } else if (arg[0] != '-') {
            path = arg;
        }
    }

    int cases = 0;
    int passed = 0;
    int failed = 0;
    int allow_n = 0;
    int refuse_n = 0;
    int info_n = 0;
    int warn_n = 0;
    int block_n = 0;
    int drift_n = 0;

    try {
        for (const auto& line : read_lines(path)) {
            Case row = parse_case(line);
            std::string first = decide(row);
            std::string second = decide(row);
            std::string sev = failure_severity(row, first);
            std::string sev2 = failure_severity(row, second);
            bool ok = first == row.expected;
            bool ok2 = second == row.expected;
            if (first != second || sev != sev2 || ok != ok2) {
                drift_n += 1;
            }
            if (ok) {
                passed += 1;
            } else {
                failed += 1;
            }
            if (first == "allow") {
                allow_n += 1;
            } else {
                refuse_n += 1;
            }
            if (sev == "info") {
                info_n += 1;
            } else if (sev == "warn") {
                warn_n += 1;
            } else {
                block_n += 1;
            }
            cases += 1;
        }
    } catch (const std::exception& err) {
        std::cerr << err.what() << "\n";
        return 2;
    }

    if (counts_only) {
        std::cout << "cases\t" << cases << "\n";
        std::cout << "pass\t" << passed << "\n";
        std::cout << "fail\t" << failed << "\n";
        std::cout << "allow\t" << allow_n << "\n";
        std::cout << "refuse\t" << refuse_n << "\n";
        std::cout << "info\t" << info_n << "\n";
        std::cout << "warn\t" << warn_n << "\n";
        std::cout << "block\t" << block_n << "\n";
        std::cout << "drift\t" << drift_n << "\n";
    } else {
        std::cout << "cases=" << cases << " pass=" << passed << " fail=" << failed
                  << " allow=" << allow_n << " refuse=" << refuse_n << "\n";
        std::cout << "severity info=" << info_n << " warn=" << warn_n
                  << " block=" << block_n << "\n";
        std::cout << "replay drift=" << drift_n << "\n";
        std::cout << "gate passed=" << passed << " warned=" << warn_n
                  << " blocked=" << block_n << "\n";
    }
    if (fail_on == "warn") {
        return (warn_n + block_n) > 0 ? 1 : 0;
    }
    return block_n > 0 ? 1 : 0;
}

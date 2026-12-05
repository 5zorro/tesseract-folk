// The strict JSON parser: see json.hpp for the rules and why.
#include "json.hpp"

#include <algorithm>
#include <charconv>
#include <cstdint>
#include <limits>
#include <system_error>

namespace tf {
namespace json {
namespace {

bool is_digit(char c) { return c >= '0' && c <= '9'; }   // not isdigit: a negative char is UB there

int hex_value(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

void append_utf8(std::string &out, std::uint32_t cp) {
    // Lone surrogates (which Python's json accepts) come out as their 3-byte form.
    if (cp < 0x80) {
        out.push_back(static_cast<char>(cp));
    } else if (cp < 0x800) {
        out.push_back(static_cast<char>(0xC0u | (cp >> 6)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else if (cp < 0x10000) {
        out.push_back(static_cast<char>(0xE0u | (cp >> 12)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    } else {
        out.push_back(static_cast<char>(0xF0u | (cp >> 18)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
        out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
    }
}

// For a number token that from_chars called out of range: true if it is too
// big (Python makes it +-inf), false if too small (Python makes it +-0.0).
// The token has passed the grammar check. Its size is the position of its
// first nonzero digit plus its exponent.
bool overflows(const char *tok, std::size_t len) {
    std::size_t k = (tok[0] == '-') ? 1 : 0;
    long long magnitude = 0;   // value is in [10^magnitude, 10^(magnitude+1)) before the exponent
    if (tok[k] != '0') {
        long long int_digits = 0;
        while (k < len && is_digit(tok[k])) { ++int_digits; ++k; }
        magnitude = int_digits - 1;
        if (k < len && tok[k] == '.') {
            ++k;
            while (k < len && is_digit(tok[k])) ++k;
        }
    } else {
        ++k;                                   // the lone leading 0
        long long zeros = 0;
        if (k < len && tok[k] == '.') {
            ++k;
            while (k < len && tok[k] == '0') { ++zeros; ++k; }
            while (k < len && is_digit(tok[k])) ++k;
        }
        magnitude = -(zeros + 1);
    }
    long long exponent = 0;
    if (k < len && (tok[k] == 'e' || tok[k] == 'E')) {
        ++k;
        bool negative = false;
        if (tok[k] == '+' || tok[k] == '-') { negative = tok[k] == '-'; ++k; }
        while (k < len && is_digit(tok[k])) {
            exponent = std::min<long long>(exponent * 10 + (tok[k] - '0'), 1000000000LL);   // saturates
            ++k;
        }
        if (negative) exponent = -exponent;
    }
    return magnitude + exponent > 0;
}

class Parser {
public:
    Parser(const char *buf, std::size_t len, const Limits &limits) : p_(buf), n_(len), lim_(limits) {}

    Result run(Value &out) {
        if (n_ > lim_.max_bytes) return Result{Error::Limit, 0, "input larger than the size limit"};
        skip_ws();
        if (!value(out, 0)) return res_;
        skip_ws();
        if (i_ != n_) return Result{Error::Parse, i_, "trailing data after the document"};
        return Result{};
    }

private:
    const char *p_;
    std::size_t n_;
    const Limits &lim_;
    std::size_t i_ = 0;
    std::size_t nodes_ = 0;
    Result res_;

    bool fail(Error e, std::size_t off, const char *what) {
        res_ = Result{e, off, what};
        return false;
    }

    unsigned char byte(std::size_t k) const { return static_cast<unsigned char>(p_[k]); }   // caller checks k < n_
    bool peek_is(char c) const { return i_ < n_ && p_[i_] == c; }

    void skip_ws() {
        while (i_ < n_ && (p_[i_] == ' ' || p_[i_] == '\t' || p_[i_] == '\n' || p_[i_] == '\r')) ++i_;
    }

    bool literal(const char *word, std::size_t wlen) {
        if (n_ - i_ < wlen) return false;
        for (std::size_t k = 0; k < wlen; ++k)
            if (p_[i_ + k] != word[k]) return false;
        i_ += wlen;
        return true;
    }

    static bool non_finite(Value &v, double x) {
        v.kind = Kind::NonFinite;
        v.num = x;
        return true;
    }

    bool value(Value &v, std::size_t depth) {
        if (++nodes_ > lim_.max_nodes) return fail(Error::Limit, i_, "too many values");
        if (i_ >= n_) return fail(Error::Parse, i_, "unexpected end of input");
        switch (p_[i_]) {
        case '{': return object(v, depth);
        case '[': return array(v, depth);
        case '"': v.kind = Kind::String; return string(nullptr);
        case 't': if (literal("true", 4)) { v.kind = Kind::True; return true; } break;
        case 'f': if (literal("false", 5)) { v.kind = Kind::False; return true; } break;
        case 'n': if (literal("null", 4)) { v.kind = Kind::Null; return true; } break;
        case 'N':
            if (literal("NaN", 3)) return non_finite(v, std::numeric_limits<double>::quiet_NaN());
            break;
        case 'I':
            if (literal("Infinity", 8)) return non_finite(v, std::numeric_limits<double>::infinity());
            break;
        default:
            if (p_[i_] == '-' || is_digit(p_[i_])) return number(v);
            break;
        }
        return fail(Error::Parse, i_, "unexpected character");
    }

    bool array(Value &v, std::size_t depth) {
        if (depth + 1 > lim_.max_depth) return fail(Error::Limit, i_, "nested too deep");
        v.kind = Kind::Array;
        ++i_;
        skip_ws();
        if (peek_is(']')) { ++i_; return true; }
        for (;;) {
            v.items.emplace_back();
            // The reference stays valid: nothing else is added to v.items until value() returns.
            if (!value(v.items.back(), depth + 1)) return false;
            skip_ws();
            if (peek_is(',')) { ++i_; skip_ws(); continue; }
            if (peek_is(']')) { ++i_; return true; }
            return fail(Error::Parse, i_, "expected ',' or ']'");
        }
    }

    bool object(Value &v, std::size_t depth) {
        if (depth + 1 > lim_.max_depth) return fail(Error::Limit, i_, "nested too deep");
        const std::size_t start = i_;
        v.kind = Kind::Object;
        ++i_;
        skip_ws();
        if (peek_is('}')) { ++i_; return true; }
        for (;;) {
            if (!peek_is('"')) return fail(Error::Parse, i_, "expected a key");
            std::string key;
            if (!string(&key)) return false;
            skip_ws();
            if (!peek_is(':')) return fail(Error::Parse, i_, "expected ':'");
            ++i_;
            skip_ws();
            v.keys.push_back(std::move(key));
            v.items.emplace_back();
            if (!value(v.items.back(), depth + 1)) return false;
            skip_ws();
            if (peek_is(',')) { ++i_; skip_ws(); continue; }
            if (peek_is('}')) { ++i_; return unique_keys(v, start); }
            return fail(Error::Parse, i_, "expected ',' or '}'");
        }
    }

    bool unique_keys(const Value &v, std::size_t start) {
        std::vector<const std::string *> sorted;
        sorted.reserve(v.keys.size());
        for (const std::string &k : v.keys) sorted.push_back(&k);
        std::sort(sorted.begin(), sorted.end(),
                  [](const std::string *a, const std::string *b) { return *a < *b; });
        for (std::size_t k = 1; k < sorted.size(); ++k)
            if (*sorted[k] == *sorted[k - 1]) return fail(Error::Parse, start, "a key appears twice in one object");
        return true;
    }

    // Length of a valid UTF-8 sequence of 2-4 bytes at k, or 0 if invalid
    // (overlong forms, encoded surrogates and code points past U+10FFFF are invalid).
    std::size_t utf8_len(std::size_t k) const {
        const unsigned char c = byte(k);
        std::size_t len = 0;
        std::uint32_t cp = 0;
        if (c >= 0xC2 && c <= 0xDF) { len = 2; cp = c & 0x1Fu; }
        else if (c >= 0xE0 && c <= 0xEF) { len = 3; cp = c & 0x0Fu; }
        else if (c >= 0xF0 && c <= 0xF4) { len = 4; cp = c & 0x07u; }
        else return 0;
        if (n_ - k < len) return 0;
        for (std::size_t j = 1; j < len; ++j) {
            const unsigned char d = byte(k + j);
            if ((d & 0xC0u) != 0x80u) return 0;
            cp = (cp << 6) | (d & 0x3Fu);
        }
        if (len == 3 && (cp < 0x800 || (cp >= 0xD800 && cp <= 0xDFFF))) return 0;
        if (len == 4 && (cp < 0x10000 || cp > 0x10FFFF)) return 0;
        return len;
    }

    bool hex4(std::size_t k, std::uint32_t &cp) const {   // caller checks k + 4 <= n_
        cp = 0;
        for (std::size_t j = 0; j < 4; ++j) {
            const int h = hex_value(p_[k + j]);
            if (h < 0) return false;
            cp = (cp << 4) | static_cast<std::uint32_t>(h);
        }
        return true;
    }

    bool escape(std::string *out) {
        if (n_ - i_ < 2) return fail(Error::Parse, i_, "unterminated escape");
        char simple = 0;
        switch (p_[i_ + 1]) {
        case '"': simple = '"'; break;
        case '\\': simple = '\\'; break;
        case '/': simple = '/'; break;
        case 'b': simple = '\b'; break;
        case 'f': simple = '\f'; break;
        case 'n': simple = '\n'; break;
        case 'r': simple = '\r'; break;
        case 't': simple = '\t'; break;
        case 'u': break;
        default: return fail(Error::Parse, i_, "bad escape");
        }
        if (p_[i_ + 1] != 'u') {
            if (out) out->push_back(simple);
            i_ += 2;
            return true;
        }
        std::uint32_t cp = 0;
        if (n_ - i_ < 6 || !hex4(i_ + 2, cp)) return fail(Error::Parse, i_, "bad \\u escape");
        i_ += 6;
        // A high surrogate followed by an escaped low one is one code point (as in Python).
        if (cp >= 0xD800 && cp <= 0xDBFF && n_ - i_ >= 6 && p_[i_] == '\\' && p_[i_ + 1] == 'u') {
            std::uint32_t low = 0;
            if (hex4(i_ + 2, low) && low >= 0xDC00 && low <= 0xDFFF) {
                cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00);
                i_ += 6;
            }
        }
        if (out) append_utf8(*out, cp);
        return true;
    }

    bool string(std::string *out) {
        const std::size_t start = i_;
        ++i_;
        for (;;) {
            if (i_ >= n_) return fail(Error::Parse, start, "unterminated string");
            const unsigned char c = byte(i_);
            if (c == '"') { ++i_; return true; }
            if (c < 0x20) return fail(Error::Parse, i_, "control character in a string");
            if (c == '\\') {
                if (!escape(out)) return false;
                continue;
            }
            if (c < 0x80) {
                if (out) out->push_back(static_cast<char>(c));
                ++i_;
                continue;
            }
            const std::size_t len = utf8_len(i_);
            if (len == 0) return fail(Error::Parse, i_, "invalid UTF-8");
            if (out) out->append(p_ + i_, len);
            i_ += len;
        }
    }

    bool digits() {   // one or more
        if (!(i_ < n_ && is_digit(p_[i_]))) return false;
        while (i_ < n_ && is_digit(p_[i_])) ++i_;
        return true;
    }

    bool number(Value &v) {
        const std::size_t start = i_;
        if (p_[i_] == '-') {
            if (literal("-Infinity", 9)) return non_finite(v, -std::numeric_limits<double>::infinity());
            ++i_;
        }
        if (i_ < n_ && p_[i_] == '0') {
            ++i_;
        } else if (!digits()) {
            return fail(Error::Parse, start, "bad number");
        }
        bool integer = true;   // Python's json reads "-0" as the int 0, which becomes +0.0
        if (peek_is('.')) {
            ++i_;
            integer = false;
            if (!digits()) return fail(Error::Parse, start, "bad number");
        }
        if (peek_is('e') || peek_is('E')) {
            integer = false;
            ++i_;
            if (peek_is('+') || peek_is('-')) ++i_;
            if (!digits()) return fail(Error::Parse, start, "bad number");
        }
        const std::size_t len = i_ - start;
        if (len > kMaxNumberChars) return fail(Error::Limit, start, "number longer than 64 characters");
        char tok[kMaxNumberChars];
        std::copy(p_ + start, p_ + i_, tok);
        double x = 0.0;
        const std::from_chars_result r = std::from_chars(tok, tok + len, x);
        if (r.ptr != tok + len) return fail(Error::Parse, start, "bad number");
        if (r.ec == std::errc()) {
            v.kind = Kind::Number;
            v.num = (integer && x == 0.0) ? 0.0 : x;
            return true;
        }
        if (r.ec == std::errc::result_out_of_range) {
            const bool negative = tok[0] == '-';
            if (overflows(tok, len)) {
                v.kind = Kind::NonFinite;
                v.num = negative ? -std::numeric_limits<double>::infinity() : std::numeric_limits<double>::infinity();
            } else {
                v.kind = Kind::Number;
                v.num = negative ? -0.0 : 0.0;
            }
            return true;
        }
        return fail(Error::Parse, start, "bad number");
    }
};

}  // namespace

const Value *find(const Value &object, const char *key) {
    for (std::size_t k = 0; k < object.keys.size(); ++k)
        if (object.keys[k] == key) return &object.items[k];
    return nullptr;
}

Result parse(const char *buf, std::size_t len, const Limits &limits, Value &out) {
    out = Value{};
    Parser parser(buf, len, limits);
    return parser.run(out);
}

}  // namespace json
}  // namespace tf

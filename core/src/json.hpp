// A strict JSON parser for untrusted input (brain and snapshot files can come
// from other players: docs/SAFETY.md section 4).
//
// RFC 8259 plus the three tokens Python's json module writes for non-finite
// floats (NaN, Infinity, -Infinity), so a file Python wrote always parses; the
// brain loader then rejects them, as Python's Brain.check does. Hazards and
// guards are the C memory-safety expert's (notes section 6 item 12):
// - never reads past `len` and never calls strtod/strlen on the input (a zero
//   byte is an ordinary bad byte here);
// - depth is checked before each recursion, the node count and each number's
//   length are capped (Limits);
// - numbers are checked against the JSON grammar by hand, then converted with
//   std::from_chars, which ignores the locale;
// - a key repeated in one object is an error (Python keeps the last one; the
//   core refuses to guess).
#pragma once

#include <cstddef>
#include <string>
#include <vector>

namespace tf {
namespace json {

enum class Kind : unsigned char { Null, False, True, Number, NonFinite, String, Array, Object };

struct Value {
    Kind kind = Kind::Null;
    double num = 0.0;            // Number: the value. NonFinite: NaN or +-inf.
    std::vector<Value> items;    // Array: the items. Object: the values.
    std::vector<std::string> keys;  // Object: the decoded keys, in the same order as items.
    // String values are checked but not kept: nothing in a brain reads one.
};

struct Limits {
    std::size_t max_bytes;
    std::size_t max_depth;   // arrays and objects nested this deep at most
    std::size_t max_nodes;   // values in the whole document at most
};

// Longest number token accepted (Python's float repr is at most 24 characters).
constexpr std::size_t kMaxNumberChars = 64;

enum class Error { None, Parse, Limit };

struct Result {
    Error error = Error::None;
    std::size_t offset = 0;     // byte offset of the problem
    const char *what = "";      // a fixed message (never the input's text)
};

// Parse `len` bytes. On error, `out` is left in an unspecified but valid state.
Result parse(const char *buf, std::size_t len, const Limits &limits, Value &out);

// The value under `key` in an object (keys are unique), or nullptr.
const Value *find(const Value &object, const char *key);

}  // namespace json
}  // namespace tf

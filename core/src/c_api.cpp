// The C interface (tf_core.h): argument checks, error text, and the wall that
// keeps every C++ exception inside the core.
#include <cstdint>
#include <cstdio>
#include <memory>
#include <new>

#include "brain.hpp"
#include "json.hpp"
#include "tf_core.h"

namespace {

// Write a fixed message (and a byte offset, if any) into err. Formats are
// literals; the input's text is never copied out.
void set_error(char *err, std::size_t errlen, const char *what, bool has_offset = false, std::size_t offset = 0) {
    if (err == nullptr || errlen == 0) return;
    if (has_offset)
        std::snprintf(err, errlen, "%s (at byte %zu)", what, offset);
    else
        std::snprintf(err, errlen, "%s", what);
}

bool overlaps(const double *a, std::size_t na, const double *b, std::size_t nb) {
    // Compared as integers: comparing pointers into different arrays is unspecified.
    const std::uintptr_t a0 = reinterpret_cast<std::uintptr_t>(a);
    const std::uintptr_t b0 = reinterpret_cast<std::uintptr_t>(b);
    const std::uintptr_t a1 = a0 + na * sizeof(double);
    const std::uintptr_t b1 = b0 + nb * sizeof(double);
    return a0 < b1 && b0 < a1;
}

// The one check of a (brain, net) pair: TF_E_ARG for a null brain or a number
// that names no net, TF_E_ABSENT for a net this brain lacks.
std::int32_t net_of(const tf_brain *brain, std::int32_t net, const tf::Net *&out) {
    if (brain == nullptr || net < TF_NET_FORAGER || net > TF_NET_WORKER) return TF_E_ARG;
    const std::size_t k = static_cast<std::size_t>(net);
    if (!brain->b.present[k]) return TF_E_ABSENT;
    out = &brain->b.nets[k];
    return TF_OK;
}

}  // namespace

extern "C" {

uint32_t tf_core_abi_version(void) noexcept { return TF_CORE_ABI_VERSION; }

int32_t tf_brain_load_json(const char *buf, size_t len, tf_brain **out, char *err, size_t errlen) noexcept {
    if (out != nullptr) *out = nullptr;
    if (err != nullptr && errlen > 0) err[0] = '\0';
    try {
        if (out == nullptr || (buf == nullptr && len > 0)) {
            set_error(err, errlen, "null pointer");
            return TF_E_ARG;
        }
        const tf::json::Limits limits{TF_MAX_JSON_BYTES, TF_MAX_DEPTH, tf::kMaxBrainNodes};
        tf::json::Value doc;
        const tf::json::Result r = tf::json::parse(buf, len, limits, doc);
        if (r.error != tf::json::Error::None) {
            set_error(err, errlen, r.what, true, r.offset);
            return r.error == tf::json::Error::Limit ? TF_E_LIMIT : TF_E_PARSE;
        }
        std::unique_ptr<tf_brain> brain(new tf_brain());
        const char *why = "";
        const int32_t code = tf::brain_from_value(doc, brain->b, why);
        if (code != TF_OK) {
            set_error(err, errlen, why);
            return code;
        }
        *out = brain.release();
        return TF_OK;
    } catch (const std::bad_alloc &) {
        set_error(err, errlen, "out of memory");
        return TF_E_NOMEM;
    } catch (...) {
        set_error(err, errlen, "internal error");
        return TF_E_INTERNAL;
    }
}

// No try here, unlike its neighbours: it only reads three numbers, nothing in it can throw.
int32_t tf_brain_shape(const tf_brain *brain, int32_t net, size_t *n_in, size_t *n_hidden, size_t *n_out) noexcept {
    const tf::Net *n = nullptr;
    const int32_t code = net_of(brain, net, n);
    if (code != TF_OK) return code;
    if (n_in != nullptr) *n_in = n->n_in;
    if (n_hidden != nullptr) *n_hidden = n->n_hidden;
    if (n_out != nullptr) *n_out = n->n_out;
    return TF_OK;
}

int32_t tf_brain_forward(const tf_brain *brain, int32_t net, const double *in, size_t n_in, double *out,
                         size_t n_out) noexcept {
    const tf::Net *n = nullptr;
    const int32_t code = net_of(brain, net, n);
    if (code != TF_OK) return code;
    if (in == nullptr || out == nullptr) return TF_E_ARG;
    if (n_in != n->n_in || n_out != n->n_out || overlaps(in, n_in, out, n_out)) return TF_E_ARG;
    try {
        tf::forward(*n, in, out);   // allocates nothing and throws nothing; the wall is for safety
        return TF_OK;
    } catch (...) {
        return TF_E_INTERNAL;
    }
}

void tf_brain_free(tf_brain *brain) noexcept { delete brain; }

}  // extern "C"

// The brain: sim/brain.py's Brain, its JSON form, and its forward pass.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "json.hpp"
#include "tf_core.h"

namespace tf {

// One net: inputs -> hidden (tanh) -> outputs, or inputs -> outputs when
// n_hidden is 0. Row-major, as in Python: w1[j * n_in + k], w2[i * width() + j].
struct Net {
    std::size_t n_in = 0;
    std::size_t n_hidden = 0;
    std::size_t n_out = 0;
    std::vector<double> w1, b1, w2, b2;

    std::size_t width() const { return n_hidden > 0 ? n_hidden : n_in; }   // Brain.w2_width
};

// The most values the brain loader's parse may hold: three nets at the weight
// limit, plus one array per row (a row is at least one value).
constexpr std::size_t kMaxBrainNodes = 3 * (TF_MAX_NET_WEIGHTS + 2 * TF_MAX_HIDDEN + 2 * TF_MAX_OUTPUTS) + 64;

// The three nets a brain may hold (TF_NET_* indexes them).
struct BrainNets {
    Net nets[3];
    bool present[3] = {false, false, false};
};

// Fill `out` from a parsed brain object. Returns TF_OK or a TF_E_* code with a
// fixed-text reason in `why`.
std::int32_t brain_from_value(const json::Value &v, BrainNets &out, const char *&why);

// The forward pass in fixed order (ascending k, bias added last), so a plain
// Python loop reproduces it bit for bit (core/README.md, "Parity").
// hidden_pre gets n_hidden values; nothing is allocated.
void hidden_preactivations(const Net &net, const double *in, double *hidden_pre);
// The output layer from the hidden values (or the inputs, for a linear net).
void output_layer(const Net &net, const double *hidden, double *out);
// Both, with tanh between; uses a stack array of TF_MAX_HIDDEN doubles.
void forward(const Net &net, const double *in, double *out);

}  // namespace tf

// The opaque handle of the C interface.
struct tf_brain {
    tf::BrainNets b;
};

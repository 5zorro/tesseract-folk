// The brain loader and forward pass (oracle: sim/brain.py, Brain.from_dict,
// Brain.check and Brain.forward). Where the loader is stricter than Python,
// core/README.md lists it under "Where the loader differs from Python".
#include "brain.hpp"

#include <cmath>

namespace tf {
namespace {

bool present(const json::Value *f) { return f != nullptr && f->kind != json::Kind::Null; }

// A size field (n_in, n_hidden, n_out): a whole number, range-checked as a
// double before the cast (an out-of-range float-to-integer cast is UB).
std::int32_t read_size(const json::Value &obj, const char *name, std::size_t lo, std::size_t hi,
                       std::size_t &out, const char *&why) {
    const json::Value *f = json::find(obj, name);
    if (f == nullptr || f->kind != json::Kind::Number) {
        why = "a size field (n_in, n_hidden or n_out) is missing or not a number";
        return TF_E_SHAPE;
    }
    const double x = f->num;
    if (!(x >= 0.0 && x <= 1.0e6) || x != std::floor(x)) {
        why = "a size field is not a whole number from 0 to 1,000,000";
        return TF_E_SHAPE;
    }
    out = static_cast<std::size_t>(x);
    if (out < lo || out > hi) {
        why = "a size field is past the core's limits (tf_core.h)";
        return TF_E_LIMIT;
    }
    return TF_OK;
}

// Append the n numbers of array f to dst.
std::int32_t read_vector(const json::Value *f, std::size_t n, std::vector<double> &dst, const char *&why) {
    if (f == nullptr || f->kind != json::Kind::Array) {
        why = "a weight array is missing or not an array";
        return TF_E_SHAPE;
    }
    if (f->items.size() != n) {
        why = "a weight array has the wrong length for the brain's sizes";
        return TF_E_SHAPE;
    }
    for (const json::Value &x : f->items) {
        if (x.kind == json::Kind::NonFinite) {
            why = "a weight is NaN or infinite";
            return TF_E_NONFINITE;
        }
        if (x.kind != json::Kind::Number) {
            why = "a weight is not a number";
            return TF_E_SHAPE;
        }
        dst.push_back(x.num);
    }
    return TF_OK;
}

// A rows x cols matrix given as a list of rows (rows may be 0: JSON's []).
std::int32_t read_matrix(const json::Value *f, std::size_t rows, std::size_t cols, std::vector<double> &dst,
                         const char *&why) {
    if (f == nullptr || f->kind != json::Kind::Array) {
        why = "a weight matrix is missing or not an array";
        return TF_E_SHAPE;
    }
    if (f->items.size() != rows) {
        why = "a weight matrix has the wrong number of rows for the brain's sizes";
        return TF_E_SHAPE;
    }
    // rows and cols are within the limits already checked, so this reserve is bounded.
    dst.reserve(rows * cols);
    for (const json::Value &row : f->items) {
        const std::int32_t code = read_vector(&row, cols, dst, why);
        if (code != TF_OK) return code;
    }
    return TF_OK;
}

std::int32_t net_from_value(const json::Value &v, Net &net, const char *&why) {
    if (v.kind != json::Kind::Object) {
        why = "a brain (or sub-net) is not a JSON object";
        return TF_E_SHAPE;
    }
    std::int32_t code = read_size(v, "n_in", 1, TF_MAX_INPUTS, net.n_in, why);
    if (code == TF_OK) code = read_size(v, "n_hidden", 0, TF_MAX_HIDDEN, net.n_hidden, why);
    if (code == TF_OK) code = read_size(v, "n_out", 1, TF_MAX_OUTPUTS, net.n_out, why);
    if (code != TF_OK) return code;

    // Weights in this net, biases included. Each size is within its limit, so
    // these cannot overflow a 64-bit size_t; the checked forms guard 32-bit builds too.
    // __builtin_*_overflow is GCC/Clang only: the MSVC build (later, for the 4D Miner
    // DLL) needs a portable checked multiply here (core/README.md, "Not yet").
    std::size_t a = 0, b = 0, total = 0;
    if (__builtin_mul_overflow(net.n_hidden, net.n_in, &a) ||
        __builtin_mul_overflow(net.n_out, net.width(), &b) ||
        __builtin_add_overflow(a, b, &total) ||
        __builtin_add_overflow(total, net.n_hidden + net.n_out, &total) ||
        total > TF_MAX_NET_WEIGHTS) {
        why = "a net has more weights than the core's limit (tf_core.h)";
        return TF_E_LIMIT;
    }
    code = read_matrix(json::find(v, "w1"), net.n_hidden, net.n_in, net.w1, why);
    if (code == TF_OK) code = read_vector(json::find(v, "b1"), net.n_hidden, net.b1, why);
    if (code == TF_OK) code = read_matrix(json::find(v, "w2"), net.n_out, net.width(), net.w2, why);
    if (code == TF_OK) code = read_vector(json::find(v, "b2"), net.n_out, net.b2, why);
    return code;
}

std::int32_t sub_net(const json::Value &v, Net &net, const char *&why) {
    if (v.kind == json::Kind::Object && (present(json::find(v, "memory")) || present(json::find(v, "worker")))) {
        why = "a memory or worker net can't have nets of its own";
        return TF_E_SHAPE;
    }
    return net_from_value(v, net, why);
}

}  // namespace

std::int32_t brain_from_value(const json::Value &v, BrainNets &out, const char *&why) {
    out = BrainNets{};
    std::int32_t code = net_from_value(v, out.nets[TF_NET_FORAGER], why);
    if (code != TF_OK) return code;
    out.present[TF_NET_FORAGER] = true;
    const Net &forager = out.nets[TF_NET_FORAGER];

    const json::Value *memory = json::find(v, "memory");
    if (present(memory)) {
        code = sub_net(*memory, out.nets[TF_NET_MEMORY], why);
        if (code != TF_OK) return code;
        if (out.nets[TF_NET_MEMORY].n_in != forager.n_in) {
            why = "the memory net doesn't read the forager's inputs";
            return TF_E_SHAPE;
        }
        out.present[TF_NET_MEMORY] = true;
    }
    const json::Value *worker = json::find(v, "worker");
    if (present(worker)) {
        code = sub_net(*worker, out.nets[TF_NET_WORKER], why);
        if (code != TF_OK) return code;
        const Net &w = out.nets[TF_NET_WORKER];
        if (w.n_in != forager.n_in || w.n_hidden != forager.n_hidden || w.n_out != forager.n_out) {
            why = "the worker net doesn't have the forager's shape";
            return TF_E_SHAPE;
        }
        out.present[TF_NET_WORKER] = true;
    }
    return TF_OK;
}

void hidden_preactivations(const Net &net, const double *in, double *hidden_pre) {
    for (std::size_t j = 0; j < net.n_hidden; ++j) {
        const double *row = net.w1.data() + j * net.n_in;
        double acc = 0.0;
        for (std::size_t k = 0; k < net.n_in; ++k) acc += row[k] * in[k];
        hidden_pre[j] = acc + net.b1[j];
    }
}

void output_layer(const Net &net, const double *hidden, double *out) {
    const std::size_t width = net.width();
    for (std::size_t i = 0; i < net.n_out; ++i) {
        const double *row = net.w2.data() + i * width;
        double acc = 0.0;
        for (std::size_t j = 0; j < width; ++j) acc += row[j] * hidden[j];
        out[i] = acc + net.b2[i];
    }
}

void forward(const Net &net, const double *in, double *out) {
    if (net.n_hidden == 0) {
        output_layer(net, in, out);
        return;
    }
    double hidden[TF_MAX_HIDDEN];   // the loader keeps n_hidden <= TF_MAX_HIDDEN
    hidden_preactivations(net, in, hidden);
    for (std::size_t j = 0; j < net.n_hidden; ++j) hidden[j] = std::tanh(hidden[j]);
    output_layer(net, hidden, out);
}

}  // namespace tf

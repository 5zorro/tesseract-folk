// Checks the native core against the Python oracle's vectors
// (core/tools/make_vectors.py) and checks the C interface's contract.
//
//     tf_test <vectors dir>
//
// Parity tiers (C memory-safety expert; core/README.md, "Parity"):
//   a  every parsed weight bit-identical to Python's float;
//   b  hidden pre-activations, and the output layer fed Python's own tanh
//      values, bit-identical to a plain Python loop in the core's order;
//   c  the full forward pass within a rounding-error bound of NumPy's
//      Brain.forward (the largest error and error/bound ratio are printed).
// Expected values are read from cases.txt as bit patterns, never through the
// JSON parser under test.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "brain.hpp"
#include "json.hpp"
#include "tf_core.h"

extern "C" int tf_header_check_c(void);   // tests/header_check.c, compiled as C99

namespace {

int g_failures = 0;
int g_checks = 0;

void check(bool ok, const std::string &what) {
    ++g_checks;
    if (!ok) {
        ++g_failures;
        if (g_failures <= 30) std::printf("FAIL: %s\n", what.c_str());
    }
}

std::uint64_t bits_of(double x) {
    std::uint64_t b = 0;
    std::memcpy(&b, &x, sizeof b);
    return b;
}

double from_bits(const std::string &hex) {
    const std::uint64_t b = std::stoull(hex, nullptr, 16);
    double x = 0.0;
    std::memcpy(&x, &b, sizeof x);
    return x;
}

std::vector<double> read_doubles(std::istringstream &in) {
    std::vector<double> v;
    std::string tok;
    while (in >> tok) v.push_back(from_bits(tok));
    return v;
}

bool read_file(const std::string &path, std::string &out) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return false;
    std::ostringstream ss;
    ss << f.rdbuf();
    out = ss.str();
    return true;
}

struct Vec {
    std::vector<double> in, pre, hidden, plain, numpy;
};
struct NetCase {
    int idx = 0;
    std::size_t n_in = 0, n_hidden = 0, n_out = 0;
    std::vector<double> weights;
    std::vector<Vec> vecs;
};
struct Case {
    std::string name, file;
    std::vector<NetCase> nets;
};
struct Pool {
    std::string file, prefix;
    std::size_t count = 0;
};
struct LoaderCase {
    std::string file, why;
    bool python = false, core = false;
};
struct Edge {
    std::string token, expected;
};

struct Vectors {
    std::vector<Edge> edges;
    std::vector<Case> cases;
    std::vector<Pool> pools;
    std::vector<LoaderCase> loader;
};

// Reads cases.txt; false (with the line number) on a file this reader doesn't
// understand, rather than indexing into nothing.
bool load_vectors(const std::string &path, Vectors &v) {
    std::ifstream f(path);
    if (!f) return false;
    std::string line;
    std::size_t line_no = 0;
    auto bad = [&line_no](const char *why) {
        std::fprintf(stderr, "cases.txt line %zu: %s\n", line_no, why);
        return false;
    };
    while (std::getline(f, line)) {
        ++line_no;
        std::istringstream in(line);
        std::string kind;
        in >> kind;
        if (kind.empty() || kind[0] == '#') continue;
        if (kind == "edge") {
            Edge e;
            in >> e.token >> e.expected;
            v.edges.push_back(e);
        } else if (kind == "case") {
            Case c;
            in >> c.name >> c.file;
            v.cases.push_back(c);
        } else if (kind == "net") {
            NetCase n;
            in >> n.idx >> n.n_in >> n.n_hidden >> n.n_out;
            if (v.cases.empty()) return bad("a net before any case");
            if (n.idx < TF_NET_FORAGER || n.idx > TF_NET_WORKER) return bad("a net number that names no net");
            v.cases.back().nets.push_back(n);
        } else if (kind == "weights" || kind == "input" || kind == "pre" || kind == "hidden" || kind == "plain" ||
                   kind == "numpy") {
            if (v.cases.empty() || v.cases.back().nets.empty()) return bad("a value line before any net");
            if (kind != "weights" && kind != "input" && v.cases.back().nets.back().vecs.empty())
                return bad("an output line before any input");
        }
        if (kind == "weights") {
            std::size_t count = 0;
            in >> count;
            v.cases.back().nets.back().weights = read_doubles(in);
            if (v.cases.back().nets.back().weights.size() != count) return bad("weights count disagrees");
        } else if (kind == "input") {
            v.cases.back().nets.back().vecs.emplace_back();
            v.cases.back().nets.back().vecs.back().in = read_doubles(in);
        } else if (kind == "pre") {
            v.cases.back().nets.back().vecs.back().pre = read_doubles(in);
        } else if (kind == "hidden") {
            v.cases.back().nets.back().vecs.back().hidden = read_doubles(in);
        } else if (kind == "plain") {
            v.cases.back().nets.back().vecs.back().plain = read_doubles(in);
        } else if (kind == "numpy") {
            v.cases.back().nets.back().vecs.back().numpy = read_doubles(in);
        } else if (kind == "pool") {
            Pool p;
            in >> p.file >> p.count >> p.prefix;
            v.pools.push_back(p);
        } else if (kind == "loader") {
            LoaderCase l;
            int py = 0, core = 0;
            in >> l.file >> py >> core >> l.why;
            l.python = py != 0;
            l.core = core != 0;
            v.loader.push_back(l);
        }
    }
    return true;
}

std::vector<double> flat_weights(const tf::Net &n) {
    std::vector<double> w;
    for (const std::vector<double> *a : {&n.w1, &n.b1, &n.w2, &n.b2}) w.insert(w.end(), a->begin(), a->end());
    return w;
}

bool same_bits(const std::vector<double> &a, const std::vector<double> &b) {
    if (a.size() != b.size()) return false;
    for (std::size_t k = 0; k < a.size(); ++k)
        if (bits_of(a[k]) != bits_of(b[k])) return false;
    return true;
}

// Tier c's bound for output i (the expert's forward-error bound, u = 2^-53):
// 2u [(H+2) S2_i + sum_j |w2_ij| ((n_in+2) S1_j + 8)], S1_j = |b1_j| + sum_k |w1_jk x_k|,
// S2_i = |b2_i| + sum_j |w2_ij h_j|. With no hidden layer: 2u (n_in+2) S2_i.
std::vector<double> error_bounds(const tf::Net &n, const std::vector<double> &x) {
    const double u = std::ldexp(1.0, -53);
    const std::size_t width = n.width();
    std::vector<double> s1(n.n_hidden, 0.0), h(width, 0.0);
    if (n.n_hidden > 0) {
        for (std::size_t j = 0; j < n.n_hidden; ++j) {
            double s = std::fabs(n.b1[j]), pre = n.b1[j];
            for (std::size_t k = 0; k < n.n_in; ++k) {
                s += std::fabs(n.w1[j * n.n_in + k] * x[k]);
                pre += n.w1[j * n.n_in + k] * x[k];
            }
            s1[j] = s;
            h[j] = std::tanh(pre);
        }
    } else {
        h = x;
    }
    std::vector<double> bound(n.n_out, 0.0);
    for (std::size_t i = 0; i < n.n_out; ++i) {
        double s2 = std::fabs(n.b2[i]), inner = 0.0;
        for (std::size_t j = 0; j < width; ++j) {
            const double w = std::fabs(n.w2[i * width + j]);
            s2 += w * std::fabs(h[j]);
            if (n.n_hidden > 0) inner += w * (static_cast<double>(n.n_in + 2) * s1[j] + 8.0);
        }
        const double steps = static_cast<double>((n.n_hidden > 0 ? n.n_hidden : n.n_in) + 2);
        bound[i] = 2.0 * u * (steps * s2 + inner);
    }
    return bound;
}

std::size_t ulp_distance(double a, double b) {
    const std::uint64_t x = bits_of(a), y = bits_of(b);
    if ((x >> 63) != (y >> 63)) return (a == b) ? 0 : SIZE_MAX;
    return static_cast<std::size_t>(x > y ? x - y : y - x);
}

// ---- the C interface's contract ------------------------------------------

void test_interface(const std::string &dir) {
    check(tf_core_abi_version() == TF_CORE_ABI_VERSION, "ABI version");
    tf_brain *b = reinterpret_cast<tf_brain *>(&g_checks);   // a non-null junk value: must be overwritten
    char err[64];
    check(tf_brain_load_json(nullptr, 5, &b, err, sizeof err) == TF_E_ARG && b == nullptr, "null buffer");
    check(tf_brain_load_json("{}", 2, nullptr, err, sizeof err) == TF_E_ARG, "null out");
    check(tf_brain_load_json(nullptr, 0, &b, nullptr, 0) == TF_E_PARSE && b == nullptr, "empty input, no error buffer");
    char one[1] = {'x'};
    check(tf_brain_load_json("[", 1, &b, one, sizeof one) == TF_E_PARSE && one[0] == '\0', "1-byte error buffer");
    check(tf_brain_load_json("{\"a\":1}\0", 8, &b, err, sizeof err) == TF_E_PARSE, "a zero byte is an error");

    std::string deep(100000, '[');
    check(tf_brain_load_json(deep.data(), deep.size(), &b, err, sizeof err) == TF_E_LIMIT && b == nullptr,
          "100,000 '[' is a limit error, not a stack overflow");
    std::string big(static_cast<std::size_t>(TF_MAX_JSON_BYTES) + 1, ' ');
    check(tf_brain_load_json(big.data(), big.size(), &b, err, sizeof err) == TF_E_LIMIT, "input past 16 MiB");
    std::string many = "[";
    for (std::size_t k = 0; k < tf::kMaxBrainNodes + 10; ++k) many += "0,";
    many += "0]";
    if (many.size() <= TF_MAX_JSON_BYTES)
        check(tf_brain_load_json(many.data(), many.size(), &b, err, sizeof err) == TF_E_LIMIT, "too many values");
    std::string longnum = "[1." + std::string(70, '1') + "]";
    check(tf_brain_load_json(longnum.data(), longnum.size(), &b, err, sizeof err) == TF_E_LIMIT, "number over 64 chars");

    std::string text;
    check(read_file(dir + "/loader/valid.json", text), "read loader/valid.json");
    check(tf_brain_load_json(text.data(), text.size(), &b, err, sizeof err) == TF_OK && b != nullptr, "valid brain loads");
    if (b == nullptr) return;
    std::size_t ni = 0, nh = 0, no = 0;
    check(tf_brain_shape(b, TF_NET_FORAGER, &ni, &nh, &no) == TF_OK && ni == 3 && nh == 2 && no == 2, "shape");
    check(tf_brain_shape(b, TF_NET_MEMORY, nullptr, nullptr, nullptr) == TF_OK, "shape with null outs");
    check(tf_brain_shape(b, 3, &ni, &nh, &no) == TF_E_ARG, "net 3 is not a net");
    check(tf_brain_shape(b, -1, &ni, &nh, &no) == TF_E_ARG, "net -1 is not a net");
    double buf[8] = {0.1, 0.2, 0.3, 0, 0, 0, 0, 0};
    check(tf_brain_forward(b, TF_NET_FORAGER, buf, 3, buf + 3, 2) == TF_OK, "forward");
    check(tf_brain_forward(b, TF_NET_FORAGER, buf, 3, buf + 2, 2) == TF_E_ARG, "overlapping buffers");
    check(tf_brain_forward(b, TF_NET_FORAGER, buf, 4, buf + 4, 2) == TF_E_ARG, "wrong n_in");
    check(tf_brain_forward(b, TF_NET_FORAGER, buf, 3, buf + 3, 1) == TF_E_ARG, "wrong n_out");
    check(tf_brain_forward(b, TF_NET_FORAGER, nullptr, 3, buf + 3, 2) == TF_E_ARG, "null input");
    check(tf_brain_forward(nullptr, TF_NET_FORAGER, buf, 3, buf + 3, 2) == TF_E_ARG, "null brain");
    tf_brain_free(b);
    tf_brain_free(nullptr);

    check(read_file(dir + "/loader/valid-no-subnets.json", text), "read loader/valid-no-subnets.json");
    check(tf_brain_load_json(text.data(), text.size(), &b, err, sizeof err) == TF_OK, "brain without sub-nets loads");
    check(tf_brain_shape(b, TF_NET_MEMORY, &ni, &nh, &no) == TF_E_ABSENT, "absent memory net");
    check(tf_brain_forward(b, TF_NET_WORKER, buf, 3, buf + 3, 2) == TF_E_ABSENT, "absent worker net");
    tf_brain_free(b);
}

// ---- tier a: number tokens -------------------------------------------------

void test_edges(const Vectors &v) {
    const tf::json::Limits lim{1024, 4, 16};
    for (const Edge &e : v.edges) {
        const std::string text = "[" + e.token + "]";
        tf::json::Value doc;
        const tf::json::Result r = tf::json::parse(text.data(), text.size(), lim, doc);
        if (r.error != tf::json::Error::None || doc.items.size() != 1) {
            check(false, "edge token " + e.token + " parses");
            continue;
        }
        const tf::json::Value &x = doc.items[0];
        if (e.expected == "nonfinite")
            check(x.kind == tf::json::Kind::NonFinite, "edge token " + e.token + " is non-finite");
        else
            check(x.kind == tf::json::Kind::Number && bits_of(x.num) == bits_of(from_bits(e.expected)),
                  "edge token " + e.token + " has Python's bits");
    }
    std::printf("number tokens: %zu checked against Python's json\n", v.edges.size());
}

// ---- tiers a, b, c on every brain ------------------------------------------

struct Stats {
    double max_abs = 0.0, max_ratio = 0.0, max_abs_pool = 0.0;
    std::size_t outputs = 0, tanh_differs = 0, tanh_values = 0, max_tanh_ulps = 0;
};

void test_case(const std::string &dir, const Case &c, Stats &st, std::map<std::string, std::vector<std::vector<double>>> &weights_by_case) {
    std::string text;
    if (!read_file(dir + "/" + c.file, text)) {
        check(false, "read " + c.file);
        return;
    }
    tf_brain *b = nullptr;
    char err[128];
    const std::int32_t code = tf_brain_load_json(text.data(), text.size(), &b, err, sizeof err);
    check(code == TF_OK, c.name + " loads (" + err + ")");
    if (code != TF_OK) return;
    const bool from_pool = c.name.rfind("pool-", 0) == 0;
    for (const NetCase &nc : c.nets) {
        const tf::Net &net = b->b.nets[nc.idx];
        const std::string where = c.name + " net " + std::to_string(nc.idx);
        std::size_t ni = 0, nh = 0, no = 0;
        check(tf_brain_shape(b, nc.idx, &ni, &nh, &no) == TF_OK && ni == nc.n_in && nh == nc.n_hidden && no == nc.n_out,
              where + " shape");
        const std::vector<double> w = flat_weights(net);
        check(same_bits(w, nc.weights), where + " weights bit-identical (tier a)");
        weights_by_case[c.name].push_back(w);
        std::vector<double> pre(net.n_hidden), out(net.n_out), plain(net.n_out);
        for (const Vec &x : nc.vecs) {
            if (net.n_hidden > 0) {
                tf::hidden_preactivations(net, x.in.data(), pre.data());
                check(same_bits(pre, x.pre), where + " pre-activations bit-identical (tier b)");
                tf::output_layer(net, x.hidden.data(), plain.data());
                for (std::size_t j = 0; j < net.n_hidden; ++j) {
                    const std::size_t ulps = ulp_distance(std::tanh(pre[j]), x.hidden[j]);
                    ++st.tanh_values;
                    if (ulps != 0) ++st.tanh_differs;
                    st.max_tanh_ulps = std::max(st.max_tanh_ulps, ulps);
                }
            } else {
                tf::output_layer(net, x.in.data(), plain.data());
            }
            check(same_bits(plain, x.plain), where + " output layer bit-identical (tier b)");
            check(tf_brain_forward(b, nc.idx, x.in.data(), x.in.size(), out.data(), out.size()) == TF_OK, where + " forward");
            const std::vector<double> bound = error_bounds(net, x.in);
            for (std::size_t i = 0; i < net.n_out; ++i) {
                const double diff = std::fabs(out[i] - x.numpy[i]);
                st.max_abs = std::max(st.max_abs, diff);
                if (from_pool) st.max_abs_pool = std::max(st.max_abs_pool, diff);
                if (bound[i] > 0.0) st.max_ratio = std::max(st.max_ratio, diff / bound[i]);
                check(diff <= bound[i], where + " output within the error bound of NumPy (tier c)");
                ++st.outputs;
            }
        }
    }
    tf_brain_free(b);
}

// ---- the pool file walked whole --------------------------------------------

void test_pool(const std::string &dir, const Pool &p, const std::map<std::string, std::vector<std::vector<double>>> &weights_by_case) {
    std::string text;
    if (!read_file(dir + "/" + p.file, text)) {
        check(false, "read " + p.file);
        return;
    }
    const tf::json::Limits lim{64u * 1024u * 1024u, TF_MAX_DEPTH, 8u * 1024u * 1024u};
    tf::json::Value doc;
    const tf::json::Result r = tf::json::parse(text.data(), text.size(), lim, doc);
    check(r.error == tf::json::Error::None, p.file + " parses whole");
    const tf::json::Value *hall = tf::json::find(doc, "hall_of_fame");
    check(hall != nullptr && hall->items.size() == p.count, p.file + " hall size");
    if (hall == nullptr) return;
    std::size_t matched = 0;
    for (std::size_t i = 0; i < hall->items.size(); ++i) {
        const tf::json::Value *brain = tf::json::find(hall->items[i], "brain");
        tf::BrainNets nets;
        const char *why = "";
        if (brain == nullptr || tf::brain_from_value(*brain, nets, why) != TF_OK) {
            check(false, p.file + " entry " + std::to_string(i) + " loads from the pool");
            continue;
        }
        const auto it = weights_by_case.find(p.prefix + "-" + std::to_string(i));
        const bool same = it != weights_by_case.end() && !it->second.empty() && same_bits(flat_weights(nets.nets[0]), it->second[0]);
        check(same, p.file + " entry " + std::to_string(i) + " equals its brain file");
        if (same) ++matched;
    }
    std::printf("pool %s: %zu of %zu hall brains loaded from the whole file and equal to their own files\n",
                p.file.c_str(), matched, p.count);
}

// ---- loader verdicts against Python's --------------------------------------

void test_loader(const std::string &dir, const Vectors &v) {
    std::size_t stricter = 0;
    for (const LoaderCase &l : v.loader) {
        std::string text;
        if (!read_file(dir + "/" + l.file, text)) {
            check(false, "read " + l.file);
            continue;
        }
        tf_brain *b = nullptr;
        char err[128];
        const bool accepted = tf_brain_load_json(text.data(), text.size(), &b, err, sizeof err) == TF_OK;
        check(accepted == l.core, l.file + (l.core ? " accepted" : " rejected") + " as expected (" + err + ")");
        check(accepted == (b != nullptr), l.file + ": *out set only on success");
        check(std::memchr(err, '\0', sizeof err) != nullptr, l.file + ": error text terminated");
        tf_brain_free(b);
        if (l.python != l.core) {
            ++stricter;
            std::printf("  stricter than Python: %s: %s\n", l.file.c_str(), l.why.c_str());
        }
    }
    std::printf("loader cases: %zu, verdicts as expected unless FAIL above; %zu where the core is stricter\n",
                v.loader.size(), stricter);
}

// What one forward pass costs (the biggest brain in the vectors, 200,000 passes),
// and loading its file; printed, not checked (DESIGN 13: brains were 22% of a tick).
void time_forward(const std::string &dir, const Vectors &v) {
    const Case *big = nullptr;
    std::size_t big_weights = 0;
    for (const Case &c : v.cases)
        if (!c.nets.empty() && c.nets[0].weights.size() > big_weights) {
            big = &c;
            big_weights = c.nets[0].weights.size();
        }
    std::string text;
    if (big == nullptr || !read_file(dir + "/" + big->file, text)) return;
    tf_brain *b = nullptr;
    const auto t0 = std::chrono::steady_clock::now();
    const int loads = 200;
    for (int k = 0; k < loads; ++k) {
        tf_brain_free(b);
        b = nullptr;
        if (tf_brain_load_json(text.data(), text.size(), &b, nullptr, 0) != TF_OK) return;
    }
    const auto t1 = std::chrono::steady_clock::now();
    const NetCase &nc = big->nets[0];
    std::vector<double> in = nc.vecs.empty() ? std::vector<double>(nc.n_in, 0.5) : nc.vecs[1 % nc.vecs.size()].in;
    std::vector<double> out(nc.n_out);
    double sink = 0.0;
    const int passes = 200000;
    for (int k = 0; k < passes; ++k) {
        in[0] = static_cast<double>(k & 7);   // so the loop can't be folded away
        tf_brain_forward(b, TF_NET_FORAGER, in.data(), in.size(), out.data(), out.size());
        sink += out[0];
    }
    const auto t2 = std::chrono::steady_clock::now();
    tf_brain_free(b);
    const double load_us = std::chrono::duration<double, std::micro>(t1 - t0).count() / loads;
    const double pass_ns = std::chrono::duration<double, std::nano>(t2 - t1).count() / passes;
    std::printf("timing (%s, %zux%zux%zu, %zu bytes): load %.0f us, forward %.0f ns (checksum %.3g)\n",
                big->name.c_str(), nc.n_in, nc.n_hidden, nc.n_out, text.size(), load_us, pass_ns, sink);
}

}  // namespace

int main(int argc, char **argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: %s <vectors dir>\n", argv[0]);
        return 2;
    }
    const std::string dir = argv[1];
    Vectors v;
    if (!load_vectors(dir + "/cases.txt", v)) {
        std::fprintf(stderr, "can't read %s/cases.txt (run core/tools/make_vectors.py first)\n", dir.c_str());
        return 2;
    }
    check(tf_header_check_c() == 1, "the header works from C");
    test_interface(dir);
    test_edges(v);
    Stats st;
    std::map<std::string, std::vector<std::vector<double>>> weights_by_case;
    for (const Case &c : v.cases) test_case(dir, c, st, weights_by_case);
    std::printf("brains: %zu (%zu outputs); tier c: max |core - NumPy| %.3g (saved pools %.3g), "
                "max error/bound %.3g\n", v.cases.size(), st.outputs, st.max_abs, st.max_abs_pool, st.max_ratio);
    std::printf("tanh: %zu of %zu values differ from Python's math.tanh (max %zu ulp)\n", st.tanh_differs,
                st.tanh_values, st.max_tanh_ulps);
    for (const Pool &p : v.pools) test_pool(dir, p, weights_by_case);
    time_forward(dir, v);
    test_loader(dir, v);
    std::printf("%d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}

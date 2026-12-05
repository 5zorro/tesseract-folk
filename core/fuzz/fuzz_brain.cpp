// Fuzz target for the brain loader, in libFuzzer's shape, so a Clang build can
// run it under libFuzzer unchanged (clang++ -fsanitize=fuzzer,address,undefined).
// With g++ (no libFuzzer), driver.cpp feeds it a corpus and mutations.
// Besides "no crash, no sanitizer report", it checks the interface's promises:
// *out is NULL on every error, the error text is always terminated, and a
// loaded brain runs every net it reports.
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "tf_core.h"

// The check itself; returns the load code (the g++ driver counts them).
int tf_fuzz_one(const std::uint8_t *data, std::size_t size) {
    tf_brain *brain = nullptr;
    char err[96];
    std::memset(err, 'x', sizeof err);
    const std::int32_t code = tf_brain_load_json(reinterpret_cast<const char *>(data), size, &brain, err, sizeof err);
    if (std::memchr(err, '\0', sizeof err) == nullptr) std::abort();
    if (code != TF_OK) {
        if (brain != nullptr) std::abort();
        if (code < TF_E_ARG || code > TF_E_INTERNAL || code == TF_E_INTERNAL) std::abort();
        return code;
    }
    if (brain == nullptr) std::abort();
    for (std::int32_t net = TF_NET_FORAGER; net <= TF_NET_WORKER; ++net) {
        std::size_t n_in = 0, n_hidden = 0, n_out = 0;
        if (tf_brain_shape(brain, net, &n_in, &n_hidden, &n_out) != TF_OK) continue;
        std::vector<double> in(n_in, 0.5), out(n_out, 0.0);
        if (tf_brain_forward(brain, net, in.data(), in.size(), out.data(), out.size()) != TF_OK) std::abort();
    }
    tf_brain_free(brain);
    return TF_OK;
}

extern "C" int LLVMFuzzerTestOneInput(const std::uint8_t *data, std::size_t size) {
    tf_fuzz_one(data, size);
    return 0;   // libFuzzer's contract
}

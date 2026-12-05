// A standalone fuzz driver for g++ builds (no libFuzzer here): runs every
// corpus file once, then random mutations of them for a fixed time, through
// the fuzz target (fuzz_brain.cpp), under AddressSanitizer and UBSan. No coverage
// feedback, so besides byte mutations it makes JSON-aware ones (edge numbers,
// deleted elements, repeated keys, nesting bombs, truncation) that reach the
// shape checks blind byte flips rarely reach (C memory-safety expert).
//
//     tf_fuzz [--seconds N] [--seed S] <corpus files or dirs...>
//
// Deterministic for a given seed and corpus, apart from how many mutations fit
// in the time. A sanitizer report or an abort stops it with the input that did
// it saved to fuzz-crash.json in the current directory.
#include <fcntl.h>
#include <sanitizer/common_interface_defs.h>
#include <unistd.h>

#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iterator>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "tf_core.h"

int tf_fuzz_one(const std::uint8_t *data, std::size_t size);   // fuzz_brain.cpp: the check, returning the load code

namespace {

struct Rng {   // xorshift64*: small and the same everywhere
    std::uint64_t s;
    std::uint64_t next() {
        s ^= s >> 12;
        s ^= s << 25;
        s ^= s >> 27;
        return s * 0x2545F4914F6CDD1DULL;
    }
    std::size_t below(std::size_t n) { return n == 0 ? 0 : static_cast<std::size_t>(next() % n); }
};

const char *const kTokens[] = {
    "1e309", "-1e309", "NaN", "Infinity", "-Infinity", "-0", "5e-324", "1e-400", "0.0", "-1", "1025",
    "4097", "99999999", "1.5e3000", "null", "true", "\"1.5\"", "[]", "{}", "[0.5]", "0", "2",
    "1000000", "1e6", "0.5e1", "4096", "1024",
    "\"\\ud83d\\ude00\\u00e9\\/\\t \xc3\xa9\xe2\x82\xac\"",   // escapes, a surrogate pair, raw UTF-8
    "\"\\ud800\"", "\"\\u0000\""};

const char *const kKeys[] = {"n_in", "n_hidden", "n_out", "w1", "b1", "w2", "b2", "memory", "worker"};

std::string last_input;

void save_last_input() {   // async-signal-safe calls only: it runs from a signal handler too
    const int fd = open("fuzz-crash.json", O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd < 0) return;
    const ssize_t written = write(fd, last_input.data(), last_input.size());
    static_cast<void>(written);
    close(fd);
}

extern "C" void on_abort(int) {
    save_last_input();
    std::signal(SIGABRT, SIG_DFL);
    std::raise(SIGABRT);
}

int run(const std::string &s) {
    last_input = s;
    return tf_fuzz_one(reinterpret_cast<const std::uint8_t *>(s.data()), s.size());
}

std::size_t find_number(const std::string &s, std::size_t from) {
    for (std::size_t k = from; k < s.size(); ++k)
        if ((s[k] >= '0' && s[k] <= '9') || s[k] == '-') return k;
    return std::string::npos;
}

void mutate(std::string &s, Rng &rng, const std::vector<std::string> &corpus) {
    const std::size_t n = s.size();
    switch (rng.below(12)) {
    case 0:   // flip a bit
        if (n) s[rng.below(n)] = static_cast<char>(s[rng.below(n)] ^ static_cast<char>(1u << rng.below(8)));
        break;
    case 1:   // a random byte
        if (n) s[rng.below(n)] = static_cast<char>(rng.below(256));
        break;
    case 2:   // insert a random byte
        s.insert(rng.below(n + 1), 1, static_cast<char>(rng.below(256)));
        break;
    case 3: {   // delete a range
        if (!n) break;
        const std::size_t at = rng.below(n);
        s.erase(at, 1 + rng.below(std::min<std::size_t>(n - at, 64)));
        break;
    }
    case 4: {   // replace a number with an edge token
        const std::size_t at = find_number(s, rng.below(n + 1));
        if (at == std::string::npos) break;
        std::size_t end = at + 1;
        while (end < n && std::strchr("0123456789.eE+-", s[end]) != nullptr) ++end;
        s.replace(at, end - at, kTokens[rng.below(std::size(kTokens))]);
        break;
    }
    case 5: {   // delete one array element (from a comma to the next)
        const std::size_t at = s.find(',', rng.below(n + 1));
        if (at == std::string::npos) break;
        const std::size_t next = s.find_first_of(",]", at + 1);
        if (next != std::string::npos) s.erase(at, next - at);
        break;
    }
    case 6: {   // add a key, maybe one that is already there
        const std::size_t at = s.find('{', rng.below(n + 1));
        if (at == std::string::npos) break;
        s.insert(at + 1, std::string("\"") + kKeys[rng.below(std::size(kKeys))] + "\": " +
                             kTokens[rng.below(std::size(kTokens))] + ", ");
        break;
    }
    case 7: {   // a nesting bomb
        const std::size_t depth = rng.below(2) ? 31 + rng.below(4) : 1000 + rng.below(100000);
        s.insert(rng.below(n + 1), std::string(depth, '['));
        break;
    }
    case 8:   // truncate
        s.resize(rng.below(n + 1));
        break;
    case 9: {   // splice another corpus entry in
        const std::string &o = corpus[rng.below(corpus.size())];
        const std::size_t at = rng.below(n + 1);
        const std::size_t from = rng.below(o.size() + 1);
        s = s.substr(0, at) + o.substr(from);
        break;
    }
    case 10: {   // duplicate a range
        if (!n) break;
        const std::size_t at = rng.below(n);
        const std::string piece = s.substr(at, 1 + rng.below(std::min<std::size_t>(n - at, 256)));
        s.insert(rng.below(n + 1), piece);
        break;
    }
    default: {   // swap a key's name for another
        const std::size_t at = s.find('"', rng.below(n + 1));
        if (at == std::string::npos) break;
        const std::size_t end = s.find('"', at + 1);
        if (end != std::string::npos) s.replace(at + 1, end - at - 1, kKeys[rng.below(std::size(kKeys))]);
        break;
    }
    }
}

bool read_file(const std::filesystem::path &p, std::string &out) {
    std::ifstream f(p, std::ios::binary);
    if (!f) return false;
    std::ostringstream ss;
    ss << f.rdbuf();
    out = ss.str();
    return true;
}

}  // namespace

int main(int argc, char **argv) {
    double seconds = 60.0;
    std::uint64_t seed = 20261205;
    std::vector<std::string> corpus;
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        if (a == "--seconds" && i + 1 < argc) {
            seconds = std::atof(argv[++i]);
        } else if (a == "--seed" && i + 1 < argc) {
            seed = std::strtoull(argv[++i], nullptr, 10);
        } else if (std::filesystem::is_directory(a)) {
            for (const auto &e : std::filesystem::recursive_directory_iterator(a)) {
                std::string s;
                if (e.is_regular_file() && read_file(e.path(), s)) corpus.push_back(s);
            }
        } else {
            std::string s;
            if (read_file(a, s)) corpus.push_back(s);
        }
    }
    if (corpus.empty()) {
        std::fprintf(stderr, "usage: %s [--seconds N] [--seed S] <corpus files or dirs...>\n", argv[0]);
        return 2;
    }
    __sanitizer_set_death_callback(save_last_input);
    std::signal(SIGABRT, on_abort);
    for (const std::string &s : corpus) run(s);

    Rng rng{seed ? seed : 1};
    std::map<int, std::size_t> outcomes;
    std::size_t runs = 0;
    const auto start = std::chrono::steady_clock::now();
    for (;;) {
        if ((runs & 63u) == 0 &&
            std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count() >= seconds)
            break;
        std::string s = corpus[rng.below(corpus.size())];
        const std::size_t rounds = 1 + rng.below(4);
        for (std::size_t r = 0; r < rounds; ++r) mutate(s, rng, corpus);
        if (s.size() > TF_MAX_JSON_BYTES) s.resize(TF_MAX_JSON_BYTES);
        ++outcomes[run(s)];
        ++runs;
    }
    std::printf("fuzz: %zu corpus inputs, %zu mutated inputs in %.0f s (seed %llu); outcomes:", corpus.size(), runs,
                seconds, static_cast<unsigned long long>(seed));
    for (const auto &kv : outcomes) std::printf(" code %d: %zu", kv.first, kv.second);
    std::printf("\nno crash, no sanitizer report\n");
    return 0;
}

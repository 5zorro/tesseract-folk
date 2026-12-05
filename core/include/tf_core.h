/* Tesseract Folk native core: the plain C interface (ROADMAP M11 step 1).
 *
 * Step 1 holds only the brain: load one brain from the JSON that Python's
 * `Brain.to_dict` writes (sim/brain.py), and run its forward pass. The Python
 * sim is the oracle; core/README.md says how the two are checked against each
 * other and where the loader is deliberately stricter than Python.
 *
 * Rules of this interface (C memory-safety expert, experts/c-memory-safety/notes.md):
 * - Every function returns an int32_t code (TF_OK or a TF_E_* below) except
 *   tf_brain_free and tf_core_abi_version. No C++ exception ever leaves it.
 * - The caller owns every buffer it passes; the core never keeps a pointer to
 *   one after the call returns.
 * - A tf_brain is created only by tf_brain_load_json and destroyed only by
 *   tf_brain_free. Nothing hands out pointers into a brain, so there is
 *   nothing borrowed to outlive it: a sub-net is chosen by number (TF_NET_*).
 * - Threads: the core keeps no global state. One const brain may be used by
 *   many threads at once (tf_brain_forward only reads it); freeing it while
 *   another thread uses it is the caller's bug.
 * - Inputs are not checked for NaN or infinity: a NaN input gives NaN outputs.
 */
#ifndef TF_CORE_H
#define TF_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
#define TF_NOEXCEPT noexcept
extern "C" {
#else
#define TF_NOEXCEPT
#endif

/* Bumped when a signature or a code's meaning changes; a host checks it. */
#define TF_CORE_ABI_VERSION 1u

/* Return codes. */
#define TF_OK          0
#define TF_E_ARG       1  /* a null pointer, a wrong length, or overlapping buffers */
#define TF_E_PARSE     2  /* not valid JSON (byte offset in the error text) */
#define TF_E_LIMIT     3  /* valid JSON, but past a size limit below */
#define TF_E_SHAPE     4  /* a brain field is missing, mistyped, or the wrong shape */
#define TF_E_NONFINITE 5  /* a weight is NaN or infinite (or overflows a double) */
#define TF_E_ABSENT    6  /* the brain has no such sub-net */
#define TF_E_NOMEM     7  /* out of memory */
#define TF_E_INTERNAL  8  /* a bug in the core */

/* Which net of a brain (sim/brain.py: the forager, its memory net, its worker net). */
#define TF_NET_FORAGER 0
#define TF_NET_MEMORY  1
#define TF_NET_WORKER  2

/* Limits the loader enforces (the expert's figures: far above today's brains,
 * which are at most 131 inputs, 16 hidden, 21 outputs). */
#define TF_MAX_JSON_BYTES   (16u * 1024u * 1024u)
#define TF_MAX_DEPTH        32u
#define TF_MAX_INPUTS       4096u
#define TF_MAX_HIDDEN       1024u
#define TF_MAX_OUTPUTS      1024u
#define TF_MAX_NET_WEIGHTS  (1u << 18)  /* 262,144: ~100x the 4D forager (2,400) */

typedef struct tf_brain tf_brain;

uint32_t tf_core_abi_version(void) TF_NOEXCEPT;

/* Load one brain object from `len` bytes of JSON (no terminating zero needed;
 * a zero byte inside is an error). On success *out holds a new brain; on any
 * error *out is NULL and, if errlen > 0, err holds a short message (always
 * zero-terminated, never echoing the input's text). */
int32_t tf_brain_load_json(const char *buf, size_t len, tf_brain **out,
                           char *err, size_t errlen) TF_NOEXCEPT;

/* The shape of net `net`: inputs, hidden units (0 = a linear net), outputs.
 * Any of the three pointers may be NULL. TF_E_ABSENT if the brain lacks it. */
int32_t tf_brain_shape(const tf_brain *brain, int32_t net,
                       size_t *n_in, size_t *n_hidden, size_t *n_out) TF_NOEXCEPT;

/* outputs = w2 . tanh(w1 . inputs + b1) + b2 (or w2 . inputs + b2 with no
 * hidden layer). n_in and n_out must equal the net's shape; `in` and `out`
 * must not overlap. Allocates nothing. */
int32_t tf_brain_forward(const tf_brain *brain, int32_t net,
                         const double *in, size_t n_in,
                         double *out, size_t n_out) TF_NOEXCEPT;

/* Free a brain. NULL is allowed and does nothing. */
void tf_brain_free(tf_brain *brain) TF_NOEXCEPT;

#ifdef __cplusplus
}
#endif

#endif /* TF_CORE_H */

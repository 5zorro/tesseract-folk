/* Compiles tf_core.h as C99 with warnings as errors: the interface a game
 * adapter sees must be plain C. Linked into tf_test, which calls it once. */
#include "tf_core.h"

int tf_header_check_c(void);

int tf_header_check_c(void) {
    tf_brain *brain = NULL;
    char err[32];
    int32_t code = tf_brain_load_json("{", 1, &brain, err, sizeof err);
    tf_brain_free(brain);
    return code == TF_E_PARSE && brain == NULL && tf_core_abi_version() == TF_CORE_ABI_VERSION;
}

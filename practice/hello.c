/*
 * A deliberately small target for practising static analysis.
 *
 * Build it at two optimisation levels and diff the disassembly:
 *
 *     make -C practice            # -O0 build -> build/hello-O0
 *     make -C practice opt        # -O2 build -> build/hello-O2
 *     objdump -d -M intel build/hello-O0 | less
 *
 * Questions to answer without running it:
 *   1. Where does check() get inlined at -O2?
 *   2. Which constant survives optimisation, and where does it live?
 *   3. What is the exit code when the wrong argument is supplied?
 *
 * The accepted key is the 8 characters that satisfy check(); recovering it is
 * the exercise, not reading this file.
 */

#include <stdio.h>
#include <string.h>

#define KEY_LEN 8
#define KEY_XOR 0x2a

/* Stored obfuscated so the key is not a plain string literal in .rodata. */
static const unsigned char KEY[KEY_LEN] = {
    'r' ^ KEY_XOR, '3' ^ KEY_XOR, 'v' ^ KEY_XOR, '3' ^ KEY_XOR,
    'r' ^ KEY_XOR, 's' ^ KEY_XOR, '3' ^ KEY_XOR, '!' ^ KEY_XOR,
};

static int check(const char *candidate) {
    size_t i;
    for (i = 0; i < KEY_LEN; i++) {
        if ((((unsigned char)candidate[i]) ^ KEY_XOR) != KEY[i]) {
            return 0;
        }
    }
    return candidate[KEY_LEN] == '\0';
}

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s <key>\n", argv[0]);
        return 2;
    }

    if (!check(argv[1])) {
        puts("nope");
        return 1;
    }

    puts("accepted");
    return 0;
}

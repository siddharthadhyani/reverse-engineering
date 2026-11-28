/*
 * A second practice target, for the patterns in docs/disassembly-idioms.md.
 *
 * hello.c is about constants and inlining. This one is about shapes: a switch
 * that becomes a jump table, a byte loop that becomes a pointer walk, and a
 * character-copy loop that becomes a call to memcpy or a vectorised block.
 *
 *     make -C practice idioms       # -O0 build -> build/idioms
 *     make -C practice idioms-opt   # -O2 build -> build/idioms-O2
 *
 * Questions to answer from the disassembly:
 *   1. At -O2, is `classify` a jump table or a chain of compares? Why?
 *   2. What does `count_char` look like once the loop is vectorised, and where
 *      does the scalar remainder loop come from?
 *   3. Does `copy_upper` survive as a loop at all, or is it a library call?
 */

#include <stddef.h>
#include <stdio.h>

/* Dense cases, all returning distinct values: the shape a jump table wants. */
int classify(int op) {
    switch (op) {
    case 0: return 11;
    case 1: return 23;
    case 2: return 37;
    case 3: return 41;
    case 4: return 59;
    case 5: return 67;
    case 6: return 79;
    case 7: return 88;
    default: return -1;
    }
}

/* Classic byte loop: compares against zero, increments a pointer. */
size_t count_char(const char *s, char needle) {
    size_t count = 0;
    while (*s) {
        if (*s == needle) {
            count++;
        }
        s++;
    }
    return count;
}

/* Branch-free byte transform: the compiler is free to vectorise this. */
void copy_upper(char *dst, const char *src) {
    while (*src) {
        char c = *src++;
        *dst++ = (c >= 'a' && c <= 'z') ? (char)(c - 32) : c;
    }
    *dst = '\0';
}

int main(void) {
    char upper[64];
    copy_upper(upper, "mississippi");
    printf("%d %zu %s\n", classify(3), count_char(upper, 'S'), upper);
    return 0;
}

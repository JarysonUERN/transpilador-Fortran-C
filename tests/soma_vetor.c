#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>

static long fc_idx(long i, long lo, long hi, const char *name) {
    if (i < lo || i > hi) {
        fprintf(stderr, "indice fora do intervalo em '%s': %ld (de %ld a %ld)\n", name, i, lo, hi);
        exit(1);
    }
    return i;
}

static int fc_imin(int a, int b) { return a < b ? a : b; }
static int fc_imax(int a, int b) { return a > b ? a : b; }
static long fc_ipow(long a, long b) { long r = 1; while (b > 0) { if (b & 1) r *= a; a *= a; b >>= 1; } return r; }

void soma_array(int *a, int *n, int *s);

int main(void) {
    int i;
    int total;
    int v[4];

    v[fc_idx(1, 1, 4, "v") - 1] = 1;
    v[fc_idx(2, 1, 4, "v") - 1] = 2;
    v[fc_idx(3, 1, 4, "v") - 1] = 3;
    v[fc_idx(4, 1, 4, "v") - 1] = 4;
    soma_array(v, &(int){4}, &total);
    printf("%s%6d\n", "total = ", total);
    return 0;
}

void soma_array(int *a, int *n, int *s) {
    int i;

    (*s) = 0;
    for (i = 1; i <= (*n); i += 1) {
        (*s) = ((*s) + a[fc_idx(i, 1, (*n), "a") - 1]);
    }
}


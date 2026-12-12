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


int main(void) {
    int i;
    int soma;
    const int n = 5;
    int v[n];

    for (i = 1; i <= n; i += 1) {
        v[fc_idx(i, 1, n, "v") - 1] = (i * i);
    }
    soma = 0;
    for (i = 1; i <= n; i += 1) {
        soma = (soma + v[fc_idx(i, 1, n, "v") - 1]);
    }
    printf("%s%6d\n", "soma = ", soma);
    printf("%s%6d\n", "v(3) = ", v[fc_idx(3, 1, n, "v") - 1]);
    return 0;
}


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

int soma(int *x, int *y);

int main(void) {
    int a;
    int b;

    a = 5;
    b = 7;
    printf("%s%6d\n", "soma = ", soma(&a, &b));
    printf("%s%6d\n", "soma nomeada = ", soma(&a, &b));
    return 0;
}

int soma(int *x, int *y) {
    int soma_ret;

    soma_ret = ((*x) + (*y));
    return soma_ret;
}


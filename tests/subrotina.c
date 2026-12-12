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

void media(double *x, double *y, double *r);

int main(void) {
    double a;
    double b;
    double m;

    a = 3.0;
    b = 4.0;
    media(&a, &b, &m);
    printf("%s%10.4f\n", "media = ", m);
    return 0;
}

void media(double *x, double *y, double *r) {

    (*r) = (((*x) + (*y)) / 2.0);
}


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
    const double pi = 3.14159265;
    double x;
    double y;
    double r;

    printf("Digite x e y:\n");
    scanf("%lf %lf", &x, &y);
    r = (((sqrt(x) + fabs(y)) + sin(pi)) + cos(0.0));
    printf("%s%12.6f\n", "soma = ", r);
    printf("%s%12.6f\n", "mod  = ", fmod(x, y));
    printf("%s%12.6f\n", "max  = ", fmax(x, y));
    printf("%s%6d\n", "int  = ", (int)(x));
    return 0;
}


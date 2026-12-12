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
    int op;
    int i;
    int n;
    int total;

    printf("Digite n:\n");
    scanf("%d", &n);
    total = 0;
    for (i = 1; i <= n; i += 1) {
        total = (total + i);
    }
    printf("%s%6d\n", "Soma 1..n = ", total);
    printf("Digite op (1..3):\n");
    scanf("%d", &op);
    if ((op == 1)) {
        printf("Soma\n");
    }
    else if ((op == 2)) {
        printf("Subtracao\n");
    }
    else if ((op == 3)) {
        printf("Multiplicacao\n");
    }
    else {
        printf("Invalido\n");
    }
    return 0;
}


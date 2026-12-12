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
    int n;
    int soma;
    double media;

    printf("Digite um inteiro n:\n");
    scanf("%d", &n);
    soma = 0;
    for (i = 1; i <= n; i += 1) {
        soma = (soma + i);
    }
    media = ((double)(soma) / n);
    if ((soma > 10)) {
        printf("Soma maior que 10\n");
    }
    else {
        printf("Soma pequena\n");
    }
    printf("%s%6d%s%8.2f\n", "Soma = ", soma, "  Media = ", media);
    return 0;
}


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
    double a;
    double b;
    double r;
    int op;

    printf("1=soma 2=sub 3=mult 4=div 5=pot\n");
    printf("Digite a operacao e dois numeros:\n");
    scanf("%d", &op);
    scanf("%lf %lf", &a, &b);
    if ((op == 1)) {
        r = (a + b);
    }
    else if ((op == 2)) {
        r = (a - b);
    }
    else if ((op == 3)) {
        r = (a * b);
    }
    else if ((op == 4)) {
        r = (a / b);
    }
    else if ((op == 5)) {
        r = pow(a, b);
    }
    else {
        r = 0.0;
    }
    printf("%s%10.4f\n", "Resultado = ", r);
    return 0;
}


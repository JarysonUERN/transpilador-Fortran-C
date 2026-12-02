#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "lexer.h"
#include "parser.h"
#include "codegen.h"

static char *read_file(const char *path) {
    FILE *fp = fopen(path, "rb");
    if (!fp) {
        fprintf(stderr, "erro: nao foi possivel abrir '%s'\n", path);
        return NULL;
    }
    fseek(fp, 0, SEEK_END);
    long size = ftell(fp);
    fseek(fp, 0, SEEK_SET);
    char *buf = (char *)malloc(size + 1);
    if (size > 0) fread(buf, 1, size, fp);
    buf[size] = 0;
    fclose(fp);
    return buf;
}

static char *derive_output(const char *input) {
    size_t len = strlen(input);
    const char *dot = strrchr(input, '.');
    size_t base = dot ? (size_t)(dot - input) : len;
    char *out = (char *)malloc(base + 3);
    memcpy(out, input, base);
    out[base] = '.';
    out[base + 1] = 'c';
    out[base + 2] = 0;
    return out;
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "uso: fortc <arquivo.f90> [saida.c]\n");
        return 1;
    }

    char *src = read_file(argv[1]);
    if (!src) return 1;

    TokenList *tl = lex(src);
    free(src);

    parser_init(tl);
    Node *prog = parse_program();

    if (parser_had_error() || !prog) {
        fprintf(stderr, "erro de parsing: %s\n", parser_error());
        lex_free(tl);
        return 1;
    }

    char *code = generate_c(prog);

    char *out = (argc >= 3) ? argv[2] : derive_output(argv[1]);
    FILE *fp = fopen(out, "w");
    if (!fp) {
        fprintf(stderr, "erro: nao foi possivel escrever '%s'\n", out);
        lex_free(tl);
        free(code);
        if (argc < 3) free(out);
        return 1;
    }
    fputs(code, fp);
    fclose(fp);
    printf("ok: %s -> %s\n", argv[1], out);

    free(code);
    lex_free(tl);
    if (argc < 3) free(out);
    return 0;
}

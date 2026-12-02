#include "lexer.h"
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

static void append_tok(TokenList *tl, Token t) {
    if (tl->count >= tl->cap) {
        tl->cap = tl->cap ? tl->cap * 2 : 256;
        tl->toks = (Token *)realloc(tl->toks, tl->cap * sizeof(Token));
    }
    tl->toks[tl->count++] = t;
}

static char *dupstr(const char *s, int n) {
    char *p = (char *)malloc(n + 1);
    memcpy(p, s, n);
    p[n] = 0;
    return p;
}

static int is_ident_start(int c) {
    return isalpha((unsigned char)c) || c == '_';
}

static int is_ident_char(int c) {
    return isalnum((unsigned char)c) || c == '_';
}

TokenList *lex(const char *src) {
    TokenList *tl = (TokenList *)calloc(1, sizeof(TokenList));
    int i = 0, line = 1, col = 1;
    int n = (int)strlen(src);

    while (i < n) {
        int c = src[i];
        if (c == '\n') {
            append_tok(tl, (Token){T_NEWLINE, NULL, 0, 0, line, col});
            i++; line++; col = 1;
            continue;
        }
        if (c == ' ' || c == '\t' || c == '\r') { i++; col++; continue; }
        if (c == '!') {
            while (i < n && src[i] != '\n') { i++; col++; }
            continue;
        }
        if (c == '\'' || c == '"') {
            int quote = c;
            int start = i;
            i++; col++;
            int startcol = col - 1;
            while (i < n) {
                if (src[i] == quote) {
                    if (i + 1 < n && src[i + 1] == quote) { i += 2; col += 2; continue; }
                    break;
                }
                if (src[i] == '\n') { line++; col = 1; i++; continue; }
                i++; col++;
            }
            int len = i - start;
            char *txt = dupstr(src + start, len);
            int clen = len - 1;
            char *un = dupstr(txt + 1, clen);
            int j, k;
            for (j = 0, k = 0; j < clen; j++, k++) {
                if (un[j] == quote && j + 1 < clen && un[j + 1] == quote) { un[k] = quote; j++; }
                else un[k] = un[j];
            }
            un[k] = 0;
            free(txt);
            append_tok(tl, (Token){T_STRING, un, 0, 0, line, startcol});
            if (i < n && src[i] == quote) { i++; col++; }
            continue;
        }
        if (isdigit((unsigned char)c) ||
            (c == '.' && i + 1 < n && isdigit((unsigned char)src[i + 1]))) {
            int start = i, startcol = col;
            int is_real = 0;
            if (c == '.') {
                is_real = 1;
                i++; col++;
                while (i < n && isdigit((unsigned char)src[i])) { i++; col++; }
            } else {
                while (i < n && isdigit((unsigned char)src[i])) { i++; col++; }
                if (i < n && src[i] == '.') {
                    is_real = 1;
                    i++; col++;
                    while (i < n && isdigit((unsigned char)src[i])) { i++; col++; }
                }
            }
            if (i < n && (src[i] == 'e' || src[i] == 'E' ||
                          src[i] == 'd' || src[i] == 'D')) {
                int save = i, savecol = col;
                i++; col++;
                if (i < n && (src[i] == '+' || src[i] == '-')) { i++; col++; }
                if (i < n && isdigit((unsigned char)src[i])) {
                    is_real = 1;
                    while (i < n && isdigit((unsigned char)src[i])) { i++; col++; }
                } else {
                    i = save; col = savecol;
                }
            }
            if (i < n && src[i] == '_') {
                while (i < n && is_ident_char(src[i])) { i++; col++; }
            }
            char *txt = dupstr(src + start, i - start);
            Token t;
            if (is_real) {
                t = (Token){T_REAL, txt, strtod(txt, NULL), 0, line, startcol};
            } else {
                t = (Token){T_INT, txt, 0, strtol(txt, NULL, 10), line, startcol};
            }
            append_tok(tl, t);
            continue;
        }
        if (is_ident_start(c)) {
            int start = i, startcol = col;
            while (i < n && is_ident_char(src[i])) { i++; col++; }
            char *txt = dupstr(src + start, i - start);
            for (int j = 0; txt[j]; j++) txt[j] = (char)tolower((unsigned char)txt[j]);
            append_tok(tl, (Token){T_IDENT, txt, 0, 0, line, startcol});
            continue;
        }
        if (c == '.') {
            int start = i, startcol = col;
            while (i < n && (isalpha((unsigned char)src[i]) || src[i] == '.')) { i++; col++; }
            char *txt = dupstr(src + start, i - start);
            for (int j = 0; txt[j]; j++) txt[j] = (char)tolower((unsigned char)txt[j]);
            TokenType ty = T_EOF;
            if (strcmp(txt, ".eq.") == 0) ty = T_EQ;
            else if (strcmp(txt, ".ne.") == 0) ty = T_NE;
            else if (strcmp(txt, ".lt.") == 0) ty = T_LT;
            else if (strcmp(txt, ".le.") == 0) ty = T_LE;
            else if (strcmp(txt, ".gt.") == 0) ty = T_GT;
            else if (strcmp(txt, ".ge.") == 0) ty = T_GE;
            else if (strcmp(txt, ".and.") == 0) ty = T_AND;
            else if (strcmp(txt, ".or.") == 0) ty = T_OR;
            else if (strcmp(txt, ".not.") == 0) ty = T_NOT;
            else if (strcmp(txt, ".true.") == 0) ty = T_TRUE;
            else if (strcmp(txt, ".false.") == 0) ty = T_FALSE;
            else if (strcmp(txt, ".eqv.") == 0) ty = T_EQ;
            else if (strcmp(txt, ".neqv.") == 0) ty = T_NE;
            if (ty == T_EOF) {
                free(txt);
                append_tok(tl, (Token){T_EOF, NULL, 0, 0, line, startcol});
                i = start + 1; col = startcol + 1;
            } else {
                append_tok(tl, (Token){ty, txt, 0, 0, line, startcol});
            }
            continue;
        }
        Token t = {T_EOF, NULL, 0, 0, line, col};
        switch (c) {
            case '+': t.type = T_PLUS; break;
            case '-': t.type = T_MINUS; break;
            case '*':
                if (i + 1 < n && src[i + 1] == '*') { t.type = T_STARSTAR; i++; col++; }
                else t.type = T_STAR;
                break;
            case '/':
                if (i + 1 < n && src[i + 1] == '=') { t.type = T_NE; i++; col++; }
                else t.type = T_SLASH;
                break;
            case '(': t.type = T_LPAREN; break;
            case ')': t.type = T_RPAREN; break;
            case ',': t.type = T_COMMA; break;
            case ';': t.type = T_SEMI; break;
            case '&':
                i++;
                col++;
                while (i < n && (src[i] == ' ' || src[i] == '\t')) { i++; col++; }
                if (i < n && src[i] == '!') {
                    while (i < n && src[i] != '\n') { i++; col++; }
                }
                if (i < n && src[i] == '\n') { i++; line++; col = 1; }
                continue;
            case ':':
                if (i + 1 < n && src[i + 1] == ':') { t.type = T_DCOLON; i++; col++; }
                else t.type = T_COLON;
                break;
            case '=':
                if (i + 1 < n && src[i + 1] == '=') { t.type = T_EQ; i++; col++; }
                else t.type = T_EQUALS;
                break;
            case '<':
                if (i + 1 < n && src[i + 1] == '=') { t.type = T_LE; i++; col++; }
                else t.type = T_LT;
                break;
            case '>':
                if (i + 1 < n && src[i + 1] == '=') { t.type = T_GE; i++; col++; }
                else t.type = T_GT;
                break;
            default:
                i++; col++;
                continue;
        }
        i++; col++;
        append_tok(tl, t);
    }
    append_tok(tl, (Token){T_EOF, NULL, 0, 0, line, col});
    return tl;
}

void lex_free(TokenList *tl) {
    if (!tl) return;
    for (int i = 0; i < tl->count; i++) free(tl->toks[i].text);
    free(tl->toks);
    free(tl);
}

const char *tok_name(TokenType t) {
    switch (t) {
        case T_EOF: return "EOF";
        case T_IDENT: return "IDENT";
        case T_INT: return "INT";
        case T_REAL: return "REAL";
        case T_STRING: return "STRING";
        case T_PLUS: return "+";
        case T_MINUS: return "-";
        case T_STAR: return "*";
        case T_STARSTAR: return "**";
        case T_SLASH: return "/";
        case T_LPAREN: return "(";
        case T_RPAREN: return ")";
        case T_COMMA: return ",";
        case T_COLON: return ":";
        case T_DCOLON: return "::";
        case T_EQUALS: return "=";
        case T_EQ: return "==";
        case T_NE: return "/=";
        case T_LT: return "<";
        case T_LE: return "<=";
        case T_GT: return ">";
        case T_GE: return ">=";
        case T_AND: return ".and.";
        case T_OR: return ".or.";
        case T_NOT: return ".not.";
        case T_TRUE: return ".true.";
        case T_FALSE: return ".false.";
        case T_SEMI: return ";";
        case T_NEWLINE: return "NEWLINE";
    }
    return "?";
}

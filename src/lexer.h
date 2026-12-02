#ifndef LEXER_H
#define LEXER_H

typedef enum {
    T_EOF = 0,
    T_IDENT,
    T_INT,
    T_REAL,
    T_STRING,
    T_PLUS,
    T_MINUS,
    T_STAR,
    T_STARSTAR,
    T_SLASH,
    T_LPAREN,
    T_RPAREN,
    T_COMMA,
    T_COLON,
    T_DCOLON,
    T_EQUALS,
    T_EQ,
    T_NE,
    T_LT,
    T_LE,
    T_GT,
    T_GE,
    T_AND,
    T_OR,
    T_NOT,
    T_TRUE,
    T_FALSE,
    T_SEMI,
    T_NEWLINE
} TokenType;

typedef struct {
    TokenType type;
    char *text;
    double dval;
    long ival;
    int line;
    int col;
} Token;

typedef struct {
    Token *toks;
    int count;
    int cap;
} TokenList;

TokenList *lex(const char *src);
void lex_free(TokenList *tl);
const char *tok_name(TokenType t);

#endif

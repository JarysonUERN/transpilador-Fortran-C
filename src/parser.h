#ifndef PARSER_H
#define PARSER_H

#include "lexer.h"
#include "ast.h"

void parser_init(TokenList *tl);
Node *parse_program(void);
int parser_had_error(void);
const char *parser_error(void);

#endif

#ifndef SYMTAB_H
#define SYMTAB_H

#include "ast.h"

typedef struct Sym {
    char *name;
    VarType type;
    int is_array;
    int is_param;
    int char_len;
    struct Sym *next;
} Sym;

void sym_init(void);
Sym *sym_lookup(const char *name);
Sym *sym_add(const char *name, VarType type, int char_len);
void sym_free_all(void);

#endif

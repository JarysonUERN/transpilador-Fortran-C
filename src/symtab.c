#include "symtab.h"
#include <stdlib.h>
#include <string.h>

static Sym *head = NULL;

void sym_init(void) { head = NULL; }

Sym *sym_lookup(const char *name) {
    for (Sym *s = head; s; s = s->next)
        if (strcmp(s->name, name) == 0) return s;
    return NULL;
}

Sym *sym_add(const char *name, VarType type, int char_len) {
    Sym *s = (Sym *)calloc(1, sizeof(Sym));
    s->name = xstrdup(name);
    s->type = type;
    s->char_len = char_len;
    s->next = head;
    head = s;
    return s;
}

void sym_free_all(void) {
    Sym *s = head;
    while (s) {
        Sym *n = s->next;
        free(s->name);
        free(s);
        s = n;
    }
    head = NULL;
}

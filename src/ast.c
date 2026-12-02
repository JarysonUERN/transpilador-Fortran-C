#include "ast.h"
#include <stdlib.h>
#include <string.h>

Node *new_node(NodeKind k) {
    Node *n = (Node *)calloc(1, sizeof(Node));
    n->kind = k;
    n->type = TY_REAL;
    n->char_len = 0;
    return n;
}

char *xstrdup(const char *s) {
    size_t n = strlen(s) + 1;
    char *p = (char *)malloc(n);
    memcpy(p, s, n);
    return p;
}

void node_list_add(NodeList *l, Node *n) {
    if (l->count >= l->cap) {
        l->cap = l->cap ? l->cap * 2 : 8;
        l->items = (Node **)realloc(l->items, l->cap * sizeof(Node *));
    }
    l->items[l->count++] = n;
}

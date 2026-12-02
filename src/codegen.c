#include "codegen.h"
#include "symtab.h"
#include "lexer.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <stdarg.h>
#include <ctype.h>

typedef struct {
    char *s;
    int len;
    int cap;
} SB;

static void sb_init(SB *b) { b->s = NULL; b->len = 0; b->cap = 0; }

static void sb_append(SB *b, const char *s) {
    int n = (int)strlen(s);
    if (b->len + n + 1 > b->cap) {
        b->cap = (b->len + n + 1) * 2;
        b->s = (char *)realloc(b->s, b->cap);
    }
    memcpy(b->s + b->len, s, n);
    b->len += n;
    b->s[b->len] = 0;
}

static void sb_char(SB *b, char c) {
    if (b->len + 2 > b->cap) {
        b->cap = (b->len + 2) * 2;
        b->s = (char *)realloc(b->s, b->cap);
    }
    b->s[b->len++] = c;
    b->s[b->len] = 0;
}

static void sb_appendf(SB *b, const char *fmt, ...) {
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    sb_append(b, buf);
}

static void indent(SB *b, int n) {
    for (int i = 0; i < n; i++) sb_append(b, "    ");
}

static VarType expr_type(Node *n);

static const char *type_c(VarType t) {
    switch (t) {
        case TY_INT: return "int";
        case TY_REAL:
        case TY_DOUBLE: return "double";
        case TY_CHAR:
        case TY_STRING: return "char";
        case TY_BOOL: return "int";
    }
    return "double";
}

static const char *fmt_out(VarType t) {
    switch (t) {
        case TY_INT: return "%d";
        case TY_REAL:
        case TY_DOUBLE: return "%f";
        case TY_CHAR:
        case TY_STRING: return "%s";
        case TY_BOOL: return "%d";
    }
    return "%f";
}

static const char *fmt_scan(VarType t) {
    switch (t) {
        case TY_INT: return "%d";
        case TY_REAL:
        case TY_DOUBLE: return "%lf";
        case TY_CHAR:
        case TY_STRING: return "%s";
        case TY_BOOL: return "%d";
    }
    return "%lf";
}

static void emit_expr(Node *n, SB *b);

static void emit_double(SB *b, double d) {
    char buf[64];
    snprintf(buf, sizeof(buf), "%.16g", d);
    if (!strpbrk(buf, ".eEnN")) strcat(buf, ".0");
    sb_append(b, buf);
}

static void emit_cstr(SB *b, const char *s) {
    sb_char(b, '"');
    for (; *s; s++) {
        if (*s == '"') sb_append(b, "\\\"");
        else if (*s == '\\') sb_append(b, "\\\\");
        else if (*s == '%') sb_append(b, "%%");
        else sb_char(b, *s);
    }
    sb_char(b, '"');
}

static VarType expr_type(Node *n) {
    if (!n) return TY_REAL;
    switch (n->kind) {
        case N_INT: return TY_INT;
        case N_REAL: return TY_REAL;
        case N_STRING: return TY_STRING;
        case N_TRUE:
        case N_FALSE: return TY_BOOL;
        case N_VAR: {
            Sym *s = sym_lookup(n->name);
            return s ? s->type : TY_REAL;
        }
        case N_UNARY:
            return n->op == T_NOT ? TY_BOOL : expr_type(n->lhs);
        case N_BINARY:
            if (n->op == T_EQ || n->op == T_NE || n->op == T_LT || n->op == T_LE ||
                n->op == T_GT || n->op == T_GE || n->op == T_AND || n->op == T_OR)
                return TY_BOOL;
            {
                VarType a = expr_type(n->lhs);
                VarType b = expr_type(n->rhs);
                if (a == TY_REAL || b == TY_REAL || a == TY_DOUBLE || b == TY_DOUBLE)
                    return TY_REAL;
                return TY_INT;
            }
        case N_CALL:
            if (!strcmp(n->name, "int") || !strcmp(n->name, "nint") ||
                !strcmp(n->name, "aint") || !strcmp(n->name, "len"))
                return TY_INT;
            if (!strcmp(n->name, "mod")) {
                VarType a = n->children.count ? expr_type(n->children.items[0]) : TY_REAL;
                return a == TY_INT ? TY_INT : TY_REAL;
            }
            return TY_REAL;
        default:
            return TY_REAL;
    }
}

static void emit_args(NodeList *list, SB *b) {
    for (int i = 0; i < list->count; i++) {
        if (i > 0) sb_append(b, ", ");
        emit_expr(list->items[i], b);
    }
}

static void emit_call(Node *n, SB *b) {
    const char *f = n->name;
    if (!strcmp(f, "sqrt") || !strcmp(f, "sin") || !strcmp(f, "cos") ||
        !strcmp(f, "tan") || !strcmp(f, "asin") || !strcmp(f, "acos") ||
        !strcmp(f, "atan") || !strcmp(f, "atan2") || !strcmp(f, "sinh") ||
        !strcmp(f, "cosh") || !strcmp(f, "tanh") || !strcmp(f, "exp") ||
        !strcmp(f, "log") || !strcmp(f, "log10") || !strcmp(f, "ceiling") ||
        !strcmp(f, "floor") || !strcmp(f, "pow")) {
        if (!strcmp(f, "log10")) sb_append(b, "log10");
        else if (!strcmp(f, "ceiling")) sb_append(b, "ceil");
        else sb_append(b, f);
        sb_char(b, '(');
        emit_args(&n->children, b);
        sb_char(b, ')');
        return;
    }
    if (!strcmp(f, "abs")) {
        VarType t = n->children.count ? expr_type(n->children.items[0]) : TY_REAL;
        sb_append(b, t == TY_INT ? "abs(" : "fabs(");
        emit_args(&n->children, b);
        sb_char(b, ')');
        return;
    }
    if (!strcmp(f, "min") || !strcmp(f, "max")) {
        sb_append(b, !strcmp(f, "min") ? "fmin(" : "fmax(");
        emit_args(&n->children, b);
        sb_char(b, ')');
        return;
    }
    if (!strcmp(f, "mod")) {
        VarType t = n->children.count ? expr_type(n->children.items[0]) : TY_REAL;
        if (t == TY_INT) {
            sb_char(b, '(');
            emit_expr(n->children.items[0], b);
            sb_append(b, " % ");
            emit_expr(n->children.items[1], b);
            sb_char(b, ')');
        } else {
            sb_append(b, "fmod(");
            emit_args(&n->children, b);
            sb_char(b, ')');
        }
        return;
    }
    if (!strcmp(f, "int")) {
        sb_append(b, "(int)(");
        emit_args(&n->children, b);
        sb_append(b, ")");
        return;
    }
    if (!strcmp(f, "real") || !strcmp(f, "dble")) {
        sb_append(b, "(double)(");
        emit_args(&n->children, b);
        sb_append(b, ")");
        return;
    }
    if (!strcmp(f, "nint")) {
        sb_append(b, "(int)lround(");
        emit_args(&n->children, b);
        sb_append(b, ")");
        return;
    }
    if (!strcmp(f, "aint")) {
        sb_append(b, "trunc(");
        emit_args(&n->children, b);
        sb_char(b, ')');
        return;
    }
    sb_append(b, f);
    sb_char(b, '(');
    emit_args(&n->children, b);
    sb_char(b, ')');
}

static void emit_expr(Node *n, SB *b) {
    switch (n->kind) {
        case N_INT: sb_appendf(b, "%ld", n->ival); return;
        case N_REAL: emit_double(b, n->dval); return;
        case N_STRING: emit_cstr(b, n->sval); return;
        case N_TRUE: sb_append(b, "1"); return;
        case N_FALSE: sb_append(b, "0"); return;
        case N_VAR: sb_append(b, n->name); return;
        case N_UNARY: {
            if (n->op == T_NOT) sb_append(b, "!(");
            else if (n->op == T_MINUS) sb_char(b, '-');
            else sb_char(b, '+');
            emit_expr(n->lhs, b);
            if (n->op == T_NOT) sb_char(b, ')');
            return;
        }
        case N_BINARY: {
            const char *op = NULL;
            int is_pow = 0;
            switch (n->op) {
                case T_PLUS: op = " + "; break;
                case T_MINUS: op = " - "; break;
                case T_STAR: op = " * "; break;
                case T_SLASH: op = " / "; break;
                case T_STARSTAR: is_pow = 1; break;
                case T_EQ: op = " == "; break;
                case T_NE: op = " != "; break;
                case T_LT: op = " < "; break;
                case T_LE: op = " <= "; break;
                case T_GT: op = " > "; break;
                case T_GE: op = " >= "; break;
                case T_AND: op = " && "; break;
                case T_OR: op = " || "; break;
                default: op = " ? "; break;
            }
            if (is_pow) {
                sb_append(b, "pow(");
                emit_expr(n->lhs, b);
                sb_append(b, ", ");
                emit_expr(n->rhs, b);
                sb_char(b, ')');
            } else {
                sb_char(b, '(');
                emit_expr(n->lhs, b);
                sb_append(b, op);
                emit_expr(n->rhs, b);
                sb_char(b, ')');
            }
            return;
        }
        case N_CALL: emit_call(n, b); return;
        default: sb_append(b, "0"); return;
    }
}

static void emit_declaration(Node *n, SB *b, int ind) {
    indent(b, ind);
    if (n->type == TY_CHAR && n->char_len > 0) {
        sb_appendf(b, "char %s[%d];\n", n->name, n->char_len + 1);
    } else {
        if (n->is_param && n->decl_init) {
            sb_appendf(b, "const %s %s = ", type_c(n->type), n->name);
            emit_expr(n->decl_init, b);
            sb_append(b, ";\n");
        } else {
            sb_appendf(b, "%s %s;\n", type_c(n->type), n->name);
        }
    }
}

static void emit_block(Node *block, SB *b, int ind);

static void emit_if(Node *n, SB *b, int ind) {
    for (int i = 0; i < n->cases.count; i++) {
        indent(b, ind);
        sb_append(b, i > 0 ? "else if (" : "if (");
        emit_expr(n->cases.items[i], b);
        sb_append(b, ") ");
        emit_block(n->blocks.items[i], b, ind);
    }
    if (n->has_default) {
        indent(b, ind);
        sb_append(b, "else ");
        emit_block(n->default_block, b, ind);
    }
}

static void emit_select(Node *n, SB *b, int ind) {
    for (int i = 0; i < n->cases.count; i++) {
        indent(b, ind);
        if (i == 0) sb_append(b, "if (");
        else sb_append(b, "else if (");
        emit_expr(n->cases.items[i], b);
        sb_append(b, ") ");
        emit_block(n->blocks.items[i], b, ind);
    }
    if (n->has_default) {
        indent(b, ind);
        sb_append(b, "else ");
        emit_block(n->default_block, b, ind);
    }
}

static void add_fmt_item(NodeList *args, Node *n, int *item) {
    if (*item < n->children.count) {
        node_list_add(args, n->children.items[*item]);
        (*item)++;
    }
}

static void emit_desc(SB *fmt, const char *f, int *i, int len, NodeList *args, Node *n, int *item) {
    char d = (char)toupper((unsigned char)f[*i]);
    (*i)++;
    switch (d) {
        case 'I': {
            int w = 0;
            while (*i < len && isdigit((unsigned char)f[*i])) { w = w * 10 + f[*i] - '0'; (*i)++; }
            if (*i < len && f[*i] == '.') { (*i)++; while (*i < len && isdigit((unsigned char)f[*i])) (*i)++; }
            sb_appendf(fmt, "%%%dd", w);
            add_fmt_item(args, n, item);
            break;
        }
        case 'F': {
            int w = 0, p = 0;
            while (*i < len && isdigit((unsigned char)f[*i])) { w = w * 10 + f[*i] - '0'; (*i)++; }
            if (*i < len && f[*i] == '.') { (*i)++; while (*i < len && isdigit((unsigned char)f[*i])) { p = p * 10 + f[*i] - '0'; (*i)++; } }
            sb_appendf(fmt, "%%%d.%df", w, p);
            add_fmt_item(args, n, item);
            break;
        }
        case 'E': case 'D': {
            int w = 0, p = 0;
            while (*i < len && isdigit((unsigned char)f[*i])) { w = w * 10 + f[*i] - '0'; (*i)++; }
            if (*i < len && f[*i] == '.') { (*i)++; while (*i < len && isdigit((unsigned char)f[*i])) { p = p * 10 + f[*i] - '0'; (*i)++; } }
            if (*i < len && (f[*i] == 'E' || f[*i] == 'e' || f[*i] == 'D' || f[*i] == 'd')) (*i)++;
            sb_appendf(fmt, "%%%d.%dE", w, p);
            add_fmt_item(args, n, item);
            break;
        }
        case 'A': {
            while (*i < len && isdigit((unsigned char)f[*i])) (*i)++;
            sb_append(fmt, "%s");
            add_fmt_item(args, n, item);
            break;
        }
        case 'L': {
            while (*i < len && isdigit((unsigned char)f[*i])) (*i)++;
            sb_append(fmt, "%d");
            add_fmt_item(args, n, item);
            break;
        }
        case 'G': {
            while (*i < len && (isdigit((unsigned char)f[*i]) || f[*i] == '.')) (*i)++;
            sb_append(fmt, "%g");
            add_fmt_item(args, n, item);
            break;
        }
        case 'X':
            sb_char(fmt, ' ');
            break;
        default:
            while (*i < len && (isalnum((unsigned char)f[*i]) || f[*i] == '.' ||
                   f[*i] == '+' || f[*i] == '-')) (*i)++;
            break;
    }
}

static void emit_format_write(Node *n, SB *b, int ind) {
    SB fmt;
    sb_init(&fmt);
    const char *f = n->format_str;
    int len = (int)strlen(f);
    int i = 0;
    if (i < len && f[i] == '(') i++;
    if (len > 0 && f[len - 1] == ')') len--;

    NodeList args = { NULL, 0, 0 };
    int item = 0;

    while (i < len) {
        if (isspace((unsigned char)f[i]) || f[i] == ',') { i++; continue; }
        if (f[i] == '\'' || f[i] == '"') {
            int q = f[i]; i++;
            while (i < len && f[i] != q) {
                char c = f[i];
                if (c == '\\') { sb_append(&fmt, "\\\\"); i++; continue; }
                if (c == '"') sb_append(&fmt, "\\\"");
                else if (c == '%') sb_append(&fmt, "%%");
                else sb_char(&fmt, c);
                i++;
            }
            if (i < len && f[i] == q) i++;
            continue;
        }
        if (f[i] == '/') { sb_append(&fmt, "\\n"); i++; continue; }
        if (f[i] == ':') { i++; continue; }

        if (isdigit((unsigned char)f[i])) {
            int start = i;
            while (i < len && isdigit((unsigned char)f[i])) i++;
            int rep = atoi(f + start);
            if (i < len && f[i] == 'P') { i++; continue; }
            if (i < len && (f[i] == 'X' || f[i] == 'x')) {
                i++;
                for (int r = 0; r < rep; r++) sb_char(&fmt, ' ');
                continue;
            }
            for (int r = 0; r < rep && i < len; r++)
                emit_desc(&fmt, f, &i, len, &args, n, &item);
            continue;
        }

        emit_desc(&fmt, f, &i, len, &args, n, &item);
    }

    sb_append(&fmt, "\\n");

    indent(b, ind);
    sb_append(b, "printf(\"");
    sb_append(b, fmt.s);
    sb_append(b, "\"");
    for (int a = 0; a < args.count; a++) {
        sb_append(b, ", ");
        emit_expr(args.items[a], b);
    }
    sb_append(b, ");\n");
    free(fmt.s);
    free(args.items);
}

static void emit_stmt(Node *n, SB *b, int ind) {
    if (n->kind == N_DECL) { emit_declaration(n, b, ind); return; }

    switch (n->kind) {
        case N_ASSIGN: {
            Sym *s = sym_lookup(n->lhs->name);
            if (s && s->type == TY_CHAR) {
                indent(b, ind);
                sb_append(b, "strcpy(");
                emit_expr(n->lhs, b);
                sb_append(b, ", ");
                emit_expr(n->rhs, b);
                sb_append(b, ");\n");
            } else {
                indent(b, ind);
                emit_expr(n->lhs, b);
                sb_append(b, " = ");
                emit_expr(n->rhs, b);
                sb_append(b, ";\n");
            }
            return;
        }
        case N_READ: {
            indent(b, ind);
            sb_append(b, "scanf(\"");
            for (int i = 0; i < n->children.count; i++) {
                if (i > 0) sb_append(b, " ");
                sb_append(b, fmt_scan(expr_type(n->children.items[i])));
            }
            sb_append(b, "\"");
            for (int i = 0; i < n->children.count; i++) {
                sb_append(b, ", &");
                emit_expr(n->children.items[i], b);
            }
            sb_append(b, ");\n");
            return;
        }
        case N_WRITE: {
            if (n->write_fmt) {
                emit_format_write(n, b, ind);
            } else {
                indent(b, ind);
                sb_append(b, "printf(\"");
                for (int i = 0; i < n->children.count; i++) {
                    if (i > 0) sb_append(b, " ");
                    Node *it = n->children.items[i];
                    if (it->kind == N_STRING) {
                        for (char *p = it->sval; *p; p++) {
                            if (*p == '"') sb_append(b, "\\\"");
                            else if (*p == '\\') sb_append(b, "\\\\");
                            else if (*p == '%') sb_append(b, "%%");
                            else sb_char(b, *p);
                        }
                    } else {
                        sb_append(b, fmt_out(expr_type(it)));
                    }
                }
                sb_append(b, "\\n\"");
                for (int i = 0; i < n->children.count; i++) {
                    if (n->children.items[i]->kind != N_STRING) {
                        sb_append(b, ", ");
                        emit_expr(n->children.items[i], b);
                    }
                }
                sb_append(b, ");\n");
            }
            return;
        }
        case N_IF: emit_if(n, b, ind); return;
        case N_DO: {
            indent(b, ind);
            if (n->cond) {
                sb_append(b, "while (");
                emit_expr(n->cond, b);
                sb_append(b, ") ");
                emit_block(n->children.items[0], b, ind);
            } else {
                sb_append(b, "for (");
                emit_expr(n->do_var, b);
                sb_append(b, " = ");
                emit_expr(n->do_start, b);
                sb_append(b, "; ");
                emit_expr(n->do_var, b);
                sb_append(b, " <= ");
                emit_expr(n->do_end, b);
                sb_append(b, "; ");
                emit_expr(n->do_var, b);
                sb_append(b, " += ");
                if (n->has_do_step) emit_expr(n->do_step, b);
                else sb_append(b, "1");
                sb_append(b, ") ");
                emit_block(n->children.items[0], b, ind);
            }
            return;
        }
        case N_SELECT: emit_select(n, b, ind); return;
        case N_STOP: {
            if (n->op == 1) { indent(b, ind); sb_append(b, "break;\n"); return; }
            if (n->op == 2) { indent(b, ind); sb_append(b, "continue;\n"); return; }
            if (n->op == 3) return;
            if (n->sval) {
                indent(b, ind);
                sb_append(b, "printf(\"%s\\n\", ");
                emit_cstr(b, n->sval);
                sb_append(b, ");\n");
            }
            indent(b, ind);
            sb_appendf(b, "return %ld;\n", n->ival);
            return;
        }
        case N_CALL: {
            indent(b, ind);
            emit_call(n, b);
            sb_append(b, ";\n");
            return;
        }
        default: return;
    }
}

static void emit_block(Node *block, SB *b, int ind) {
    sb_append(b, "{\n");
    for (int i = 0; i < block->children.count; i++)
        emit_stmt(block->children.items[i], b, ind + 1);
    indent(b, ind);
    sb_append(b, "}\n");
}

char *generate_c(Node *root) {
    SB b;
    sb_init(&b);

    sb_append(&b, "#include <stdio.h>\n");
    sb_append(&b, "#include <stdlib.h>\n");
    sb_append(&b, "#include <string.h>\n");
    sb_append(&b, "#include <math.h>\n\n");
    sb_append(&b, "int main(void) {\n");

    int any_decl = 0;
    for (int i = 0; i < root->children.count; i++)
        if (root->children.items[i]->kind == N_DECL) any_decl = 1;

    for (int i = 0; i < root->children.count; i++) {
        Node *c = root->children.items[i];
        if (c->kind == N_DECL) emit_declaration(c, &b, 1);
    }
    if (any_decl) sb_append(&b, "\n");

    for (int i = 0; i < root->children.count; i++) {
        Node *c = root->children.items[i];
        if (c->kind != N_DECL) emit_stmt(c, &b, 1);
    }

    sb_append(&b, "    return 0;\n");
    sb_append(&b, "}\n");

    return b.s;
}

#include "parser.h"
#include "symtab.h"
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <stdarg.h>
#include <setjmp.h>

static TokenList *TL;
static int pos;
static jmp_buf jb;
static char errbuf[512];
static int had_error = 0;

static Token *cur(void) { return &TL->toks[pos]; }

static void advance(void) { if (pos < TL->count - 1) pos++; }

static int is_kw(const char *s) {
    return cur()->type == T_IDENT && strcmp(cur()->text, s) == 0;
}

static void p_error(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(errbuf, sizeof(errbuf), fmt, ap);
    va_end(ap);
    had_error = 1;
    longjmp(jb, 1);
}

static int match(TokenType t) {
    if (cur()->type == t) { advance(); return 1; }
    return 0;
}

static void expect(TokenType t, const char *what) {
    if (cur()->type != t)
        p_error("esperado '%s' (linha %d), encontrado '%s'", what, cur()->line,
               cur()->type == T_IDENT ? cur()->text : tok_name(cur()->type));
    advance();
}

static void expect_kw(const char *kw) {
    if (!is_kw(kw))
        p_error("esperado '%s' (linha %d), encontrado '%s'", kw, cur()->line,
               cur()->type == T_IDENT ? cur()->text : tok_name(cur()->type));
    advance();
}

static void skip_seps(void) {
    while (cur()->type == T_NEWLINE || cur()->type == T_SEMI) advance();
}

static int is_type_kw(void) {
    return is_kw("integer") || is_kw("real") || is_kw("double") ||
           is_kw("character") || is_kw("logical");
}

static int at_stmt_end(void) {
    return cur()->type == T_NEWLINE || cur()->type == T_SEMI || cur()->type == T_EOF;
}

static Node *parse_expr(void);
static Node *parse_stmt(void);
static Node *parse_primary(void);
static Node *parse_power(void);
static Node *parse_unary(void);
static Node *parse_term(void);
static Node *parse_additive(void);
static Node *parse_relational(void);
static Node *parse_not(void);
static Node *parse_and(void);

static void parse_decl(NodeList *out) {
    VarType ty;
    int char_len = 0;

    if (is_kw("integer")) { ty = TY_INT; advance(); }
    else if (is_kw("real")) { ty = TY_REAL; advance(); }
    else if (is_kw("double")) { advance(); expect_kw("precision"); ty = TY_DOUBLE; }
    else if (is_kw("logical")) { ty = TY_BOOL; advance(); }
    else if (is_kw("character")) {
        ty = TY_CHAR; advance();
        if (cur()->type == T_STAR) {
            advance();
            if (cur()->type == T_INT) { char_len = (int)cur()->ival; advance(); }
        } else if (cur()->type == T_LPAREN) {
            advance();
            if (is_kw("len")) { advance(); expect(T_EQUALS, "="); }
            if (cur()->type == T_INT) { char_len = (int)cur()->ival; advance(); }
            else if (cur()->type == T_STAR) {
                advance();
                if (cur()->type == T_INT) { char_len = (int)cur()->ival; advance(); }
            }
            expect(T_RPAREN, ")");
        }
    } else {
        p_error("tipo de declaração desconhecido (linha %d)", cur()->line);
    }

    int is_param = 0;
    while (1) {
        while (cur()->type == T_COMMA) advance();
        if (is_kw("parameter")) { is_param = 1; advance(); }
        else if (is_kw("dimension") || is_kw("allocatable") || is_kw("save") ||
                 is_kw("intent") || is_kw("external") || is_kw("optional")) {
            advance();
            if (is_kw("in") || is_kw("out") || is_kw("inout")) advance();
            if (cur()->type == T_LPAREN) {
                int d = 1; advance();
                while (d > 0 && cur()->type != T_EOF) {
                    if (cur()->type == T_LPAREN) d++;
                    if (cur()->type == T_RPAREN) d--;
                    advance();
                }
            }
        } else break;
    }

    match(T_DCOLON);

    while (1) {
        if (cur()->type != T_IDENT)
            p_error("esperado nome de variável (linha %d)", cur()->line);
        char *name = cur()->text;
        advance();
        int c_len = char_len;
        if (ty == TY_CHAR && cur()->type == T_STAR) {
            advance();
            if (cur()->type == T_INT) { c_len = (int)cur()->ival; advance(); }
        }
        if (cur()->type == T_LPAREN) {
            int d = 1; advance();
            while (d > 0 && cur()->type != T_EOF) {
                if (cur()->type == T_LPAREN) d++;
                if (cur()->type == T_RPAREN) d--;
                advance();
            }
        }
        if (!sym_lookup(name)) sym_add(name, ty, c_len);

        Node *decl = new_node(N_DECL);
        decl->type = ty;
        decl->is_param = is_param;
        decl->char_len = c_len;
        decl->name = xstrdup(name);
        if (is_param && cur()->type == T_EQUALS) {
            advance();
            decl->decl_init = parse_expr();
        }
        node_list_add(out, decl);

        if (cur()->type == T_COMMA) { advance(); continue; }
        break;
    }
}

static Node *parse_primary(void) {
    if (cur()->type == T_INT) {
        Node *n = new_node(N_INT);
        n->type = TY_INT;
        n->ival = cur()->ival;
        advance();
        return n;
    }
    if (cur()->type == T_REAL) {
        Node *n = new_node(N_REAL);
        n->type = TY_REAL;
        n->dval = cur()->dval;
        advance();
        return n;
    }
    if (cur()->type == T_STRING) {
        Node *n = new_node(N_STRING);
        n->type = TY_STRING;
        n->sval = xstrdup(cur()->text);
        advance();
        return n;
    }
    if (cur()->type == T_TRUE) { advance(); Node *n = new_node(N_TRUE); n->type = TY_BOOL; return n; }
    if (cur()->type == T_FALSE) { advance(); Node *n = new_node(N_FALSE); n->type = TY_BOOL; return n; }
    if (cur()->type == T_LPAREN) {
        advance();
        Node *e = parse_expr();
        expect(T_RPAREN, ")");
        return e;
    }
    if (cur()->type == T_IDENT) {
        char *name = cur()->text;
        advance();
        if (cur()->type == T_LPAREN) {
            Node *call = new_node(N_CALL);
            call->name = xstrdup(name);
            advance();
            if (cur()->type != T_RPAREN) {
                while (1) {
                    node_list_add(&call->children, parse_expr());
                    if (cur()->type == T_COMMA) { advance(); continue; }
                    break;
                }
            }
            expect(T_RPAREN, ")");
            return call;
        }
        Node *n = new_node(N_VAR);
        n->name = xstrdup(name);
        return n;
    }
    p_error("expressão inesperada '%s' (linha %d)",
           cur()->type == T_IDENT ? cur()->text : tok_name(cur()->type), cur()->line);
    return NULL;
}

static Node *parse_power(void) {
    Node *lhs = parse_primary();
    if (cur()->type == T_STARSTAR) {
        advance();
        Node *n = new_node(N_BINARY);
        n->op = T_STARSTAR;
        n->lhs = lhs;
        n->rhs = parse_unary();
        return n;
    }
    return lhs;
}

static Node *parse_unary(void) {
    if (cur()->type == T_MINUS || cur()->type == T_PLUS) {
        int op = cur()->type;
        advance();
        Node *n = new_node(N_UNARY);
        n->op = op;
        n->lhs = parse_unary();
        return n;
    }
    if (cur()->type == T_NOT) {
        advance();
        Node *n = new_node(N_UNARY);
        n->op = T_NOT;
        n->lhs = parse_unary();
        return n;
    }
    return parse_power();
}

static Node *parse_term(void) {
    Node *lhs = parse_unary();
    while (cur()->type == T_STAR || cur()->type == T_SLASH) {
        int op = cur()->type;
        advance();
        Node *n = new_node(N_BINARY);
        n->op = op;
        n->lhs = lhs;
        n->rhs = parse_unary();
        lhs = n;
    }
    return lhs;
}

static Node *parse_additive(void) {
    Node *lhs = parse_term();
    while (cur()->type == T_PLUS || cur()->type == T_MINUS) {
        int op = cur()->type;
        advance();
        Node *n = new_node(N_BINARY);
        n->op = op;
        n->lhs = lhs;
        n->rhs = parse_term();
        lhs = n;
    }
    return lhs;
}

static Node *parse_relational(void) {
    Node *lhs = parse_additive();
    if (cur()->type == T_EQ || cur()->type == T_NE || cur()->type == T_LT ||
        cur()->type == T_LE || cur()->type == T_GT || cur()->type == T_GE) {
        int op = cur()->type;
        advance();
        Node *n = new_node(N_BINARY);
        n->op = op;
        n->type = TY_BOOL;
        n->lhs = lhs;
        n->rhs = parse_additive();
        lhs = n;
    }
    return lhs;
}

static Node *parse_not(void) {
    if (cur()->type == T_NOT) {
        advance();
        Node *n = new_node(N_UNARY);
        n->op = T_NOT;
        n->type = TY_BOOL;
        n->lhs = parse_not();
        return n;
    }
    return parse_relational();
}

static Node *parse_and(void) {
    Node *lhs = parse_not();
    while (cur()->type == T_AND) {
        advance();
        Node *n = new_node(N_BINARY);
        n->op = T_AND;
        n->type = TY_BOOL;
        n->lhs = lhs;
        n->rhs = parse_not();
        lhs = n;
    }
    return lhs;
}

static Node *parse_expr(void) {
    Node *lhs = parse_and();
    while (cur()->type == T_OR) {
        advance();
        Node *n = new_node(N_BINARY);
        n->op = T_OR;
        n->type = TY_BOOL;
        n->lhs = lhs;
        n->rhs = parse_and();
        lhs = n;
    }
    return lhs;
}

static Node *parse_read(void) {
    advance(); /* read */
    expect(T_LPAREN, "(");
    if (cur()->type == T_STAR) advance();
    else if (cur()->type == T_INT) advance();
    else p_error("unidade de READ não suportada (linha %d)", cur()->line);
    expect(T_COMMA, ",");
    if (cur()->type == T_STAR) advance();
    else if (cur()->type == T_INT) advance();
    else p_error("formato de READ não suportado (linha %d)", cur()->line);
    expect(T_RPAREN, ")");

    Node *n = new_node(N_READ);
    while (!at_stmt_end()) {
        if (cur()->type != T_IDENT)
            p_error("esperado variável em READ (linha %d)", cur()->line);
        Node *v = new_node(N_VAR);
        v->name = xstrdup(cur()->text);
        advance();
        node_list_add(&n->children, v);
        if (cur()->type == T_COMMA) { advance(); continue; }
        break;
    }
    return n;
}

static Node *parse_write(void) {
    advance(); /* write */
    expect(T_LPAREN, "(");
    if (cur()->type == T_STAR) advance();
    else if (cur()->type == T_INT) advance();
    else p_error("unidade de WRITE não suportada (linha %d)", cur()->line);
    expect(T_COMMA, ",");

    Node *n = new_node(N_WRITE);
    if (cur()->type == T_STRING) {
        n->write_fmt = 1;
        n->format_str = xstrdup(cur()->text);
        advance();
    } else if (cur()->type == T_STAR) {
        advance();
    } else if (cur()->type == T_INT) {
        advance();
    } else {
        p_error("formato de WRITE não suportado (linha %d)", cur()->line);
    }
    expect(T_RPAREN, ")");

    while (!at_stmt_end()) {
        node_list_add(&n->children, parse_expr());
        if (cur()->type == T_COMMA) { advance(); continue; }
        break;
    }
    return n;
}

static Node *parse_print(void) {
    advance(); /* print */
    Node *n = new_node(N_WRITE);
    if (cur()->type == T_STAR) advance();
    else if (cur()->type == T_STRING) {
        n->write_fmt = 1;
        n->format_str = xstrdup(cur()->text);
        advance();
    } else if (cur()->type == T_INT) {
        advance();
    } else p_error("formato de PRINT não suportado (linha %d)", cur()->line);

    if (cur()->type == T_COMMA) advance();
    while (!at_stmt_end()) {
        node_list_add(&n->children, parse_expr());
        if (cur()->type == T_COMMA) { advance(); continue; }
        break;
    }
    return n;
}

static Node *parse_stop(void) {
    advance(); /* stop */
    Node *n = new_node(N_STOP);
    if (cur()->type == T_INT) { n->ival = cur()->ival; advance(); }
    else if (cur()->type == T_STRING) { n->sval = xstrdup(cur()->text); advance(); }
    return n;
}

static Node *parse_block_until_else_end(void) {
    Node *block = new_node(N_BLOCK);
    skip_seps();
    while (cur()->type != T_EOF) {
        if (is_kw("else") || is_kw("end")) break;
        node_list_add(&block->children, parse_stmt());
        skip_seps();
    }
    return block;
}

static Node *parse_block_until_end(void) {
    Node *block = new_node(N_BLOCK);
    skip_seps();
    while (cur()->type != T_EOF && !is_kw("end")) {
        node_list_add(&block->children, parse_stmt());
        skip_seps();
    }
    return block;
}

static Node *parse_if(void) {
    advance(); /* if */
    expect(T_LPAREN, "(");
    Node *cond = parse_expr();
    expect(T_RPAREN, ")");

    Node *n = new_node(N_IF);
    n->cond = cond;

    if (!is_kw("then")) {
        Node *b = new_node(N_BLOCK);
        node_list_add(&b->children, parse_stmt());
        node_list_add(&n->cases, cond);
        node_list_add(&n->blocks, b);
        return n;
    }

    advance(); /* then */
    node_list_add(&n->cases, cond);
    node_list_add(&n->blocks, parse_block_until_else_end());

    while (is_kw("else")) {
        advance();
        if (is_kw("if") || is_kw("elseif")) {
            if (is_kw("elseif")) advance();
            else advance();
            expect(T_LPAREN, "(");
            Node *c = parse_expr();
            expect(T_RPAREN, ")");
            expect_kw("then");
            node_list_add(&n->cases, c);
            node_list_add(&n->blocks, parse_block_until_else_end());
        } else {
            n->has_default = 1;
            n->default_block = parse_block_until_end();
            break;
        }
    }
    expect_kw("end");
    if (is_kw("if")) advance();
    return n;
}

static Node *parse_do(void) {
    advance(); /* do */
    Node *n = new_node(N_DO);
    if (is_kw("while")) {
        advance();
        expect(T_LPAREN, "(");
        Node *cond = parse_expr();
        expect(T_RPAREN, ")");
        n->cond = cond;
    } else {
        if (cur()->type != T_IDENT) p_error("esperado variável de DO (linha %d)", cur()->line);
        Node *v = new_node(N_VAR);
        v->name = xstrdup(cur()->text);
        advance();
        n->do_var = v;
        expect(T_EQUALS, "=");
        n->do_start = parse_expr();
        expect(T_COMMA, ",");
        n->do_end = parse_expr();
        if (cur()->type == T_COMMA) {
            advance();
            n->do_step = parse_expr();
            n->has_do_step = 1;
        }
    }
    skip_seps();
    Node *body = new_node(N_BLOCK);
    while (cur()->type != T_EOF && !is_kw("end")) {
        node_list_add(&body->children, parse_stmt());
        skip_seps();
    }
    node_list_add(&n->children, body);
    expect_kw("end");
    if (is_kw("do")) advance();
    return n;
}

static Node *parse_case_selector(Node *sel) {
    if (cur()->type == T_COLON) {
        advance();
        Node *hi = parse_expr();
        Node *n = new_node(N_BINARY);
        n->op = T_LE; n->type = TY_BOOL;
        n->lhs = sel; n->rhs = hi;
        return n;
    }
    Node *lo = parse_expr();
    if (cur()->type == T_COLON) {
        advance();
        if (cur()->type == T_COMMA || cur()->type == T_RPAREN) {
            Node *n = new_node(N_BINARY);
            n->op = T_GE; n->type = TY_BOOL;
            n->lhs = sel; n->rhs = lo;
            return n;
        }
        Node *hi = parse_expr();
        Node *ge = new_node(N_BINARY);
        ge->op = T_GE; ge->type = TY_BOOL; ge->lhs = sel; ge->rhs = lo;
        Node *le = new_node(N_BINARY);
        le->op = T_LE; le->type = TY_BOOL; le->lhs = sel; le->rhs = hi;
        Node *and = new_node(N_BINARY);
        and->op = T_AND; and->type = TY_BOOL; and->lhs = ge; and->rhs = le;
        return and;
    }
    Node *n = new_node(N_BINARY);
    n->op = T_EQ; n->type = TY_BOOL;
    n->lhs = sel; n->rhs = lo;
    return n;
}

static Node *parse_select(void) {
    advance(); /* select */
    expect_kw("case");
    expect(T_LPAREN, "(");
    Node *sel = parse_expr();
    expect(T_RPAREN, ")");

    Node *n = new_node(N_SELECT);
    n->cond = sel;
    skip_seps();

    while (cur()->type != T_EOF && !is_kw("end")) {
        if (is_kw("case")) {
            advance();
            if (is_kw("default")) {
                advance();
                skip_seps();
                Node *b = new_node(N_BLOCK);
                while (cur()->type != T_EOF && !is_kw("case") && !is_kw("end")) {
                    node_list_add(&b->children, parse_stmt());
                    skip_seps();
                }
                n->has_default = 1;
                n->default_block = b;
            } else {
                expect(T_LPAREN, "(");
                Node *cond = NULL;
                while (1) {
                    Node *c = parse_case_selector(sel);
                    if (cond == NULL) cond = c;
                    else {
                        Node *o = new_node(N_BINARY);
                        o->op = T_OR; o->type = TY_BOOL; o->lhs = cond; o->rhs = c;
                        cond = o;
                    }
                    if (cur()->type == T_COMMA) { advance(); continue; }
                    break;
                }
                expect(T_RPAREN, ")");
                skip_seps();
                Node *b = new_node(N_BLOCK);
                while (cur()->type != T_EOF && !is_kw("case") && !is_kw("end")) {
                    node_list_add(&b->children, parse_stmt());
                    skip_seps();
                }
                node_list_add(&n->cases, cond);
                node_list_add(&n->blocks, b);
            }
        } else break;
    }
    expect_kw("end");
    if (is_kw("select")) advance();
    return n;
}

static Node *parse_stmt(void) {
    skip_seps();
    if (is_kw("if")) return parse_if();
    if (is_kw("do")) return parse_do();
    if (is_kw("select")) return parse_select();
    if (is_kw("read")) return parse_read();
    if (is_kw("write")) return parse_write();
    if (is_kw("print")) return parse_print();
    if (is_kw("stop")) return parse_stop();
    if (is_kw("exit") || is_kw("cycle") || is_kw("continue")) {
        Node *n = new_node(N_STOP);
        n->ival = 0;
        n->op = is_kw("exit") ? 1 : 0;
        advance();
        return n;
    }

    if (cur()->type != T_IDENT)
        p_error("statement inesperado '%s' (linha %d)", tok_name(cur()->type), cur()->line);

    char *name = cur()->text;
    advance();
    if (cur()->type == T_EQUALS) {
        advance();
        Node *n = new_node(N_ASSIGN);
        Node *v = new_node(N_VAR);
        v->name = xstrdup(name);
        n->lhs = v;
        n->rhs = parse_expr();
        return n;
    }
    if (cur()->type == T_LPAREN) {
        Node *n = new_node(N_CALL);
        n->name = xstrdup(name);
        advance();
        if (cur()->type != T_RPAREN) {
            while (1) {
                node_list_add(&n->children, parse_expr());
                if (cur()->type == T_COMMA) { advance(); continue; }
                break;
            }
        }
        expect(T_RPAREN, ")");
        return n;
    }
    p_error("statement não suportado (linha %d)", cur()->line);
    return NULL;
}

Node *parse_program(void) {
    if (setjmp(jb) != 0) return NULL;
    skip_seps();
    Node *prog = new_node(N_PROGRAM);
    if (is_kw("program")) {
        advance();
        if (cur()->type == T_IDENT) { prog->name = xstrdup(cur()->text); advance(); }
        skip_seps();
    }
    while (cur()->type != T_EOF) {
        if (is_kw("implicit")) {
            advance();
            while (!at_stmt_end()) advance();
            skip_seps();
            continue;
        }
        if (is_type_kw()) {
            parse_decl(&prog->children);
        } else if (is_kw("end")) {
            advance();
            if (is_kw("program")) advance();
            if (cur()->type == T_IDENT) advance();
            break;
        } else {
            node_list_add(&prog->children, parse_stmt());
        }
        skip_seps();
    }
    return prog;
}

void parser_init(TokenList *tl) {
    TL = tl;
    pos = 0;
    had_error = 0;
}

int parser_had_error(void) { return had_error; }
const char *parser_error(void) { return errbuf; }

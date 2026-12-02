#ifndef AST_H
#define AST_H

typedef enum {
    N_PROGRAM,
    N_BLOCK,
    N_DECL,
    N_ASSIGN,
    N_IF,
    N_DO,
    N_SELECT,
    N_READ,
    N_WRITE,
    N_STOP,
    N_INT,
    N_REAL,
    N_STRING,
    N_VAR,
    N_BINARY,
    N_UNARY,
    N_CALL,
    N_TRUE,
    N_FALSE
} NodeKind;

typedef enum {
    TY_INT,
    TY_REAL,
    TY_DOUBLE,
    TY_CHAR,
    TY_BOOL,
    TY_STRING
} VarType;

typedef struct Node Node;

typedef struct {
    Node **items;
    int count;
    int cap;
} NodeList;

struct Node {
    NodeKind kind;
    VarType type;
    Node *lhs;
    Node *rhs;
    int op;
    Node *cond;
    Node *decl_init;
    int is_param;
    Node *do_var, *do_start, *do_end, *do_step;
    int has_do_step;
    int has_default;
    Node *default_block;
    char *name;
    char *sval;
    double dval;
    long ival;
    int char_len;
    int write_fmt;
    char *format_str;
    NodeList children;
    NodeList cases;
    NodeList blocks;
};

Node *new_node(NodeKind k);
void node_list_add(NodeList *l, Node *n);
char *xstrdup(const char *s);
Node *ast_root;

#endif

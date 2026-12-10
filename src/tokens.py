from enum import Enum

TokenType = Enum("TokenType", (
    "EOF IDENT INT REAL STRING PLUS MINUS STAR STARSTAR SLASH LPAREN RPAREN "
    "COMMA COLON DCOLON EQUALS EQ NE LT LE GT GE AND OR NOT TRUE FALSE SEMI NEWLINE"
))
T = TokenType

NodeKind = Enum("NodeKind", (
    "PROGRAM BLOCK DECL ASSIGN INDEX IF DO SELECT READ WRITE STOP EXIT CYCLE "
    "RETURN NOOP CALLSTMT INT REAL STRING VAR CALL BINARY UNARY TRUE FALSE"
))
NK = NodeKind

VarType = Enum("VarType", "INT REAL DOUBLE CHAR BOOL STRING")
VT = VarType

DIGIT = set("0123456789")

_TOKEN_TEXT = {
    T.EOF: "EOF", T.IDENT: "IDENT", T.INT: "INT", T.REAL: "REAL", T.STRING: "STRING",
    T.PLUS: "+", T.MINUS: "-", T.STAR: "*", T.STARSTAR: "**", T.SLASH: "/",
    T.LPAREN: "(", T.RPAREN: ")", T.COMMA: ",", T.COLON: ":", T.DCOLON: "::",
    T.EQUALS: "=", T.EQ: "==", T.NE: "/=", T.LT: "<", T.LE: "<=", T.GT: ">", T.GE: ">=",
    T.AND: ".and.", T.OR: ".or.", T.NOT: ".not.", T.TRUE: ".true.", T.FALSE: ".false.",
    T.SEMI: ";", T.NEWLINE: "NEWLINE",
}


def tok_name(t):
    return _TOKEN_TEXT.get(t, "?")


import os
import re
import string
import sys
from dataclasses import dataclass
from enum import Enum
from typing import Optional

# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------

TokenType = Enum("TokenType", (
    "EOF IDENT INT REAL STRING PLUS MINUS STAR STARSTAR SLASH LPAREN RPAREN "
    "COMMA COLON DCOLON EQUALS EQ NE LT LE GT GE AND OR NOT TRUE FALSE SEMI NEWLINE"
))
T = TokenType

NodeKind = Enum("NodeKind", (
    "PROGRAM BLOCK DECL ASSIGN IF DO SELECT READ WRITE STOP "
    "INT REAL STRING VAR BINARY UNARY CALL TRUE FALSE"
))
NK = NodeKind

VarType = Enum("VarType", "INT REAL DOUBLE CHAR BOOL STRING")
VT = VarType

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


# ---------------------------------------------------------------------------
# Lexer
# ---------------------------------------------------------------------------

@dataclass
class Token:
    type: TokenType
    text: Optional[str] = None
    dval: float = 0.0
    ival: int = 0
    line: int = 0
    col: int = 0


ALPHA = set(string.ascii_letters)
DIGIT = set(string.digits)
IDENT_START = ALPHA | {"_"}
IDENT_CHAR = IDENT_START | DIGIT

DOT_OPS = {
    ".eq.": T.EQ, ".ne.": T.NE, ".lt.": T.LT, ".le.": T.LE, ".gt.": T.GT, ".ge.": T.GE,
    ".and.": T.AND, ".or.": T.OR, ".not.": T.NOT, ".true.": T.TRUE, ".false.": T.FALSE,
    ".eqv.": T.EQ, ".neqv.": T.NE,
}

SINGLE = {
    "+": T.PLUS, "-": T.MINUS, "(": T.LPAREN, ")": T.RPAREN, ",": T.COMMA, ";": T.SEMI,
}


def _real_value(txt):
    """Converte literal real Fortran (aceita expoente D) para float."""
    m = re.match(r"\d*\.?\d*(?:[eEdD][+-]?\d+)?", txt)
    return float(m.group(0).replace("d", "e").replace("D", "e"))


def lex(src):
    toks = []
    i, line, col = 0, 1, 1
    n = len(src)

    while i < n:
        c = src[i]

        if c == "\n":
            toks.append(Token(T.NEWLINE, None, 0.0, 0, line, col))
            i += 1
            line += 1
            col = 1
            continue

        if c in " \t\r":
            i += 1
            col += 1
            continue

        if c == "!":  # comentario
            while i < n and src[i] != "\n":
                i += 1
                col += 1
            continue

        if c in "'\"":  # string (aspas duplicadas escapam a aspa)
            quote = c
            start = i
            i += 1
            col += 1
            startcol = col - 1
            while i < n:
                if src[i] == quote:
                    if i + 1 < n and src[i + 1] == quote:
                        i += 2
                        col += 2
                        continue
                    break
                if src[i] == "\n":
                    line += 1
                    col = 1
                    i += 1
                    continue
                i += 1
                col += 1
            content = src[start + 1:i].replace(quote * 2, quote)
            toks.append(Token(T.STRING, content, 0.0, 0, line, startcol))
            if i < n and src[i] == quote:
                i += 1
                col += 1
            continue

        if c in DIGIT or (c == "." and i + 1 < n and src[i + 1] in DIGIT):
            start, startcol = i, col
            is_real = False
            if c == ".":
                is_real = True
                i += 1
                col += 1
                while i < n and src[i] in DIGIT:
                    i += 1
                    col += 1
            else:
                while i < n and src[i] in DIGIT:
                    i += 1
                    col += 1
                if i < n and src[i] == ".":
                    is_real = True
                    i += 1
                    col += 1
                    while i < n and src[i] in DIGIT:
                        i += 1
                        col += 1
            if i < n and src[i] in "eEdD":
                save, savecol = i, col
                i += 1
                col += 1
                if i < n and src[i] in "+-":
                    i += 1
                    col += 1
                if i < n and src[i] in DIGIT:
                    is_real = True
                    while i < n and src[i] in DIGIT:
                        i += 1
                        col += 1
                else:
                    i, col = save, savecol
            if i < n and src[i] == "_":  # sufixo de tipo (ex.: 1.0_dp)
                while i < n and src[i] in IDENT_CHAR:
                    i += 1
                    col += 1
            txt = src[start:i]
            if is_real:
                toks.append(Token(T.REAL, txt, _real_value(txt), 0, line, startcol))
            else:
                ival = int(re.match(r"\d+", txt).group(0))
                toks.append(Token(T.INT, txt, 0.0, ival, line, startcol))
            continue

        if c in IDENT_START:
            start, startcol = i, col
            while i < n and src[i] in IDENT_CHAR:
                i += 1
                col += 1
            toks.append(Token(T.IDENT, src[start:i].lower(), 0.0, 0, line, startcol))
            continue

        if c == ".":  # operadores .and. .or. ... ou erro
            start, startcol = i, col
            while i < n and (src[i] in ALPHA or src[i] == "."):
                i += 1
                col += 1
            txt = src[start:i].lower()
            ty = DOT_OPS.get(txt)
            if ty is None:
                toks.append(Token(T.EOF, None, 0.0, 0, line, startcol))
                i, col = start + 1, startcol + 1
            else:
                toks.append(Token(ty, txt, 0.0, 0, line, startcol))
            continue

        startcol = col
        if c == "*":
            if i + 1 < n and src[i + 1] == "*":
                ty = T.STARSTAR
                i += 1
                col += 1
            else:
                ty = T.STAR
        elif c == "/":
            if i + 1 < n and src[i + 1] == "=":
                ty = T.NE
                i += 1
                col += 1
            else:
                ty = T.SLASH
        elif c == "&":  # continuacao de linha
            i += 1
            col += 1
            while i < n and src[i] in " \t":
                i += 1
                col += 1
            if i < n and src[i] == "!":
                while i < n and src[i] != "\n":
                    i += 1
                    col += 1
            if i < n and src[i] == "\n":
                i += 1
                line += 1
                col = 1
            continue
        elif c == ":":
            if i + 1 < n and src[i + 1] == ":":
                ty = T.DCOLON
                i += 1
                col += 1
            else:
                ty = T.COLON
        elif c == "=":
            if i + 1 < n and src[i + 1] == "=":
                ty = T.EQ
                i += 1
                col += 1
            else:
                ty = T.EQUALS
        elif c == "<":
            if i + 1 < n and src[i + 1] == "=":
                ty = T.LE
                i += 1
                col += 1
            else:
                ty = T.LT
        elif c == ">":
            if i + 1 < n and src[i + 1] == "=":
                ty = T.GE
                i += 1
                col += 1
            else:
                ty = T.GT
        elif c in SINGLE:
            ty = SINGLE[c]
        else:  # caractere desconhecido: ignora
            i += 1
            col += 1
            continue
        i += 1
        col += 1
        toks.append(Token(ty, None, 0.0, 0, line, startcol))

    toks.append(Token(T.EOF, None, 0.0, 0, line, col))
    return toks


# ---------------------------------------------------------------------------
# AST
# ---------------------------------------------------------------------------

class Node:
    def __init__(self, kind):
        self.kind = kind
        self.type = VT.REAL
        self.lhs = None
        self.rhs = None
        self.op = 0
        self.cond = None
        self.decl_init = None
        self.is_param = False
        self.do_var = None
        self.do_start = None
        self.do_end = None
        self.do_step = None
        self.has_do_step = False
        self.has_default = False
        self.default_block = None
        self.name = None
        self.sval = None
        self.dval = 0.0
        self.ival = 0
        self.char_len = 0
        self.write_fmt = False
        self.format_str = None
        self.children = []   # lista de Node
        self.cases = []      # condicoes (IF / SELECT)
        self.blocks = []     # blocos correspondentes as condicoes


def _bin(op, lhs, rhs, ty=None):
    n = Node(NK.BINARY)
    n.op = op
    n.lhs = lhs
    n.rhs = rhs
    if ty is not None:
        n.type = ty
    return n


# ---------------------------------------------------------------------------
# Tabela de simbolos
# ---------------------------------------------------------------------------

@dataclass
class Sym:
    name: str
    type: VarType
    char_len: int = 0
    is_array: bool = False
    is_param: bool = False


_symbols = {}


def sym_lookup(name):
    return _symbols.get(name)


def sym_add(name, ty, char_len=0):
    s = Sym(name, ty, char_len)
    _symbols[name] = s
    return s


# ---------------------------------------------------------------------------
# Parser (descendente recursivo)
# ---------------------------------------------------------------------------

class ParseError(Exception):
    pass


class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0

    # --- utilitarios -------------------------------------------------------

    def cur(self):
        return self.toks[self.pos]

    def advance(self):
        if self.pos < len(self.toks) - 1:
            self.pos += 1

    def is_kw(self, s):
        t = self.cur()
        return t.type is T.IDENT and t.text == s

    def _desc(self):
        t = self.cur()
        return t.text if t.type is T.IDENT else tok_name(t.type)

    def error(self, msg):
        raise ParseError(msg)

    def match(self, t):
        if self.cur().type is t:
            self.advance()
            return True
        return False

    def expect(self, t, what):
        if self.cur().type is not t:
            self.error(f"esperado '{what}' (linha {self.cur().line}), encontrado '{self._desc()}'")
        self.advance()

    def expect_kw(self, kw):
        if not self.is_kw(kw):
            self.error(f"esperado '{kw}' (linha {self.cur().line}), encontrado '{self._desc()}'")
        self.advance()

    def skip_seps(self):
        while self.cur().type in (T.NEWLINE, T.SEMI):
            self.advance()

    def is_type_kw(self):
        return any(self.is_kw(k) for k in ("integer", "real", "double", "character", "logical"))

    def at_stmt_end(self):
        return self.cur().type in (T.NEWLINE, T.SEMI, T.EOF)

    def skip_parens(self):
        d = 1
        self.advance()
        while d > 0 and self.cur().type is not T.EOF:
            if self.cur().type is T.LPAREN:
                d += 1
            if self.cur().type is T.RPAREN:
                d -= 1
            self.advance()

    # --- declaracoes ------------------------------------------------------

    def parse_decl(self, out):
        char_len = 0
        if self.is_kw("integer"):
            ty = VT.INT
            self.advance()
        elif self.is_kw("real"):
            ty = VT.REAL
            self.advance()
        elif self.is_kw("double"):
            self.advance()
            self.expect_kw("precision")
            ty = VT.DOUBLE
        elif self.is_kw("logical"):
            ty = VT.BOOL
            self.advance()
        elif self.is_kw("character"):
            ty = VT.CHAR
            self.advance()
            if self.cur().type is T.STAR:
                self.advance()
                if self.cur().type is T.INT:
                    char_len = self.cur().ival
                    self.advance()
            elif self.cur().type is T.LPAREN:
                self.advance()
                if self.is_kw("len"):
                    self.advance()
                    self.expect(T.EQUALS, "=")
                if self.cur().type is T.INT:
                    char_len = self.cur().ival
                    self.advance()
                elif self.cur().type is T.STAR:
                    self.advance()
                    if self.cur().type is T.INT:
                        char_len = self.cur().ival
                        self.advance()
                self.expect(T.RPAREN, ")")
        else:
            self.error(f"tipo de declaração desconhecido (linha {self.cur().line})")

        is_param = False
        while True:
            while self.cur().type is T.COMMA:
                self.advance()
            if self.is_kw("parameter"):
                is_param = True
                self.advance()
            elif any(self.is_kw(k) for k in
                     ("dimension", "allocatable", "save", "intent", "external", "optional")):
                self.advance()
                if any(self.is_kw(k) for k in ("in", "out", "inout")):
                    self.advance()
                if self.cur().type is T.LPAREN:
                    self.skip_parens()
            else:
                break

        self.match(T.DCOLON)

        while True:
            if self.cur().type is not T.IDENT:
                self.error(f"esperado nome de variável (linha {self.cur().line})")
            name = self.cur().text
            self.advance()
            c_len = char_len
            if ty is VT.CHAR and self.cur().type is T.STAR:
                self.advance()
                if self.cur().type is T.INT:
                    c_len = self.cur().ival
                    self.advance()
            if self.cur().type is T.LPAREN:  # dimensao: ainda nao tratada
                self.skip_parens()
            if sym_lookup(name) is None:
                sym_add(name, ty, c_len)

            decl = Node(NK.DECL)
            decl.type = ty
            decl.is_param = is_param
            decl.char_len = c_len
            decl.name = name
            if is_param and self.cur().type is T.EQUALS:
                self.advance()
                decl.decl_init = self.expr()
            out.append(decl)

            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break

    # --- expressoes -------------------------------------------------------

    def primary(self):
        t = self.cur()
        if t.type is T.INT:
            n = Node(NK.INT)
            n.type = VT.INT
            n.ival = t.ival
            self.advance()
            return n
        if t.type is T.REAL:
            n = Node(NK.REAL)
            n.type = VT.REAL
            n.dval = t.dval
            self.advance()
            return n
        if t.type is T.STRING:
            n = Node(NK.STRING)
            n.type = VT.STRING
            n.sval = t.text
            self.advance()
            return n
        if t.type is T.TRUE:
            self.advance()
            n = Node(NK.TRUE)
            n.type = VT.BOOL
            return n
        if t.type is T.FALSE:
            self.advance()
            n = Node(NK.FALSE)
            n.type = VT.BOOL
            return n
        if t.type is T.LPAREN:
            self.advance()
            e = self.expr()
            self.expect(T.RPAREN, ")")
            return e
        if t.type is T.IDENT:
            name = t.text
            self.advance()
            if self.cur().type is T.LPAREN:
                call = Node(NK.CALL)
                call.name = name
                self.advance()
                if self.cur().type is not T.RPAREN:
                    while True:
                        call.children.append(self.expr())
                        if self.cur().type is T.COMMA:
                            self.advance()
                            continue
                        break
                self.expect(T.RPAREN, ")")
                return call
            n = Node(NK.VAR)
            n.name = name
            return n
        self.error(f"expressão inesperada '{self._desc()}' (linha {t.line})")

    def power(self):
        lhs = self.primary()
        if self.cur().type is T.STARSTAR:
            self.advance()
            n = Node(NK.BINARY)
            n.op = T.STARSTAR
            n.lhs = lhs
            n.rhs = self.unary()
            return n
        return lhs

    def unary(self):
        if self.cur().type in (T.MINUS, T.PLUS):
            op = self.cur().type
            self.advance()
            n = Node(NK.UNARY)
            n.op = op
            n.lhs = self.unary()
            return n
        if self.cur().type is T.NOT:
            self.advance()
            n = Node(NK.UNARY)
            n.op = T.NOT
            n.lhs = self.unary()
            return n
        return self.power()

    def term(self):
        lhs = self.unary()
        while self.cur().type in (T.STAR, T.SLASH):
            op = self.cur().type
            self.advance()
            lhs = _bin(op, lhs, self.unary())
        return lhs

    def additive(self):
        lhs = self.term()
        while self.cur().type in (T.PLUS, T.MINUS):
            op = self.cur().type
            self.advance()
            lhs = _bin(op, lhs, self.term())
        return lhs

    def relational(self):
        lhs = self.additive()
        if self.cur().type in (T.EQ, T.NE, T.LT, T.LE, T.GT, T.GE):
            op = self.cur().type
            self.advance()
            lhs = _bin(op, lhs, self.additive(), VT.BOOL)
        return lhs

    def not_(self):
        if self.cur().type is T.NOT:
            self.advance()
            n = Node(NK.UNARY)
            n.op = T.NOT
            n.type = VT.BOOL
            n.lhs = self.not_()
            return n
        return self.relational()

    def and_(self):
        lhs = self.not_()
        while self.cur().type is T.AND:
            self.advance()
            lhs = _bin(T.AND, lhs, self.not_(), VT.BOOL)
        return lhs

    def expr(self):
        lhs = self.and_()
        while self.cur().type is T.OR:
            self.advance()
            lhs = _bin(T.OR, lhs, self.and_(), VT.BOOL)
        return lhs

    # --- comandos de E/S --------------------------------------------------

    def read_stmt(self):
        self.advance()  # read
        self.expect(T.LPAREN, "(")
        if self.cur().type in (T.STAR, T.INT):
            self.advance()
        else:
            self.error(f"unidade de READ não suportada (linha {self.cur().line})")
        self.expect(T.COMMA, ",")
        if self.cur().type in (T.STAR, T.INT):
            self.advance()
        else:
            self.error(f"formato de READ não suportado (linha {self.cur().line})")
        self.expect(T.RPAREN, ")")

        n = Node(NK.READ)
        while not self.at_stmt_end():
            if self.cur().type is not T.IDENT:
                self.error(f"esperado variável em READ (linha {self.cur().line})")
            v = Node(NK.VAR)
            v.name = self.cur().text
            self.advance()
            n.children.append(v)
            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break
        return n

    def write_stmt(self):
        self.advance()  # write
        self.expect(T.LPAREN, "(")
        if self.cur().type in (T.STAR, T.INT):
            self.advance()
        else:
            self.error(f"unidade de WRITE não suportada (linha {self.cur().line})")
        self.expect(T.COMMA, ",")

        n = Node(NK.WRITE)
        if self.cur().type is T.STRING:
            n.write_fmt = True
            n.format_str = self.cur().text
            self.advance()
        elif self.cur().type in (T.STAR, T.INT):
            self.advance()
        else:
            self.error(f"formato de WRITE não suportado (linha {self.cur().line})")
        self.expect(T.RPAREN, ")")

        while not self.at_stmt_end():
            n.children.append(self.expr())
            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break
        return n

    def print_stmt(self):
        self.advance()  # print
        n = Node(NK.WRITE)
        if self.cur().type is T.STAR:
            self.advance()
        elif self.cur().type is T.STRING:
            n.write_fmt = True
            n.format_str = self.cur().text
            self.advance()
        elif self.cur().type is T.INT:
            self.advance()
        else:
            self.error(f"formato de PRINT não suportado (linha {self.cur().line})")

        if self.cur().type is T.COMMA:
            self.advance()
        while not self.at_stmt_end():
            n.children.append(self.expr())
            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break
        return n

    def stop_stmt(self):
        self.advance()  # stop
        n = Node(NK.STOP)
        if self.cur().type is T.INT:
            n.ival = self.cur().ival
            self.advance()
        elif self.cur().type is T.STRING:
            n.sval = self.cur().text
            self.advance()
        return n

    # --- blocos e controle ------------------------------------------------

    def block_until_else_end(self):
        block = Node(NK.BLOCK)
        self.skip_seps()
        while self.cur().type is not T.EOF:
            if self.is_kw("else") or self.is_kw("end"):
                break
            block.children.append(self.stmt())
            self.skip_seps()
        return block

    def block_until_end(self):
        block = Node(NK.BLOCK)
        self.skip_seps()
        while self.cur().type is not T.EOF and not self.is_kw("end"):
            block.children.append(self.stmt())
            self.skip_seps()
        return block

    def if_stmt(self):
        self.advance()  # if
        self.expect(T.LPAREN, "(")
        cond = self.expr()
        self.expect(T.RPAREN, ")")

        n = Node(NK.IF)
        n.cond = cond

        if not self.is_kw("then"):  # IF de linha unica
            b = Node(NK.BLOCK)
            b.children.append(self.stmt())
            n.cases.append(cond)
            n.blocks.append(b)
            return n

        self.advance()  # then
        n.cases.append(cond)
        n.blocks.append(self.block_until_else_end())

        while self.is_kw("else"):
            self.advance()
            if self.is_kw("if") or self.is_kw("elseif"):
                self.advance()
                self.expect(T.LPAREN, "(")
                c = self.expr()
                self.expect(T.RPAREN, ")")
                self.expect_kw("then")
                n.cases.append(c)
                n.blocks.append(self.block_until_else_end())
            else:
                n.has_default = True
                n.default_block = self.block_until_end()
                break

        self.expect_kw("end")
        if self.is_kw("if"):
            self.advance()
        return n

    def do_stmt(self):
        self.advance()  # do
        n = Node(NK.DO)
        if self.is_kw("while"):
            self.advance()
            self.expect(T.LPAREN, "(")
            n.cond = self.expr()
            self.expect(T.RPAREN, ")")
        else:
            if self.cur().type is not T.IDENT:
                self.error(f"esperado variável de DO (linha {self.cur().line})")
            v = Node(NK.VAR)
            v.name = self.cur().text
            self.advance()
            n.do_var = v
            self.expect(T.EQUALS, "=")
            n.do_start = self.expr()
            self.expect(T.COMMA, ",")
            n.do_end = self.expr()
            if self.cur().type is T.COMMA:
                self.advance()
                n.do_step = self.expr()
                n.has_do_step = True

        self.skip_seps()
        body = Node(NK.BLOCK)
        while self.cur().type is not T.EOF and not self.is_kw("end"):
            body.children.append(self.stmt())
            self.skip_seps()
        n.children.append(body)
        self.expect_kw("end")
        if self.is_kw("do"):
            self.advance()
        return n

    def case_selector(self, sel):
        if self.cur().type is T.COLON:  # case (:hi)
            self.advance()
            hi = self.expr()
            return _bin(T.LE, sel, hi, VT.BOOL)
        lo = self.expr()
        if self.cur().type is T.COLON:
            self.advance()
            if self.cur().type in (T.COMMA, T.RPAREN):  # case (lo:)
                return _bin(T.GE, sel, lo, VT.BOOL)
            hi = self.expr()
            return _bin(T.AND, _bin(T.GE, sel, lo, VT.BOOL),
                        _bin(T.LE, sel, hi, VT.BOOL), VT.BOOL)
        return _bin(T.EQ, sel, lo, VT.BOOL)

    def select_stmt(self):
        self.advance()  # select
        self.expect_kw("case")
        self.expect(T.LPAREN, "(")
        sel = self.expr()
        self.expect(T.RPAREN, ")")

        n = Node(NK.SELECT)
        n.cond = sel
        self.skip_seps()

        while self.cur().type is not T.EOF and not self.is_kw("end"):
            if not self.is_kw("case"):
                break
            self.advance()
            if self.is_kw("default"):
                self.advance()
                self.skip_seps()
                b = Node(NK.BLOCK)
                while self.cur().type is not T.EOF and not self.is_kw("case") and not self.is_kw("end"):
                    b.children.append(self.stmt())
                    self.skip_seps()
                n.has_default = True
                n.default_block = b
            else:
                self.expect(T.LPAREN, "(")
                cond = None
                while True:
                    c = self.case_selector(sel)
                    cond = c if cond is None else _bin(T.OR, cond, c, VT.BOOL)
                    if self.cur().type is T.COMMA:
                        self.advance()
                        continue
                    break
                self.expect(T.RPAREN, ")")
                self.skip_seps()
                b = Node(NK.BLOCK)
                while self.cur().type is not T.EOF and not self.is_kw("case") and not self.is_kw("end"):
                    b.children.append(self.stmt())
                    self.skip_seps()
                n.cases.append(cond)
                n.blocks.append(b)

        self.expect_kw("end")
        if self.is_kw("select"):
            self.advance()
        return n

    # --- comandos -----------------------------------------------------------

    def stmt(self):
        self.skip_seps()
        if self.is_kw("if"):
            return self.if_stmt()
        if self.is_kw("do"):
            return self.do_stmt()
        if self.is_kw("select"):
            return self.select_stmt()
        if self.is_kw("read"):
            return self.read_stmt()
        if self.is_kw("write"):
            return self.write_stmt()
        if self.is_kw("print"):
            return self.print_stmt()
        if self.is_kw("stop"):
            return self.stop_stmt()
        if self.is_kw("exit") or self.is_kw("cycle") or self.is_kw("continue"):
            n = Node(NK.STOP)
            n.ival = 0
            # op: 1 = break (exit), 2 = continue (cycle), 3 = nada (continue do Fortran)
            if self.is_kw("exit"):
                n.op = 1
            elif self.is_kw("cycle"):
                n.op = 2
            else:
                n.op = 3
            self.advance()
            return n

        if self.cur().type is not T.IDENT:
            self.error(f"statement inesperado '{tok_name(self.cur().type)}' (linha {self.cur().line})")

        name = self.cur().text
        self.advance()
        if self.cur().type is T.EQUALS:
            self.advance()
            n = Node(NK.ASSIGN)
            v = Node(NK.VAR)
            v.name = name
            n.lhs = v
            n.rhs = self.expr()
            return n
        if self.cur().type is T.LPAREN:
            n = Node(NK.CALL)
            n.name = name
            self.advance()
            if self.cur().type is not T.RPAREN:
                while True:
                    n.children.append(self.expr())
                    if self.cur().type is T.COMMA:
                        self.advance()
                        continue
                    break
            self.expect(T.RPAREN, ")")
            return n
        self.error(f"statement não suportado (linha {self.cur().line})")

    def program(self):
        self.skip_seps()
        prog = Node(NK.PROGRAM)
        if self.is_kw("program"):
            self.advance()
            if self.cur().type is T.IDENT:
                prog.name = self.cur().text
                self.advance()
            self.skip_seps()

        while self.cur().type is not T.EOF:
            if self.is_kw("implicit"):
                self.advance()
                while not self.at_stmt_end():
                    self.advance()
                self.skip_seps()
                continue
            if self.is_type_kw():
                self.parse_decl(prog.children)
            elif self.is_kw("end"):
                self.advance()
                if self.is_kw("program"):
                    self.advance()
                if self.cur().type is T.IDENT:
                    self.advance()
                break
            else:
                prog.children.append(self.stmt())
            self.skip_seps()
        return prog


# ---------------------------------------------------------------------------
# Gerador de C
# ---------------------------------------------------------------------------

def indent(b, n):
    b.append("    " * n)


def type_c(t):
    if t is VT.INT or t is VT.BOOL:
        return "int"
    if t is VT.CHAR or t is VT.STRING:
        return "char"
    return "double"  # REAL e DOUBLE


def fmt_out(t):
    if t is VT.INT or t is VT.BOOL:
        return "%d"
    if t is VT.CHAR or t is VT.STRING:
        return "%s"
    return "%f"


def fmt_scan(t):
    if t is VT.INT or t is VT.BOOL:
        return "%d"
    if t is VT.CHAR or t is VT.STRING:
        return "%s"
    return "%lf"


CMP_OPS = (T.EQ, T.NE, T.LT, T.LE, T.GT, T.GE, T.AND, T.OR)
C_OPS = {
    T.PLUS: " + ", T.MINUS: " - ", T.STAR: " * ", T.SLASH: " / ",
    T.EQ: " == ", T.NE: " != ", T.LT: " < ", T.LE: " <= ", T.GT: " > ", T.GE: " >= ",
    T.AND: " && ", T.OR: " || ",
}


def expr_type(n):
    if n is None:
        return VT.REAL
    k = n.kind
    if k is NK.INT:
        return VT.INT
    if k is NK.REAL:
        return VT.REAL
    if k is NK.STRING:
        return VT.STRING
    if k in (NK.TRUE, NK.FALSE):
        return VT.BOOL
    if k is NK.VAR:
        s = sym_lookup(n.name)
        return s.type if s else VT.REAL
    if k is NK.UNARY:
        return VT.BOOL if n.op == T.NOT else expr_type(n.lhs)
    if k is NK.BINARY:
        if n.op in CMP_OPS:
            return VT.BOOL
        a = expr_type(n.lhs)
        b = expr_type(n.rhs)
        if a in (VT.REAL, VT.DOUBLE) or b in (VT.REAL, VT.DOUBLE):
            return VT.REAL
        return VT.INT
    if k is NK.CALL:
        if n.name in ("int", "nint", "aint", "len"):
            return VT.INT
        if n.name == "mod":
            a = expr_type(n.children[0]) if n.children else VT.REAL
            return VT.INT if a is VT.INT else VT.REAL
        return VT.REAL
    return VT.REAL


def c_double(d):
    s = "%.16g" % d
    if not any(ch in ".eEnN" for ch in s):
        s += ".0"
    return s


def c_string(s):
    """Literal C de string usado como argumento (nao e string de formato)."""
    out = []
    for ch in s:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def escape_format(s):
    """Escapa texto que vai dentro de printf("...")."""
    out = []
    for ch in s:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
    return "".join(out)


def emit_args(args, b):
    for i, a in enumerate(args):
        if i > 0:
            b.append(", ")
        emit_expr(a, b)


MATH_FUNCS = {
    "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh",
    "tanh", "exp", "log", "log10", "ceiling", "floor", "pow",
}


def emit_call(n, b):
    f = n.name
    if f in MATH_FUNCS:
        if f == "log10":
            b.append("log10")
        elif f == "ceiling":
            b.append("ceil")
        else:
            b.append(f)
        b.append("(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f == "abs":
        t = expr_type(n.children[0]) if n.children else VT.REAL
        b.append("abs(" if t is VT.INT else "fabs(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f in ("min", "max"):
        b.append("fmin(" if f == "min" else "fmax(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f == "mod":
        t = expr_type(n.children[0]) if n.children else VT.REAL
        if t is VT.INT:
            b.append("(")
            emit_expr(n.children[0], b)
            b.append(" % ")
            emit_expr(n.children[1], b)
            b.append(")")
        else:
            b.append("fmod(")
            emit_args(n.children, b)
            b.append(")")
        return
    if f == "int":
        b.append("(int)(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f in ("real", "dble"):
        b.append("(double)(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f == "nint":
        b.append("(int)lround(")
        emit_args(n.children, b)
        b.append(")")
        return
    if f == "aint":
        b.append("trunc(")
        emit_args(n.children, b)
        b.append(")")
        return
    b.append(f)
    b.append("(")
    emit_args(n.children, b)
    b.append(")")


def emit_expr(n, b):
    k = n.kind
    if k is NK.INT:
        b.append(str(n.ival))
    elif k is NK.REAL:
        b.append(c_double(n.dval))
    elif k is NK.STRING:
        b.append(c_string(n.sval))
    elif k is NK.TRUE:
        b.append("1")
    elif k is NK.FALSE:
        b.append("0")
    elif k is NK.VAR:
        b.append(n.name)
    elif k is NK.UNARY:
        if n.op == T.NOT:
            b.append("!(")
        elif n.op == T.MINUS:
            b.append("-")
        else:
            b.append("+")
        emit_expr(n.lhs, b)
        if n.op == T.NOT:
            b.append(")")
    elif k is NK.BINARY:
        if n.op == T.STARSTAR:
            b.append("pow(")
            emit_expr(n.lhs, b)
            b.append(", ")
            emit_expr(n.rhs, b)
            b.append(")")
        else:
            b.append("(")
            emit_expr(n.lhs, b)
            b.append(C_OPS.get(n.op, " ? "))
            emit_expr(n.rhs, b)
            b.append(")")
    elif k is NK.CALL:
        emit_call(n, b)
    else:
        b.append("0")


def emit_declaration(n, b, ind):
    indent(b, ind)
    if n.type is VT.CHAR and n.char_len > 0:
        b.append(f"char {n.name}[{n.char_len + 1}];\n")
    elif n.is_param and n.decl_init is not None:
        b.append(f"const {type_c(n.type)} {n.name} = ")
        emit_expr(n.decl_init, b)
        b.append(";\n")
    else:
        b.append(f"{type_c(n.type)} {n.name};\n")


def emit_block(block, b, ind):
    b.append("{\n")
    for c in block.children:
        emit_stmt(c, b, ind + 1)
    indent(b, ind)
    b.append("}\n")


def emit_if(n, b, ind):
    # IF e SELECT CASE geram a mesma cadeia if / else if / else
    for i, cond in enumerate(n.cases):
        indent(b, ind)
        b.append("if (" if i == 0 else "else if (")
        emit_expr(cond, b)
        b.append(") ")
        emit_block(n.blocks[i], b, ind)
    if n.has_default:
        indent(b, ind)
        b.append("else ")
        emit_block(n.default_block, b, ind)


def _digits(f, i, n):
    v = 0
    while i < n and f[i] in DIGIT:
        v = v * 10 + int(f[i])
        i += 1
    return v, i


def emit_desc(f, i, n):
    """Processa um descritor de formato Fortran a partir de f[i].

    Retorna (novo_i, pedaco_de_formato_C, consome_argumento).
    """
    d = f[i].upper()
    i += 1
    if d == "I":
        w, i = _digits(f, i, n)
        if i < n and f[i] == ".":
            i += 1
            _, i = _digits(f, i, n)
        return i, f"%{w or ''}d", True
    if d == "F":
        w, i = _digits(f, i, n)
        p = 0
        if i < n and f[i] == ".":
            i += 1
            p, i = _digits(f, i, n)
        return i, f"%{w or ''}.{p}f", True
    if d in "ED":
        w, i = _digits(f, i, n)
        p = 0
        if i < n and f[i] == ".":
            i += 1
            p, i = _digits(f, i, n)
        if i < n and f[i] in "EeDd":
            i += 1
        return i, f"%{w or ''}.{p}E", True
    if d == "A":
        _, i = _digits(f, i, n)
        return i, "%s", True
    if d == "L":
        _, i = _digits(f, i, n)
        return i, "%d", True
    if d == "G":
        while i < n and (f[i] in DIGIT or f[i] == "."):
            i += 1
        return i, "%g", True
    if d == "X":
        return i, " ", False
    # descritor desconhecido: consome o restante do token
    while i < n and (f[i].isalnum() or f[i] in ".+-"):
        i += 1
    return i, "", False


def emit_format_write(n, b, ind):
    f = n.format_str
    length = len(f)
    i = 0
    if i < length and f[i] == "(":
        i += 1
    if length > 0 and f[length - 1] == ")":
        length -= 1

    fmt = []
    args = []
    item = 0

    while i < length:
        c = f[i]
        if c.isspace() or c == ",":
            i += 1
            continue
        if c in "'\"":  # texto literal dentro do formato
            q = c
            i += 1
            while i < length and f[i] != q:
                ch = f[i]
                if ch == "\\":
                    fmt.append("\\\\")
                    i += 1
                    continue
                if ch == '"':
                    fmt.append('\\"')
                elif ch == "%":
                    fmt.append("%%")
                else:
                    fmt.append(ch)
                i += 1
            if i < length and f[i] == q:
                i += 1
            continue
        if c == "/":  # nova linha
            fmt.append("\\n")
            i += 1
            continue
        if c == ":":
            i += 1
            continue
        if c in DIGIT:
            rep, i = _digits(f, i, length)
            if i < length and f[i] == "P":
                i += 1
                continue
            if i < length and f[i] in "Xx":
                i += 1
                fmt.append(" " * rep)
                continue
            r = 0
            while r < rep and i < length:
                i, piece, takes = emit_desc(f, i, length)
                fmt.append(piece)
                if takes and item < len(n.children):
                    args.append(n.children[item])
                    item += 1
                r += 1
            continue

        i, piece, takes = emit_desc(f, i, length)
        fmt.append(piece)
        if takes and item < len(n.children):
            args.append(n.children[item])
            item += 1

    fmt.append("\\n")
    indent(b, ind)
    b.append('printf("')
    b.append("".join(fmt))
    b.append('"')
    for a in args:
        b.append(", ")
        emit_expr(a, b)
    b.append(");\n")


def emit_stmt(n, b, ind):
    k = n.kind
    if k is NK.DECL:
        emit_declaration(n, b, ind)
    elif k is NK.ASSIGN:
        s = sym_lookup(n.lhs.name)
        indent(b, ind)
        if s is not None and s.type is VT.CHAR:
            b.append("strcpy(")
            emit_expr(n.lhs, b)
            b.append(", ")
            emit_expr(n.rhs, b)
            b.append(");\n")
        else:
            emit_expr(n.lhs, b)
            b.append(" = ")
            emit_expr(n.rhs, b)
            b.append(";\n")
    elif k is NK.READ:
        indent(b, ind)
        b.append('scanf("')
        b.append(" ".join(fmt_scan(expr_type(c)) for c in n.children))
        b.append('"')
        for c in n.children:
            b.append(", &")
            emit_expr(c, b)
        b.append(");\n")
    elif k is NK.WRITE:
        if n.write_fmt:
            emit_format_write(n, b, ind)
        else:
            indent(b, ind)
            parts = []
            for i, it in enumerate(n.children):
                if i > 0:
                    parts.append(" ")
                if it.kind is NK.STRING:
                    parts.append(escape_format(it.sval))
                else:
                    parts.append(fmt_out(expr_type(it)))
            b.append('printf("' + "".join(parts) + '\\n"')
            for it in n.children:
                if it.kind is not NK.STRING:
                    b.append(", ")
                    emit_expr(it, b)
            b.append(");\n")
    elif k is NK.IF:
        emit_if(n, b, ind)
    elif k is NK.DO:
        indent(b, ind)
        if n.cond is not None:
            b.append("while (")
            emit_expr(n.cond, b)
            b.append(") ")
            emit_block(n.children[0], b, ind)
        else:
            b.append("for (")
            emit_expr(n.do_var, b)
            b.append(" = ")
            emit_expr(n.do_start, b)
            b.append("; ")
            emit_expr(n.do_var, b)
            b.append(" <= ")
            emit_expr(n.do_end, b)
            b.append("; ")
            emit_expr(n.do_var, b)
            b.append(" += ")
            if n.has_do_step:
                emit_expr(n.do_step, b)
            else:
                b.append("1")
            b.append(") ")
            emit_block(n.children[0], b, ind)
    elif k is NK.SELECT:
        emit_if(n, b, ind)
    elif k is NK.STOP:
        if n.op == 1:
            indent(b, ind)
            b.append("break;\n")
            return
        if n.op == 2:
            indent(b, ind)
            b.append("continue;\n")
            return
        if n.op == 3:
            return
        if n.sval is not None:
            indent(b, ind)
            b.append('printf("%s\\n", ')
            b.append(c_string(n.sval))
            b.append(");\n")
        indent(b, ind)
        b.append(f"return {n.ival};\n")
    elif k is NK.CALL:
        indent(b, ind)
        emit_call(n, b)
        b.append(";\n")


def generate_c(root):
    b = [
        "#include <stdio.h>\n",
        "#include <stdlib.h>\n",
        "#include <string.h>\n",
        "#include <math.h>\n\n",
        "int main(void) {\n",
    ]
    any_decl = False
    for c in root.children:
        if c.kind is NK.DECL:
            emit_declaration(c, b, 1)
            any_decl = True
    if any_decl:
        b.append("\n")
    for c in root.children:
        if c.kind is not NK.DECL:
            emit_stmt(c, b, 1)
    b.append("    return 0;\n")
    b.append("}\n")
    return "".join(b)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main(argv):
    if len(argv) < 2:
        print("uso: fortc.py <arquivo.f90> [saida.c]", file=sys.stderr)
        return 1

    src_path = argv[1]
    try:
        with open(src_path, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
    except OSError:
        print(f"erro: nao foi possivel abrir '{src_path}'", file=sys.stderr)
        return 1

    toks = lex(src)
    try:
        prog = Parser(toks).program()
    except ParseError as e:
        print(f"erro de parsing: {e}", file=sys.stderr)
        return 1

    code = generate_c(prog)

    out = argv[2] if len(argv) >= 3 else os.path.splitext(src_path)[0] + ".c"
    try:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(code)
    except OSError:
        print(f"erro: nao foi possivel escrever '{out}'", file=sys.stderr)
        return 1

    print(f"ok: {src_path} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

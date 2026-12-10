"""fortc - transpilador de um subconjunto de Fortran 90 (formato livre) para C99.

Sem dependencias externas e sem geradores de parser (flex/bison). Analisador
lexico manual + analisador sintatico descendente recursivo + gerador de C.
"""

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
    "PROGRAM BLOCK DECL ASSIGN INDEX IF DO SELECT READ WRITE STOP EXIT CYCLE "
    "RETURN NOOP CALLSTMT INT REAL STRING VAR CALL BINARY UNARY TRUE FALSE"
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

class LexError(Exception):
    pass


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

# Palavras compostas com 'end' que o lexer desmembra em (end + palavra).
END_COMPOUND = {
    "enddo", "endif", "endselect", "endprogram", "endfunction",
    "endsubroutine", "endmodule", "endtype",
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
            if i >= n or src[i] != quote:
                raise LexError(f"string sem fechamento (linha {line})")
            content = src[start + 1:i].replace(quote * 2, quote)
            toks.append(Token(T.STRING, content, 0.0, 0, line, startcol))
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
            word = src[start:i].lower()
            if word in END_COMPOUND:
                toks.append(Token(T.IDENT, "end", 0.0, 0, line, startcol))
                toks.append(Token(T.IDENT, word[3:], 0.0, 0, line, startcol + 3))
            else:
                toks.append(Token(T.IDENT, word, 0.0, 0, line, startcol))
            continue

        if c == ".":  # operadores .and. .or. ... ou erro
            start, startcol = i, col
            while i < n and (src[i] in ALPHA or src[i] == "."):
                i += 1
                col += 1
            txt = src[start:i].lower()
            ty = DOT_OPS.get(txt)
            if ty is None:
                raise LexError(f"operador '{txt}' desconhecido (linha {line})")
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
        else:  # caractere desconhecido
            raise LexError(f"caractere inesperado '{c}' (linha {line})")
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
        self.is_array = False
        self.lo = None          # limite inferior (Node ou None = 1)
        self.hi = None          # limite superior (Node ou None = assumido)
        self.write_fmt = False
        self.format_str = None
        self.line = 0
        self.children = []      # lista de Node
        self.cases = []         # condicoes (IF / SELECT)
        self.blocks = []        # blocos correspondentes as condicoes
        self.args = []          # argumentos de chamada
        self.arg_kws = []       # palavra-chave (nome) de cada argumento ou None
        self.subs = []          # indices de um acesso a elemento de array


def _bin(op, lhs, rhs, ty=None):
    n = Node(NK.BINARY)
    n.op = op
    n.lhs = lhs
    n.rhs = rhs
    if ty is not None:
        n.type = ty
    return n


# ---------------------------------------------------------------------------
# Tabela de simbolos (uma por unidade de programa)
# ---------------------------------------------------------------------------

@dataclass
class Sym:
    name: str
    type: VarType
    char_len: int = 0
    lo: object = None          # Node | None
    hi: object = None          # Node | None
    is_array: bool = False
    is_param: bool = False
    is_dummy: bool = False
    is_result: bool = False
    init: object = None        # Node | None
    declared: bool = True


@dataclass
class Unit:
    name: str
    kind: str                 # "function" | "subroutine"
    result: str               # nome da variavel de retorno (funcao)
    params: list              # nomes dos parametros
    syms: dict                # escopo local
    body: list                # declaracoes + comandos
    line: int = 0


@dataclass
class Program:
    main_syms: dict
    main_body: list
    units: list


# ---------------------------------------------------------------------------
# Parser (descendente recursivo)
# ---------------------------------------------------------------------------

class ParseError(Exception):
    pass


def implicit_type(name):
    """Tipagem implicita do Fortran: i..n -> INTEGER, demais -> REAL."""
    return VT.INT if name and name[0] in "ijklmn" else VT.REAL


class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0
        self.scope = {}
        self.units = []
        self.allow_whole_array = False

    # --- utilitarios -------------------------------------------------------

    def cur(self):
        return self.toks[self.pos]

    def _peek(self, k):
        j = self.pos + k
        return self.toks[j] if j < len(self.toks) else self.toks[-1]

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

    def _lookup(self, name):
        return self.scope.get(name)

    # --- unidades ----------------------------------------------------------

    def _at_unit_header(self):
        """Verdadeiro se a linha atual abre uma function/subroutine."""
        k = self.pos
        depth = 0
        while k < len(self.toks):
            t = self.toks[k]
            if t.type in (T.NEWLINE, T.SEMI, T.EOF):
                return False
            if t.type in (T.EQUALS, T.DCOLON):
                return False
            if t.type is T.LPAREN:
                depth += 1
            if t.type is T.RPAREN:
                depth -= 1
            if t.type is T.IDENT and depth == 0 and t.text in ("function", "subroutine"):
                return True
            k += 1
        return False

    def _is_type_spec_start(self):
        return self.is_kw("integer") or self.is_kw("real") or self.is_kw("double") \
            or self.is_kw("character") or self.is_kw("logical")

    def parse_type_spec(self):
        """Le um especificador de tipo; retorna (VarType, char_len)."""
        if self.is_kw("integer"):
            self.advance()
            return VT.INT, 0
        if self.is_kw("real"):
            self.advance()
            return VT.REAL, 0
        if self.is_kw("double"):
            self.advance()
            self.expect_kw("precision")
            return VT.DOUBLE, 0
        if self.is_kw("logical"):
            self.advance()
            return VT.BOOL, 0
        if self.is_kw("character"):
            self.advance()
            char_len = 0
            if self.cur().type is T.STAR:
                self.advance()
                if self.cur().type is T.INT:
                    char_len = self.cur().ival
                    self.advance()
                elif self.cur().type is T.LPAREN:
                    self.advance()
                    if self.cur().type is T.INT:
                        char_len = self.cur().ival
                        self.advance()
                    self.expect(T.RPAREN, ")")
                else:
                    char_len = -1  # len=* (comprimento assumido)
            elif self.cur().type is T.LPAREN:
                self.advance()
                if self.is_kw("len"):
                    self.advance()
                    self.expect(T.EQUALS, "=")
                if self.cur().type is T.STAR:
                    self.advance()
                    char_len = -1
                elif self.cur().type is T.INT:
                    char_len = self.cur().ival
                    self.advance()
                self.expect(T.RPAREN, ")")
            return VT.CHAR, char_len
        self.error(f"tipo de declaração desconhecido (linha {self.cur().line})")

    def parse_unit(self):
        parent = self.scope
        self.scope = {}
        self.skip_seps()

        while self.is_kw("recursive") or self.is_kw("pure") or self.is_kw("elemental"):
            self.advance()

        type_spec = None
        char_len = 0
        if self._is_type_spec_start():
            type_spec, char_len = self.parse_type_spec()

        if self.is_kw("function"):
            kind = "function"
        elif self.is_kw("subroutine"):
            kind = "subroutine"
        else:
            self.error(f"esperado 'function' ou 'subroutine' (linha {self.cur().line})")
        self.advance()

        if kind == "subroutine" and type_spec is not None:
            self.error(f"sub-rotina não pode ter tipo de retorno (linha {self.cur().line})")
        if kind == "function" and type_spec is VT.CHAR:
            self.error(f"função com retorno CHARACTER não suportada (linha {self.cur().line})")

        if self.cur().type is not T.IDENT:
            self.error(f"esperado nome da unidade (linha {self.cur().line})")
        uname = self.cur().text
        self.advance()

        params = []
        if self.cur().type is T.LPAREN:
            self.advance()
            if self.cur().type is not T.RPAREN:
                while True:
                    if self.cur().type is not T.IDENT:
                        self.error(f"esperado parâmetro (linha {self.cur().line})")
                    params.append(self.cur().text)
                    self.advance()
                    if self.cur().type is T.COMMA:
                        self.advance()
                        continue
                    break
            self.expect(T.RPAREN, ")")

        self.skip_seps()

        result_name = uname
        if kind == "function" and self.is_kw("result"):
            self.advance()
            self.expect(T.LPAREN, "(")
            if self.cur().type is not T.IDENT:
                self.error("esperado nome em result(...)")
            result_name = self.cur().text
            self.advance()
            self.expect(T.RPAREN, ")")
            self.skip_seps()

        unit = Unit(name=uname, kind=kind, result=result_name, params=params,
                    syms=self.scope, body=[], line=self.cur().line)

        if kind == "function":
            self.scope[result_name] = Sym(result_name,
                                          type_spec if type_spec else VT.REAL,
                                          char_len=char_len, is_result=True,
                                          declared=type_spec is not None)
        for p in params:
            if p in self.scope:
                self.error(f"parâmetro '{p}' duplicado (linha {self.cur().line})")
            self.scope[p] = Sym(p, implicit_type(p), is_dummy=True, declared=False)

        self._parse_unit_body(unit.body)
        self.units.append(unit)
        self.scope = parent

    def _parse_unit_body(self, stmts):
        self.skip_seps()
        while True:
            self.skip_seps()
            if self.cur().type is T.EOF:
                break
            if self.is_kw("end"):
                self.advance()
                if self.is_kw("function") or self.is_kw("subroutine"):
                    self.advance()
                if self.cur().type is T.IDENT:
                    self.advance()
                break
            if self.is_kw("contains"):
                self.error(f"'contains' aninhado não suportado (linha {self.cur().line})")
            if self.is_kw("implicit"):
                self._parse_implicit()
                continue
            if self._is_type_spec_start():
                self.parse_decl(stmts)
            else:
                stmts.append(self.stmt())
            self.skip_seps()

    def _parse_implicit(self):
        self.advance()  # implicit
        if self.is_kw("none"):
            self.advance()
            return
        while not self.at_stmt_end():
            self.advance()

    def program(self):
        self.skip_seps()
        if self.is_kw("program"):
            self.advance()
            if self.cur().type is T.IDENT:
                self.advance()
            self.skip_seps()

        main_syms = {}
        self.scope = main_syms
        main_body = []

        while True:
            self.skip_seps()
            if self.cur().type is T.EOF:
                break
            if self.is_kw("contains"):
                self.advance()
                while self.cur().type is not T.EOF and not self.is_kw("end"):
                    self.parse_unit()
                    self.skip_seps()
                break
            if self.is_kw("end"):
                break
            if self._at_unit_header():
                self.parse_unit()
                continue
            if self.is_kw("implicit"):
                self._parse_implicit()
                continue
            if self._is_type_spec_start():
                self.parse_decl(main_body)
            else:
                main_body.append(self.stmt())
            self.skip_seps()

        if self.is_kw("end"):
            self.advance()
            if self.is_kw("program"):
                self.advance()
            if self.cur().type is T.IDENT:
                self.advance()

        return Program(main_syms, main_body, self.units)

    # --- declaracoes ------------------------------------------------------

    def _parse_dim(self):
        """Le '(d)' de dimensao. Retorna (lo, hi); lo=None significa 1."""
        self.advance()  # (
        lo = hi = None
        if self.cur().type is T.COLON:
            self.advance()  # (:hi)
            hi = self.expr()
        elif self.cur().type is T.STAR:
            self.advance()  # (*)
        else:
            first = self.expr()
            if self.cur().type is T.COLON:
                self.advance()
                if self.cur().type in (T.COMMA, T.RPAREN):
                    lo = first
                else:
                    lo = first
                    hi = self.expr()
            else:
                hi = first
        if self.cur().type is T.COMMA:
            self.error(f"arrays multidimensionais não suportados (apenas 1D) (linha {self.cur().line})")
        self.expect(T.RPAREN, ")")
        return lo, hi

    def parse_decl(self, out):
        ty, char_len = self.parse_type_spec()

        is_param = False
        dim_attr = None
        while True:
            while self.cur().type is T.COMMA:
                self.advance()
            if self.is_kw("parameter"):
                is_param = True
                self.advance()
            elif self.is_kw("dimension"):
                self.advance()
                if self.cur().type is not T.LPAREN:
                    self.error(f"esperado '(' depois de dimension (linha {self.cur().line})")
                dim_attr = self._parse_dim()
            elif any(self.is_kw(k) for k in
                     ("allocatable", "save", "intent", "external", "optional",
                      "target", "pointer")):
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
                else:
                    c_len = -1

            lo = hi = None
            if self.cur().type is T.LPAREN:
                lo, hi = self._parse_dim()
            elif dim_attr is not None:
                lo, hi = dim_attr

            init = None
            if self.cur().type is T.EQUALS:
                self.advance()
                if lo is not None or hi is not None:
                    self.error(f"inicialização de array não suportada (linha {self.cur().line})")
                init = self.expr()

            if is_param and init is None:
                self.error(f"PARAMETER '{name}' sem valor (linha {self.cur().line})")

            sym = self._lookup(name)
            if sym is None:
                sym = Sym(name, ty, char_len=c_len, lo=lo, hi=hi,
                          is_array=(lo is not None or hi is not None),
                          is_param=is_param, init=init, declared=True)
                self.scope[name] = sym
            elif sym.is_dummy or sym.is_result:
                sym.type = ty
                sym.char_len = c_len
                sym.lo = lo
                sym.hi = hi
                sym.is_array = (lo is not None or hi is not None)
                sym.is_param = is_param
                sym.init = init
                sym.declared = True
            else:
                self.error(f"variável '{name}' declarada duas vezes (linha {self.cur().line})")

            decl = Node(NK.DECL)
            decl.name = name
            decl.type = ty
            decl.is_param = is_param
            decl.char_len = c_len
            decl.is_array = (lo is not None or hi is not None)
            decl.lo = lo
            decl.hi = hi
            decl.decl_init = init
            out.append(decl)

            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break

    # --- expressoes -------------------------------------------------------

    def _parse_index(self, name, sym):
        self.advance()  # (
        n = Node(NK.INDEX)
        n.name = name
        while True:
            n.subs.append(self.expr())
            if self.cur().type is T.COMMA:
                self.advance()
                continue
            break
        self.expect(T.RPAREN, ")")
        if len(n.subs) > 1:
            self.error(f"arrays multidimensionais não suportados (linha {self.cur().line})")
        return n

    def _call_arg(self):
        old = self.allow_whole_array
        self.allow_whole_array = True
        e = self.expr()
        self.allow_whole_array = old
        return e

    def _parse_call_tail(self, name):
        n = Node(NK.CALL)
        n.name = name
        self.advance()  # (
        if self.cur().type is not T.RPAREN:
            while True:
                kw = None
                if self.cur().type is T.IDENT and self._peek(1).type is T.EQUALS:
                    kw = self.cur().text
                    self.advance()
                    self.advance()
                e = self._call_arg()
                n.args.append(e)
                n.arg_kws.append(kw)
                if self.cur().type is T.COMMA:
                    self.advance()
                    continue
                break
        self.expect(T.RPAREN, ")")
        return n

    def primary(self):
        t = self.cur()
        if t.type is T.INT:
            n = Node(NK.INT)
            n.type = VT.INT
            n.ival = t.ival
            n.line = t.line
            self.advance()
            return n
        if t.type is T.REAL:
            n = Node(NK.REAL)
            n.type = VT.REAL
            n.dval = t.dval
            n.line = t.line
            self.advance()
            return n
        if t.type is T.STRING:
            n = Node(NK.STRING)
            n.type = VT.STRING
            n.sval = t.text
            n.line = t.line
            self.advance()
            return n
        if t.type is T.TRUE:
            self.advance()
            n = Node(NK.TRUE)
            n.type = VT.BOOL
            n.line = t.line
            return n
        if t.type is T.FALSE:
            self.advance()
            n = Node(NK.FALSE)
            n.type = VT.BOOL
            n.line = t.line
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
                sym = self._lookup(name)
                if sym is not None and sym.is_array:
                    return self._parse_index(name, sym)
                return self._parse_call_tail(name)
            sym = self._lookup(name)
            if sym is None:
                self.error(f"variável '{name}' não declarada (linha {t.line})")
            if sym.is_array:
                if self.allow_whole_array:
                    n = Node(NK.VAR)
                    n.name = name
                    n.line = t.line
                    return n
                self.error(f"array '{name}' usado sem índice (linha {t.line})")
            n = Node(NK.VAR)
            n.name = name
            n.line = t.line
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
            name = self.cur().text
            self.advance()
            if self.cur().type is T.LPAREN:
                sym = self._lookup(name)
                if sym is None or not sym.is_array:
                    self.error(f"'{name}' não é um array (linha {self.cur().line})")
                v = self._parse_index(name, sym)
            else:
                if self._lookup(name) is None:
                    self.error(f"variável '{name}' não declarada (linha {self.cur().line})")
                v = Node(NK.VAR)
                v.name = name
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
        elif self.at_stmt_end():
            n.cond = Node(NK.TRUE)
            n.cond.type = VT.BOOL
        else:
            if self.cur().type is not T.IDENT:
                self.error(f"esperado variável de DO (linha {self.cur().line})")
            vname = self.cur().text
            if self._lookup(vname) is None:
                self.error(f"variável '{vname}' não declarada (linha {self.cur().line})")
            v = Node(NK.VAR)
            v.name = vname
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

    def call_stmt(self):
        self.advance()  # call
        if self.cur().type is not T.IDENT:
            self.error(f"esperado nome de sub-rotina após 'call' (linha {self.cur().line})")
        name = self.cur().text
        self.advance()
        n = Node(NK.CALLSTMT)
        n.name = name
        n.line = self.cur().line
        if self.cur().type is T.LPAREN:
            self.advance()
            if self.cur().type is not T.RPAREN:
                while True:
                    kw = None
                    if self.cur().type is T.IDENT and self._peek(1).type is T.EQUALS:
                        kw = self.cur().text
                        self.advance()
                        self.advance()
                    e = self._call_arg()
                    n.args.append(e)
                    n.arg_kws.append(kw)
                    if self.cur().type is T.COMMA:
                        self.advance()
                        continue
                    break
            self.expect(T.RPAREN, ")")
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
        if self.is_kw("exit"):
            self.advance()
            return Node(NK.EXIT)
        if self.is_kw("cycle"):
            self.advance()
            return Node(NK.CYCLE)
        if self.is_kw("return"):
            self.advance()
            return Node(NK.RETURN)
        if self.is_kw("continue"):
            self.advance()
            return Node(NK.NOOP)
        if self.is_kw("call"):
            return self.call_stmt()

        if self.cur().type is not T.IDENT:
            self.error(f"statement inesperado '{tok_name(self.cur().type)}' (linha {self.cur().line})")

        name = self.cur().text
        self.advance()

        if self.cur().type is T.EQUALS:
            self.advance()
            sym = self._lookup(name)
            if sym is None:
                self.error(f"variável '{name}' não declarada (linha {self.cur().line})")
            if sym.is_array:
                self.error(f"atribuição a array inteiro não suportada (linha {self.cur().line})")
            n = Node(NK.ASSIGN)
            v = Node(NK.VAR)
            v.name = name
            n.lhs = v
            n.rhs = self.expr()
            return n

        if self.cur().type is T.LPAREN:
            sym = self._lookup(name)
            if sym is not None and sym.is_array:
                lhs = self._parse_index(name, sym)
                if self.cur().type is not T.EQUALS:
                    self.error(f"esperado '=' após índice de array (linha {self.cur().line})")
                self.advance()
                n = Node(NK.ASSIGN)
                n.lhs = lhs
                n.rhs = self.expr()
                return n
            self.error(f"chamada de procedimento sem 'call' (linha {self.cur().line})")

        self.error(f"statement não suportado (linha {self.cur().line})")


# ---------------------------------------------------------------------------
# Gerador de C
# ---------------------------------------------------------------------------

class CodeError(Exception):
    pass


C_KEYWORDS = {
    "auto", "break", "case", "char", "const", "continue", "default", "do", "double",
    "else", "enum", "extern", "float", "for", "goto", "if", "inline", "int", "long",
    "register", "restrict", "return", "short", "signed", "sizeof", "static", "struct",
    "switch", "typedef", "union", "unsigned", "void", "volatile", "while",
}

LIBC = {
    "printf", "scanf", "exit", "strcpy", "strlen", "abs", "fabs", "sqrt", "sin", "cos",
    "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh", "exp", "log", "log10",
    "ceil", "floor", "fmin", "fmax", "fmod", "pow", "trunc", "lround", "main",
}

RESERVED = C_KEYWORDS | LIBC


def cname(name):
    return name + "_f" if name in RESERVED else name


_units = {}
_current_unit = None
_current_scope = None


def type_c(t):
    if t in (VT.INT, VT.BOOL):
        return "int"
    if t in (VT.CHAR, VT.STRING):
        return "char"
    return "double"  # REAL e DOUBLE


def fmt_out(t):
    if t in (VT.INT, VT.BOOL):
        return "%d"
    if t in (VT.CHAR, VT.STRING):
        return "%s"
    return "%f"


def fmt_scan(t):
    if t in (VT.INT, VT.BOOL):
        return "%d"
    if t in (VT.CHAR, VT.STRING):
        return "%s"
    return "%lf"


CMP_OPS = (T.EQ, T.NE, T.LT, T.LE, T.GT, T.GE, T.AND, T.OR)
C_OPS = {
    T.PLUS: " + ", T.MINUS: " - ", T.STAR: " * ", T.SLASH: " / ",
    T.EQ: " == ", T.NE: " != ", T.LT: " < ", T.LE: " <= ", T.GT: " > ", T.GE: " >= ",
    T.AND: " && ", T.OR: " || ",
}

MATH_FUNCS = {
    "sqrt", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh",
    "tanh", "exp", "log", "log10", "ceiling", "floor", "pow",
}


def c_double(d):
    s = "%.16g" % d
    if not any(ch in ".eEnN" for ch in s):
        s += ".0"
    return s


def c_string(s):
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
        sym = _current_scope.get(n.name)
        return sym.type if sym else VT.REAL
    if k is NK.INDEX:
        sym = _current_scope.get(n.name)
        return sym.type if sym else VT.REAL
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
        unit = _units.get(n.name)
        if unit is not None:
            if unit.kind != "function":
                raise CodeError(f"'{n.name}' é uma sub-rotina, não uma função")
            rsym = unit.syms.get(unit.result)
            return rsym.type if rsym else VT.REAL
        if n.name in ("int", "nint", "aint", "len", "size"):
            return VT.INT
        if n.name == "mod":
            a = expr_type(n.args[0]) if n.args else VT.REAL
            return VT.INT if a is VT.INT else VT.REAL
        if n.name in ("min", "max"):
            if n.args and all(expr_type(a) is VT.INT for a in n.args):
                return VT.INT
            return VT.REAL
        return VT.REAL
    return VT.REAL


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
        emit_var(n.name, b)
    elif k is NK.INDEX:
        emit_index(n, b)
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
            if expr_type(n.lhs) is VT.INT and expr_type(n.rhs) is VT.INT:
                b.append("fc_ipow(")
                emit_expr(n.lhs, b)
                b.append(", ")
                emit_expr(n.rhs, b)
                b.append(")")
            else:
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


def emit_var(name, b):
    sym = _current_scope.get(name)
    if sym is None:
        raise CodeError(f"variável '{name}' não declarada")
    if sym.is_result:
        b.append(cname(_current_unit.name) + "_ret")
    elif sym.is_dummy and not sym.is_array and sym.type not in (VT.CHAR, VT.STRING):
        b.append("(*")
        b.append(cname(name))
        b.append(")")
    else:
        b.append(cname(name))


def emit_index(n, b):
    sym = _current_scope.get(n.name)
    if sym is None or not sym.is_array:
        raise CodeError(f"'{n.name}' não é um array")
    name = cname(n.name)
    b.append(name)
    b.append("[")
    idx = n.subs[0]
    lo = sym.lo
    hi = sym.hi
    if hi is not None:
        b.append("fc_idx(")
        emit_expr(idx, b)
        b.append(", ")
        if lo is not None:
            emit_expr(lo, b)
        else:
            b.append("1")
        b.append(", ")
        emit_expr(hi, b)
        b.append(", ")
        b.append(c_string(name))
        b.append(")")
        b.append(" - ")
        if lo is not None:
            b.append("(")
            emit_expr(lo, b)
            b.append(")")
        else:
            b.append("1")
    else:
        if lo is not None:
            b.append("(")
            emit_expr(idx, b)
            b.append(" - (")
            emit_expr(lo, b)
            b.append("))")
        else:
            b.append("(")
            emit_expr(idx, b)
            b.append(" - 1)")
    b.append("]")


def emit_array_size(sym, b):
    if sym.hi is None:
        raise CodeError("tamanho de array assumido é desconhecido")
    if sym.lo is None:
        emit_expr(sym.hi, b)
    else:
        b.append("(")
        emit_expr(sym.hi, b)
        b.append(" - (")
        emit_expr(sym.lo, b)
        b.append(") + 1)")


def emit_args(args, b):
    for i, a in enumerate(args):
        if i > 0:
            b.append(", ")
        emit_expr(a, b)


def emit_minmax(f, args, b):
    ints = all(expr_type(a) is VT.INT for a in args)
    fn = ("fc_imin" if ints else "fmin") if f == "min" else ("fc_imax" if ints else "fmax")
    for _ in range(len(args) - 1):
        b.append(fn)
        b.append("(")
    emit_expr(args[0], b)
    for a in args[1:]:
        b.append(", ")
        emit_expr(a, b)
        b.append(")")


def emit_actual_arg(unit, param, arg, b):
    sym = unit.syms.get(param)
    if sym is None:
        raise CodeError(f"parâmetro '{param}' de '{unit.name}' não declarado")
    is_array = sym.is_array
    is_char = sym.type in (VT.CHAR, VT.STRING)
    if is_array or is_char:
        if arg.kind is NK.VAR:
            b.append(cname(arg.name))
            return
        if arg.kind is NK.INDEX:
            b.append("&(")
            emit_index(arg, b)
            b.append(")")
            return
        if arg.kind is NK.STRING:
            b.append(c_string(arg.sval))
            return
        raise CodeError("argumento deve ser um array ou variável")
    # escalar passado por referencia
    if arg.kind is NK.VAR:
        b.append("&")
        b.append(cname(arg.name))
        return
    if arg.kind is NK.INDEX:
        b.append("&(")
        emit_index(arg, b)
        b.append(")")
        return
    b.append("&(")
    b.append(type_c(sym.type))
    b.append("){")
    emit_expr(arg, b)
    b.append("}")


def emit_user_call(unit, args, arg_kws, b):
    formal = unit.params
    matched = [None] * len(formal)
    any_named = False
    for i, a in enumerate(args):
        kw = arg_kws[i]
        if kw is not None:
            any_named = True
            if kw not in formal:
                raise CodeError(f"argumento nomeado '{kw}' desconhecido em '{unit.name}'")
            j = formal.index(kw)
            if matched[j] is not None:
                raise CodeError(f"argumento '{kw}' duplicado em '{unit.name}'")
            matched[j] = a
        else:
            if any_named:
                raise CodeError("argumento posicional após argumento nomeado")
            if i >= len(formal):
                raise CodeError(f"muitos argumentos para '{unit.name}'")
            matched[i] = a
    for j in range(len(formal)):
        if matched[j] is None:
            raise CodeError(f"argumento '{formal[j]}' ausente na chamada de '{unit.name}'")
    b.append(cname(unit.name))
    b.append("(")
    for j in range(len(formal)):
        if j > 0:
            b.append(", ")
        emit_actual_arg(unit, formal[j], matched[j], b)
    b.append(")")


def emit_call(n, b):
    unit = _units.get(n.name)
    if unit is not None:
        emit_user_call(unit, n.args, n.arg_kws, b)
        return

    f = n.name
    if any(kw is not None for kw in n.arg_kws):
        raise CodeError(f"argumentos nomeados não suportados na intrínseca '{f}'")
    args = n.args

    if f == "size":
        if len(args) != 1:
            raise CodeError("size() espera 1 argumento")
        arg = args[0]
        if arg.kind is not NK.VAR:
            raise CodeError("size() espera o nome de um array")
        sym = _current_scope.get(arg.name)
        if sym is None or not sym.is_array:
            raise CodeError(f"'{arg.name}' não é um array")
        emit_array_size(sym, b)
        return
    if f in MATH_FUNCS:
        if f == "log10":
            b.append("log10")
        elif f == "ceiling":
            b.append("ceil")
        else:
            b.append(f)
        b.append("(")
        emit_args(args, b)
        b.append(")")
        return
    if f == "abs":
        t = expr_type(args[0]) if args else VT.REAL
        b.append("abs(" if t is VT.INT else "fabs(")
        emit_args(args, b)
        b.append(")")
        return
    if f in ("min", "max"):
        if not args:
            raise CodeError(f"{f}() espera argumentos")
        emit_minmax(f, args, b)
        return
    if f == "mod":
        t = expr_type(args[0]) if args else VT.REAL
        if t is VT.INT:
            b.append("(")
            emit_expr(args[0], b)
            b.append(" % ")
            emit_expr(args[1], b)
            b.append(")")
        else:
            b.append("fmod(")
            emit_args(args, b)
            b.append(")")
        return
    if f == "int":
        b.append("(int)(")
        emit_args(args, b)
        b.append(")")
        return
    if f in ("real", "dble"):
        b.append("(double)(")
        emit_args(args, b)
        b.append(")")
        return
    if f == "nint":
        b.append("(int)lround(")
        emit_args(args, b)
        b.append(")")
        return
    if f == "aint":
        b.append("trunc(")
        emit_args(args, b)
        b.append(")")
        return
    if f == "len":
        b.append("(int)strlen(")
        emit_args(args, b)
        b.append(")")
        return
    raise CodeError(f"procedimento '{f}' não definido")


def emit_declaration(n, sym, b, ind):
    indent(b, ind)
    if n.type in (VT.CHAR, VT.STRING):
        if n.is_array:
            raise CodeError("arrays de CHARACTER não suportados")
        if sym is not None and sym.is_dummy and n.char_len <= 0:
            b.append(f"char *{cname(n.name)};\n")
        else:
            size = n.char_len + 1 if n.char_len > 0 else 2
            b.append(f"char {cname(n.name)}[{size}];\n")
        return
    if n.is_array:
        if sym is not None and sym.is_dummy:
            b.append(f"{type_c(n.type)} *{cname(n.name)};\n")
        else:
            b.append(f"{type_c(n.type)} {cname(n.name)}[")
            emit_array_size(sym, b)
            b.append("];\n")
        return
    if n.is_param and n.decl_init is not None:
        b.append(f"const {type_c(n.type)} {cname(n.name)} = ")
        emit_expr(n.decl_init, b)
        b.append(";\n")
    elif n.decl_init is not None:
        b.append(f"{type_c(n.type)} {cname(n.name)} = ")
        emit_expr(n.decl_init, b)
        b.append(";\n")
    else:
        b.append(f"{type_c(n.type)} {cname(n.name)};\n")


def indent(b, n):
    b.append("    " * n)


def emit_block(block, b, ind):
    b.append("{\n")
    for c in block.children:
        emit_stmt(c, b, ind + 1)
    indent(b, ind)
    b.append("}\n")


def emit_if(n, b, ind):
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


def emit_read_target(c, b):
    if c.kind is NK.VAR:
        sym = _current_scope.get(c.name)
        if sym is not None and sym.type in (VT.CHAR, VT.STRING):
            b.append(cname(c.name))
        else:
            b.append("&")
            emit_var(c.name, b)
    elif c.kind is NK.INDEX:
        b.append("&")
        emit_index(c, b)


def _digits(f, i, n):
    v = 0
    while i < n and f[i] in DIGIT:
        v = v * 10 + int(f[i])
        i += 1
    return v, i


def emit_desc(f, i, n):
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
        if c in "'\"":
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
        if c == "/":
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
        sym = _current_scope.get(n.name)
        emit_declaration(n, sym, b, ind)
    elif k is NK.ASSIGN:
        indent(b, ind)
        if n.lhs.kind is NK.VAR:
            sym = _current_scope.get(n.lhs.name)
            if sym is not None and sym.type in (VT.CHAR, VT.STRING):
                b.append("strcpy(")
                emit_expr(n.lhs, b)
                b.append(", ")
                emit_expr(n.rhs, b)
                b.append(");\n")
                return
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
            b.append(", ")
            emit_read_target(c, b)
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
        if n.sval is not None:
            indent(b, ind)
            b.append('printf("%s\\n", ')
            b.append(c_string(n.sval))
            b.append(");\n")
        indent(b, ind)
        b.append(f"exit({n.ival});\n")
    elif k is NK.EXIT:
        indent(b, ind)
        b.append("break;\n")
    elif k is NK.CYCLE:
        indent(b, ind)
        b.append("continue;\n")
    elif k is NK.RETURN:
        indent(b, ind)
        if _current_unit is None:
            b.append("return 0;\n")
        elif _current_unit.kind == "function":
            b.append("return ")
            b.append(cname(_current_unit.name))
            b.append("_ret;\n")
        else:
            b.append("return;\n")
    elif k is NK.CALLSTMT:
        unit = _units.get(n.name)
        if unit is None:
            raise CodeError(f"sub-rotina '{n.name}' não definida")
        if unit.kind != "subroutine":
            raise CodeError(f"'{n.name}' é uma função, não pode ser chamada com 'call'")
        indent(b, ind)
        emit_user_call(unit, n.args, n.arg_kws, b)
        b.append(";\n")
    elif k is NK.NOOP:
        pass


def emit_body(stmts, syms, b, ind, unit):
    any_decl = False
    for s in stmts:
        if s.kind is NK.DECL:
            any_decl = True
            sym = syms.get(s.name)
            if sym is not None and sym.is_dummy:
                continue
            if unit is not None and unit.kind == "function" and s.name == unit.result:
                continue
            emit_declaration(s, sym, b, ind)
    if any_decl:
        b.append("\n")
    for s in stmts:
        if s.kind is not NK.DECL:
            emit_stmt(s, b, ind)


def _param_signature(unit):
    sig = []
    for p in unit.params:
        sym = unit.syms.get(p)
        if sym is None:
            raise CodeError(f"parâmetro '{p}' de '{unit.name}' não declarado")
        if sym.is_array:
            sig.append(f"{type_c(sym.type)} *{cname(p)}")
        elif sym.type in (VT.CHAR, VT.STRING):
            sig.append(f"char *{cname(p)}")
        else:
            sig.append(f"{type_c(sym.type)} *{cname(p)}")
    return ", ".join(sig)


def emit_prototype(unit, b):
    if unit.kind == "function":
        rsym = unit.syms.get(unit.result)
        rtype = rsym.type if rsym else VT.REAL
        ret = type_c(rtype)
    else:
        ret = "void"
    b.append(f"{ret} {cname(unit.name)}({_param_signature(unit)});\n")


def emit_unit(unit, b):
    global _current_unit, _current_scope
    _current_unit = unit
    _current_scope = unit.syms
    if unit.kind == "function":
        rsym = unit.syms.get(unit.result)
        rtype = rsym.type if rsym else VT.REAL
        b.append(f"{type_c(rtype)} {cname(unit.name)}({_param_signature(unit)}) {{\n")
        b.append(f"    {type_c(rtype)} {cname(unit.name)}_ret;\n")
    else:
        b.append(f"void {cname(unit.name)}({_param_signature(unit)}) {{\n")
    emit_body(unit.body, unit.syms, b, 1, unit)
    if unit.kind == "function":
        b.append(f"    return {cname(unit.name)}_ret;\n")
    b.append("}\n\n")


def resolve_implicit_types(units):
    for u in units:
        for p in u.params:
            sym = u.syms.get(p)
            if sym is not None and not sym.declared:
                sym.type = implicit_type(p)
                sym.declared = True
        if u.kind == "function":
            rsym = u.syms.get(u.result)
            if rsym is not None and not rsym.declared:
                rsym.type = implicit_type(u.result)
                rsym.declared = True


_PRELUDE = (
    "#include <stdio.h>\n"
    "#include <stdlib.h>\n"
    "#include <string.h>\n"
    "#include <math.h>\n\n"
    "static long fc_idx(long i, long lo, long hi, const char *name) {\n"
    "    if (i < lo || i > hi) {\n"
    "        fprintf(stderr, \"indice fora do intervalo em '%s': %ld (de %ld a %ld)\\n\", name, i, lo, hi);\n"
    "        exit(1);\n"
    "    }\n"
    "    return i;\n"
    "}\n\n"
    "static int fc_imin(int a, int b) { return a < b ? a : b; }\n"
    "static int fc_imax(int a, int b) { return a > b ? a : b; }\n"
    "static long fc_ipow(long a, long b) { long r = 1; while (b > 0) { if (b & 1) r *= a; a *= a; b >>= 1; } return r; }\n\n"
)


def generate_c(prog):
    global _units, _current_unit, _current_scope
    _units = {}
    for u in prog.units:
        if u.name in _units:
            raise CodeError(f"unidade '{u.name}' definida duas vezes")
        _units[u.name] = u

    resolve_implicit_types(prog.units)

    b = [_PRELUDE]

    for u in prog.units:
        emit_prototype(u, b)
    b.append("\n")

    _current_unit = None
    _current_scope = prog.main_syms
    b.append("int main(void) {\n")
    emit_body(prog.main_body, prog.main_syms, b, 1, None)
    b.append("    return 0;\n")
    b.append("}\n\n")

    for u in prog.units:
        emit_unit(u, b)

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

    try:
        toks = lex(src)
    except LexError as e:
        print(f"erro lexico: {e}", file=sys.stderr)
        return 1

    try:
        prog = Parser(toks).program()
    except ParseError as e:
        print(f"erro de parsing: {e}", file=sys.stderr)
        return 1

    try:
        code = generate_c(prog)
    except CodeError as e:
        print(f"erro de geracao: {e}", file=sys.stderr)
        return 1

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

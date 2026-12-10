import re
import string
from dataclasses import dataclass
from typing import Optional

from .tokens import T, TokenType, DIGIT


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

        if c == "!":
            while i < n and src[i] != "\n":
                i += 1
                col += 1
            continue

        if c in "'\"":  # aspas duplicadas escapam a aspa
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

        if c == ".":  # operadores do tipo .and.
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
        else:
            raise LexError(f"caractere inesperado '{c}' (linha {line})")
        i += 1
        col += 1
        toks.append(Token(ty, None, 0.0, 0, line, startcol))

    toks.append(Token(T.EOF, None, 0.0, 0, line, col))
    return toks

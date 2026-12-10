import os
import sys

from .lexer import lex, LexError
from .parser import Parser, ParseError
from .codegen import generate_c, CodeError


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

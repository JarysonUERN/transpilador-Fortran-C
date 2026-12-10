from dataclasses import dataclass

from .tokens import NK, VT, VarType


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
        self.lo = None          # limite inferior (None = 1)
        self.hi = None          # limite superior (None = assumido)
        self.write_fmt = False
        self.format_str = None
        self.line = 0
        self.children = []
        self.cases = []
        self.blocks = []
        self.args = []
        self.arg_kws = []
        self.subs = []


def _bin(op, lhs, rhs, ty=None):
    n = Node(NK.BINARY)
    n.op = op
    n.lhs = lhs
    n.rhs = rhs
    if ty is not None:
        n.type = ty
    return n


@dataclass
class Sym:
    name: str
    type: VarType
    char_len: int = 0
    lo: object = None
    hi: object = None
    is_array: bool = False
    is_param: bool = False
    is_dummy: bool = False
    is_result: bool = False
    init: object = None
    declared: bool = True


@dataclass
class Unit:
    name: str
    kind: str
    result: str
    params: list
    syms: dict
    body: list
    line: int = 0


@dataclass
class Program:
    main_syms: dict
    main_body: list
    units: list


def implicit_type(name):
    """Tipagem implicita do Fortran: i..n -> INTEGER, demais -> REAL."""
    return VT.INT if name and name[0] in "ijklmn" else VT.REAL

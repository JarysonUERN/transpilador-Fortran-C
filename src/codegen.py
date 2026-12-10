from .tokens import T, NK, VT, DIGIT
from .ast import implicit_type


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
    return "double"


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

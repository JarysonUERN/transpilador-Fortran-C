from .tokens import T, NK, VT, tok_name
from .ast import Node, Sym, Unit, Program, _bin, implicit_type


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, toks):
        self.toks = toks
        self.pos = 0
        self.scope = {}
        self.units = []
        self.allow_whole_array = False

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
                    char_len = -1  # len=*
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
        self.advance()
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

    def _parse_dim(self):
        """Le '(d)' de dimensao. Retorna (lo, hi); lo=None significa 1."""
        self.advance()
        lo = hi = None
        if self.cur().type is T.COLON:
            self.advance()
            hi = self.expr()
        elif self.cur().type is T.STAR:
            self.advance()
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

    def _parse_index(self, name, sym):
        self.advance()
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

    def read_stmt(self):
        self.advance()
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
        self.advance()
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
        self.advance()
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
        self.advance()
        n = Node(NK.STOP)
        if self.cur().type is T.INT:
            n.ival = self.cur().ival
            self.advance()
        elif self.cur().type is T.STRING:
            n.sval = self.cur().text
            self.advance()
        return n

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
        self.advance()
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

        self.advance()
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
        self.advance()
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
        self.advance()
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
        self.advance()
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

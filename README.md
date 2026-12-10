# fortc — transpilador Fortran → C

Transpilador que converte um subconjunto de **Fortran 90** (formato livre) para **C99**.
Escrito em Python, sem dependências externas e **sem geradores de parser** (flex/bison):
o analisador léxico é manual e o analisador sintático é **descendente recursivo**.

Repositório: <https://github.com/JarysonUERN/transpilador-Fortran-C>

---

## 1. Linguagens

| | Linguagem |
|---|---|
| **Origem** | Fortran 90 (formato livre) |
| **Destino** | C99 (C padrão, `-std=c99` ou superior) |

## 2. Justificativa

O Fortran ainda é amplamente usado em computação científica e em códigos legados de
engenharia (simulações numéricas, cálculo estrutural, física), mas exige um compilador
Fortran dedicado e integra mal com o ecossistema atual de *build* e de *deploy*. O C, por
outro lado, está disponível em praticamente qualquer plataforma, é o alvo natural de
compilação (por exemplo, para rodar no navegador via **WebAssembly/Emscripten**) e tem
enorme base de ferramentas e bibliotecas.

Este trabalho é importante porque automatiza a migração de programas Fortran para C99,
preservando a semântica dos programas de entrada e eliminando a necessidade de reescrever
manualmente códigos que já foram validados. O transpilador serve tanto de ferramenta de
portabilidade quanto de material didático para estudo de compiladores (análise léxica,
sintática e geração de código).

## 3. Requisitos e execução

- Python 3.8 ou superior (no Windows use `python` ou `py`).
- Para compilar o C gerado: `gcc` (o código usa `math.h`, então compile com `-lm`).

```
python fortc.py <arquivo.f90> [saida.c]
```

Sem `saida.c`, o arquivo C é gravado ao lado do original, com extensão `.c`.
Em caso de erro (léxico, sintático ou de geração), a mensagem vai para a saída de erro e o código de saída é `1`.

Exemplo:

```
python fortc.py tests\exemplo.f90
gcc tests\exemplo.c -o exemplo.exe -lm
.\exemplo.exe
```

Executar todos os testes:

```
powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_tests.ps1
```

---

## 4. Análise léxica — tokens suportados

O analisador léxico (`lex`, em `src/lexer.py`) reconhece os seguintes tokens.

### 4.1 Literais dos tipos de dados

| Categoria | Formato | Exemplos |
|---|---|---|
| Inteiro | `[0-9]+` | `42`, `0`, `1000` |
| Real | dígitos, `.` e expoente `E`/`D` | `3.14`, `.5`, `2.0e-3`, `1D2` |
| String | `'...'` ou `"..."` (aspas duplicadas escapam) | `'Soma = '`, `"a""b"` |
| Lógico | literais lógicos | `.true.`, `.false.` |

### 4.2 Símbolos / operadores

| Símbolo | Significado |
|---|---|
| `+` `-` `*` `/` `**` | operadores aritméticos |
| `=` | atribuição (ou argumento nomeado) |
| `==` `.eq.` `/=` `.ne.` `<` `.lt.` `<=` `.le.` `>` `.gt.` `>=` `.ge.` | relacionais |
| `.and.` `.or.` `.not.` | lógicos |
| `.eqv.` `.neqv.` | equivalência lógica |
| `(` `)` `,` `:` `::` `;` `&` | pontuação (continuação de linha: `&`) |
| `!` | comentário até o fim da linha |

### 4.3 Palavras-chave

O Fortran **não possui palavras reservadas**: as palavras-chave são identificadores cujo
significado depende do contexto. O transpilador reconhece, por contexto:

`program` `end` `implicit` `none` `integer` `real` `double` `precision` `logical`
`character` `len` `parameter` `dimension` `if` `then` `else` `elseif` `select` `case`
`default` `do` `while` `exit` `cycle` `call` `function` `subroutine` `result` `contains`
`stop` `read` `write` `print` `return` `continue` `save` `intent` `in` `out` `inout`
`external` `optional` `recursive` `pure` `elemental` `allocatable` `pointer` `target`

As formas de fechamento coladas também são aceitas: `endif`, `enddo`, `endselect`,
`endprogram`, `endfunction`, `endsubroutine` (o léxico as desmembra em `end` + palavra).

---

## 5. Gramática

Gramática na forma EBNF. Os terminais que representam literais estão em maiúsculas
(`INT`, `REAL`, `STRING`), e `ident` é um `IDENT`.

```
program       = [ "program" ident ]
                { decl | stmt }
                [ "contains" unit { unit } ]
                [ "end" [ "program" [ ident ] ] ]

unit          = [ prefix ] [ type-spec ]
                ( "function" ident [ "(" param { "," param } ")" ]
                                   [ "result" "(" ident ")" ]
                | "subroutine" ident [ "(" param { "," param } ")" ] )
                body
                "end" [ "function" | "subroutine" ] [ ident ]

prefix        = "recursive" | "pure" | "elemental"
param         = ident
body          = { "implicit" ... | decl | stmt }

decl          = type-spec [ "," attr { "," attr } ] [ "::" ] entity { "," entity }
attr          = "parameter"
              | "dimension" "(" dim ")"
              | "intent" [ "(" "in" | "out" | "inout" ")" ]
              | "save" | "external" | "optional" | "allocatable" | "pointer" | "target"
entity        = ident [ "(" dim ")" ] [ "=" expr ]

type-spec     = "integer" | "real" | "double" "precision" | "logical"
              | "character" [ "*" INT | "(" [ "len" "=" ] ( INT | "*" ) ")" ]
dim           = ":" expr | "*" | expr [ ":" [ expr ] ]     ; 1 dimensao apenas

stmt          = assignment | if_stmt | do_stmt | select_stmt | read_stmt
              | write_stmt | print_stmt | stop_stmt | "exit" | "cycle" | "return"
              | "continue" | call_stmt

assignment    = ( ident | ident "(" expr ")" ) "=" expr
call_stmt     = "call" ident [ "(" arg { "," arg } ")" ]
arg           = [ ident "=" ] expr                         ; posicional ou nomeado

if_stmt       = "if" "(" expr ")" ( "then" block [ "else" [ "if" "(" expr ")" "then" ] block ]* [ "else" block ] "end" "if" | stmt )
do_stmt       = "do" [ "while" "(" expr ")" | ident "=" expr "," expr [ "," expr ] ]
                block "end" "do"
select_stmt   = "select" "case" "(" expr ")" { "case" "(" selector { "," selector } ")" block } [ "case" "default" block ] "end" "select"
selector      = ":" expr | expr [ ":" [ expr ] ]

read_stmt     = "read" "(" ( "*" | INT ) "," ( "*" | INT ) ")" target { "," target }
write_stmt    = "write" "(" ( "*" | INT ) "," ( "*" | INT | STRING ) ")" [ expr { "," expr } ]
print_stmt    = "print" ( "*" | STRING | INT ) [ "," expr { "," expr } ]
stop_stmt     = "stop" [ INT | STRING ]
target        = ident [ "(" expr ")" ]

block         = { stmt }
expr          = and { ".or." and }
and           = not_ { ".and." not_ }
not_          = [ ".not." ] relational
relational    = additive [ ( "==" | "/=" | "<" | "<=" | ">" | ">=" | ".eq." | ".ne." | ".lt." | ".le." | ".gt." | ".ge." ) additive ]
additive      = term { ( "+" | "-" ) term }
term          = unary { ( "*" | "/" ) unary }
unary         = [ "+" | "-" | ".not." ] power
power         = primary [ "**" unary ]
primary       = INT | REAL | STRING | ".true." | ".false."
              | ident | ident "(" expr { "," expr } ")" | "(" expr ")"
```

### 5.1 Precedência de operadores (da maior para a menor)

1. `**` (direita-associativo)
2. `+` `-` unário, `.not.`
3. `*` `/`
4. `+` `-`
5. relacionais (`==`, `/=` e equivalentes)
6. `.not.`
7. `.and.`
8. `.or.`

---

## 6. Mapeamento de tipos

| Fortran | C |
|---|---|
| `INTEGER` | `int` |
| `REAL` | `double` |
| `DOUBLE PRECISION` | `double` |
| `LOGICAL` | `int` (0 ou 1) |
| `CHARACTER(len=n)` | `char nome[n+1]` |
| `REAL, PARAMETER :: x = v` | `const double x = v;` |
| `INTEGER :: v(n)` | `int v[n];` (VLA, se `n` for variável) |

## 7. Passagem de argumentos

O Fortran passa argumentos **por referência**; o C gerado reproduz isso com ponteiros:

- escalares numéricos/lógicos → `T *param`, usados como `(*param)` no corpo;
- `CHARACTER` → `char *param`;
- arrays → `T *param`, indexados com deslocamento do limite inferior;
- na chamada, literais e expressões usam *compound literals* do C99 (`&(int){4}`);
- argumentos **nomeados** (`f(y=b, x=a)`) são reordenados conforme a lista de parâmetros.

## 8. Suporte atual

Implementado:

- `PROGRAM` / `END PROGRAM`, `IMPLICIT NONE`
- Declarações `INTEGER`, `REAL`, `DOUBLE PRECISION`, `LOGICAL`, `CHARACTER`, com `PARAMETER` e `DIMENSION`
- Arrays unidimensionais (limite inferior opcional, ex. `v(0:9)`), com verificação de índice em tempo de execução
- Atribuição e expressões aritméticas, relacionais e lógicas (`.AND.`, `.OR.`, `.NOT.`); `**` vira `pow` (inteiro usa `fc_ipow`)
- `IF` / `ELSE IF` / `ELSE` (bloco e linha única)
- `SELECT CASE` com `CASE DEFAULT` e intervalos (`case (1:5)`)
- `DO` com contador (`for`), `DO WHILE` (`while`), `DO` infinito, `EXIT` (`break`), `CYCLE` (`continue`)
- `READ(*,*)` (`scanf`), `WRITE(*,*)` e `PRINT *` (`printf`)
- `WRITE(*,'formato')` com descritores `A`, `I`, `F`, `E`, `G`, `L`, `X`, `/`
- `STOP` (`exit`), `RETURN`, `CONTINUE`
- **Funções** (`FUNCTION`, com tipo de retorno e `RESULT` opcional) e **sub-rotinas** (`SUBROUTINE`)
- **`CALL`** com argumentos posicionais e/ou nomeados
- `CONTAINS` (procedimentos internos)
- Funções intrínsecas: `sqrt`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`,
  `sinh`, `cosh`, `tanh`, `exp`, `log`, `log10`, `abs`, `min`, `max`, `mod`, `int`,
  `real`, `dble`, `nint`, `aint`, `ceiling`, `floor`, `len`, `size`, `pow`

Não implementado (limitações conhecidas):

- Arrays multidimensionais (apenas 1D) e arrays de `CHARACTER`
- Funções com retorno `CHARACTER`
- Associação de escopo (*host association*): procedimentos internos **não** enxergam
  as variáveis do programa principal — tudo deve ser passado por argumento
- `DO` com passo negativo (o laço gerado usa sempre `<=`)
- `MODULE`, tipos derivados, `COMMON`, `GOTO`, rótulos e `FORMAT` como comando
- Unidades de `READ`/`WRITE` além de `*` e formato literal

---

## 9. Estrutura do projeto

```
fortc.py             ponto de entrada (chama src/cli.py)
src/tokens.py        enums de tokens, nós da AST e tipos
src/lexer.py         analisador léxico
src/ast.py           nós da AST, símbolos e unidades de programa
src/parser.py        analisador sintático (descendente recursivo)
src/codegen.py       gerador de código C
src/cli.py           driver de linha de comando
tests/*.f90          exemplos e casos de teste
tests/run_tests.ps1  script de teste (transpila, compila e executa)
```

Os arquivos `.c` e `.exe` gerados em `tests/` estão no `.gitignore`.

## 10. Testes

Os casos em `tests/` cobrem os requisitos do trabalho:

| Caso | O que exercita |
|---|---|
| `exemplo` | declarações, `read`/`write`, `do`, `if/else`, formatos |
| `calculadora` | aritmética, `**`, `if/else if/else` |
| `menu` | `do`, `select case` |
| `intr` | `PARAMETER`, funções intrínsecas |
| `funcao` | `FUNCTION` + argumentos posicionais e nomeados |
| `subrotina` | `SUBROUTINE` com parâmetro de saída (por referência) |
| `vetor` | array unidimensional, indexação e laço |
| `soma_vetor` | array passado como argumento a uma sub-rotina |

Rode com:

```
powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_tests.ps1
```

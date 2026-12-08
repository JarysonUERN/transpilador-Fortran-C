
# fortc - transpilador Fortran para C

Transpilador que converte um subconjunto de Fortran 90 (formato livre) para C99.
Escrito em Python, sem dependências externas e sem geradores de parser (flex/bison).

## Requisitos

- Python 3.8 ou superior (no Windows, use `python` ou `py`).
- Para compilar o C gerado: um compilador C, como `gcc`.

## Uso

```
python fortc.py <arquivo.f90> [saida.c]
```

- Sem `saida.c`, o arquivo C é gravado ao lado do original, com extensão `.c`.
- Em caso de erro de sintaxe, a mensagem vai para a saída de erro e o código de saída é 1.

Exemplo:

```
python fortc.py tests\exemplo.f90
gcc tests\exemplo.c -o exemplo.exe -lm
.\exemplo.exe
```

Use `-lm` ao compilar: o código gerado usa funções de `math.h` (`sin`, `pow`, `fmod`, ...).

## Exemplo

Entrada (`tests/exemplo.f90`):

```fortran
program exemplo
  implicit none
  integer :: i, n, soma
  real :: media

  write(*,*) 'Digite um inteiro n:'
  read(*,*) n

  soma = 0
  do i = 1, n
    soma = soma + i
  end do

  media = real(soma) / n

  if (soma > 10) then
    write(*,*) 'Soma maior que 10'
  else
    write(*,*) 'Soma pequena'
  end if

  write(*,'(A,I6,A,F8.2)') 'Soma = ', soma, '  Media = ', media
end program exemplo
```

Saída (`tests/exemplo.c`), resumida:

```c
int main(void) {
    int i;
    int n;
    int soma;
    double media;

    printf("Digite um inteiro n:\n");
    scanf("%d", &n);
    soma = 0;
    for (i = 1; i <= n; i += 1) {
        soma = (soma + i);
    }
    media = ((double)(soma) / n);
    ...
    printf("%s%6d%s%8.2f\n", "Soma = ", soma, "  Media = ", media);
    return 0;
}
```

## Mapeamento de tipos

| Fortran                    | C                  |
|----------------------------|--------------------|
| `INTEGER`                  | `int`              |
| `REAL`                     | `double`           |
| `DOUBLE PRECISION`         | `double`           |
| `LOGICAL`                  | `int` (0 ou 1)     |
| `CHARACTER(len=n)`         | `char nome[n+1]`   |
| `REAL, PARAMETER :: x = v` | `const double x = v;` |

## Suporte atual

Implementado:

- `PROGRAM` / `END PROGRAM`, `IMPLICIT NONE`
- Declarações `INTEGER`, `REAL`, `DOUBLE PRECISION`, `LOGICAL`, `CHARACTER`, com `PARAMETER`
- Atribuição e expressões aritméticas, relacionais e lógicas (`.AND.`, `.OR.`, `.NOT.`); `**` vira `pow`
- `IF` / `ELSE IF` / `ELSE` (bloco e linha única)
- `SELECT CASE` com `CASE DEFAULT` e intervalos (`case (1:5)`)
- `DO` com contador (`for`), `DO WHILE` (`while`), `EXIT` (`break`), `CYCLE` (`continue`)
- `READ(*,*)` (`scanf`), `WRITE(*,*)` e `PRINT *` (`printf`)
- `WRITE(*,'formato')` com descritores `A`, `I`, `F`, `E`, `G`, `L`, `X`, `/`
- `STOP`
- Funções intrínsecas: `sqrt`, `sin`, `cos`, `tan`, `exp`, `log`, `abs`, `min`, `max`, `mod`, `int`, `real`, `nint`, `floor`, `ceiling` e outras

Não implementado:

- `FUNCTION`, `SUBROUTINE`, `CALL` e módulos
- Arrays: `DIMENSION` é lido e ignorado, então o código gerado para arrays é inválido
- `DO` com passo negativo (o laço gerado sempre usa `<=`)
- `READ` e `WRITE` com unidades ou formatos além de `*` e formato literal

## Estrutura

```
fortc.py          transpilador (lexer, parser, gerador de C)
tests/            exemplos e casos de teste (.f90)
src/, Makefile    versão anterior, escrita em C (legada)
```

A pasta `src/` contém a implementação original em C. Ela será removida quando a versão Python estiver validada.

## Testes

Os arquivos `.c` gerados em `tests/` estão no `.gitignore`.

Os casos de `tests/` (`calculadora`, `menu`, `intr`, `exemplo`) podem ser transpilados e compilados manualmente com os comandos acima.
O script `tests/run_tests.ps1` ainda chama o binário antigo `fortc.exe` (versão em C) e precisa ser atualizado para `python fortc.py`.

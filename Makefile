CC = gcc
CFLAGS = -Wall -Wextra -std=c99 -O2
SRC = src/main.c src/lexer.c src/parser.c src/ast.c src/symtab.c src/codegen.c
OUT = fortc.exe

all: $(OUT)

$(OUT): $(SRC)
	$(CC) $(CFLAGS) -o $(OUT) $(SRC)

test: $(OUT)
	powershell -ExecutionPolicy Bypass -File tests\run_tests.ps1

clean:
	del /Q $(OUT) 2>nul & del /Q tests\*.exe 2>nul & del /Q tests\*.c 2>nul

.PHONY: all test clean

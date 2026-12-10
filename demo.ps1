# demo.ps1 - roteiro automatizado da gravacao do video (fortc)
#
# Uso (gravacao, pausa entre as cenas):
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\demo.ps1
#
# Uso (ensaio, roda tudo de uma vez):
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\demo.ps1 -NoPause

param([switch]$NoPause)

Set-Location -LiteralPath $PSScriptRoot

function Show-Scene($num, $title) {
    Write-Host ""
    Write-Host ("=" * 60) -ForegroundColor Cyan
    Write-Host ("CENA {0}: {1}" -f $num, $title) -ForegroundColor Cyan
    Write-Host ("=" * 60) -ForegroundColor Cyan
}

function Pause-Scene($next) {
    if ($NoPause) { return }
    Write-Host ""
    Read-Host "[ Enter para: $next ]" | Out-Null
}

function Show-Cmd($cmd) {
    Write-Host "> $cmd" -ForegroundColor Yellow
}

# --- Verificacoes -----------------------------------------------------------

$py = $null
if (Get-Command python -ErrorAction SilentlyContinue) { $py = "python" }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $py = "py" }
if (-not $py) {
    Write-Host "Python nao encontrado. Instale Python 3.8 ou superior." -ForegroundColor Red
    exit 1
}

$hasGcc = [bool](Get-Command gcc -ErrorAction SilentlyContinue)

# Remove artefatos de uma execucao anterior, para a demonstracao comecar do zero
Remove-Item -LiteralPath "tests\exemplo.c", "exemplo.exe" -ErrorAction SilentlyContinue
Clear-Host

Write-Host "fortc - demonstracao" -ForegroundColor Green
Write-Host "Python: $py"
if ($hasGcc) { Write-Host "gcc: encontrado" } else { Write-Host "gcc: NAO encontrado (cenas 4 e 5 serao puladas)" -ForegroundColor Yellow }

# --- Cena 1: codigo original -----------------------------------------------

Show-Scene 1 "Codigo Fortran original"
Show-Cmd "Get-Content tests\exemplo.f90"
Get-Content -LiteralPath "tests\exemplo.f90"
Pause-Scene "transpilar"

# --- Cena 2: transpilacao ---------------------------------------------------

Show-Scene 2 "Executando o transpilador"
Show-Cmd "python fortc.py tests\exemplo.f90"
& $py fortc.py tests\exemplo.f90
if ($LASTEXITCODE -ne 0) {
    Write-Host "Falha na transpilacao (codigo $LASTEXITCODE)." -ForegroundColor Red
    exit 1
}
Pause-Scene "ver o C gerado"

# --- Cena 3: codigo C gerado -----------------------------------------------

Show-Scene 3 "Codigo C gerado"
Show-Cmd "Get-Content tests\exemplo.c"
Get-Content -LiteralPath "tests\exemplo.c"
Pause-Scene "compilar"

# --- Cena 4: compilacao -----------------------------------------------------

$canRun = $false
Show-Scene 4 "Compilando o C gerado"
if ($hasGcc) {
    Show-Cmd "gcc tests\exemplo.c -o exemplo.exe -lm"
    gcc tests\exemplo.c -o exemplo.exe -lm
    if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath "exemplo.exe")) {
        Write-Host "Compilado sem erros." -ForegroundColor Green
        $canRun = $true
    } else {
        Write-Host "Falha na compilacao (codigo $LASTEXITCODE)." -ForegroundColor Red
    }
} else {
    Write-Host "Cena pulada: gcc nao encontrado no PATH."
}
Pause-Scene "executar"

# --- Cena 5: execucao -------------------------------------------------------

Show-Scene 5 "Executando o programa"
if ($canRun) {
    # Na gravacao o usuario digita a entrada. No ensaio (-NoPause) a entrada
    # vai por cmd, porque o pipe do PowerShell 5.1 nao chega ao scanf do .exe.
    Show-Cmd ".\exemplo.exe   (entrada: 5)"
    if ($NoPause) { cmd /c "echo 5| exemplo.exe" } else { & .\exemplo.exe }
    Write-Host ""
    Pause-Scene "segunda execucao"

    Show-Cmd ".\exemplo.exe   (entrada: 3)"
    if ($NoPause) { cmd /c "echo 3| exemplo.exe" } else { & .\exemplo.exe }
} else {
    Write-Host "Cena pulada: exemplo.exe nao foi gerado."
}
Pause-Scene "limitacao"

# --- Cena 6: limitacao (comando nao suportado) -----------------------------

Show-Scene 6 "Limitacao: comando ainda nao suportado"
$erro = Join-Path $env:TEMP "erro_demo.f90"
$conteudo = @"
program erro
  integer :: m(3, 3)
  m(1, 1) = 1
end program erro
"@
Set-Content -LiteralPath $erro -Value $conteudo -Encoding ASCII
Show-Cmd "Get-Content erro_demo.f90"
Get-Content -LiteralPath $erro
Show-Cmd "python fortc.py erro_demo.f90"
& $py fortc.py $erro 2>&1 | ForEach-Object { Write-Host $_ -ForegroundColor Red }
Write-Host "Codigo de saida: $LASTEXITCODE"
Remove-Item -LiteralPath $erro -ErrorAction SilentlyContinue
Pause-Scene "encerramento"

# --- Cena 7: encerramento ---------------------------------------------------

Show-Scene 7 "Encerramento"
Write-Host "Demonstracao concluida."
Write-Host "Proximos passos: arrays multidimensionais, modulos e tipos derivados."

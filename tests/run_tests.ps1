$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

$python = $null
if (Get-Command python -ErrorAction SilentlyContinue) { $python = "python" }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $python = "py" }
if (-not $python) {
    Write-Host "Python nao encontrado. Instale Python 3.8 ou superior." -ForegroundColor Red
    exit 1
}

$fortc = Join-Path $root "fortc.py"
$tmpIn = Join-Path $env:TEMP "fortc_in.txt"

$cases = @(
    @{ name = "calculadora"; input = "3`n5 7`n"; expect = @("Resultado =    35.0000") },
    @{ name = "menu";       input = "5`n2`n";   expect = @("Soma 1..n =     15", "Subtracao") },
    @{ name = "intr";       input = "9 4`n";   expect = @("int  =      9", "mod  =     1.000000") },
    @{ name = "funcao";     input = "";        expect = @("soma =     12", "soma nomeada =     12") },
    @{ name = "subrotina";  input = "";        expect = @("media =     3.5000") },
    @{ name = "vetor";      input = "";        expect = @("soma =     55", "v(3) =      9") },
    @{ name = "soma_vetor"; input = "";        expect = @("total =     10") }
)

$pass = 0
$fail = 0

foreach ($c in $cases) {
    $f90 = Join-Path $root "tests\$($c.name).f90"
    $cfile = Join-Path $root "tests\$($c.name).c"
    $exe = Join-Path $root "tests\$($c.name).exe"

    & $python $fortc $f90 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHA (transpilacao): $($c.name)" -ForegroundColor Red
        $fail++
        continue
    }

    gcc -O2 -o $exe $cfile -lm 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHA (compilacao): $($c.name)" -ForegroundColor Red
        $fail++
        continue
    }

    if ($c.input -eq "") {
        $out = & $exe 2>&1 | Out-String
    } else {
        Set-Content -LiteralPath $tmpIn -Value $c.input -NoNewline -Encoding Ascii
        $out = cmd /c "`"$exe`" < `"$tmpIn`"" 2>&1 | Out-String
    }

    $ok = $true
    foreach ($e in $c.expect) {
        if (-not $out.Contains($e)) { $ok = $false }
    }
    if ($ok) {
        Write-Host "OK: $($c.name)" -ForegroundColor Green
        $pass++
    } else {
        Write-Host "FALHA (saida): $($c.name)" -ForegroundColor Red
        Write-Host $out
        $fail++
    }
}

Remove-Item -LiteralPath $tmpIn -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "Resultado: $pass passaram, $fail falharam"
if ($fail -gt 0) { exit 1 }

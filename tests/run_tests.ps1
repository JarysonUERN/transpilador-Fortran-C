$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$fortc = Join-Path $root "fortc.exe"

$cases = @(
    @{ name = "calculadora"; input = "3`n5 7`n"; expect = @("Resultado =    35.0000") },
    @{ name = "menu";       input = "5`n2`n";   expect = @("Soma 1..n =     15", "Subtracao") },
    @{ name = "intr";       input = "9 4`n";   expect = @("int  =      9", "mod  =     1.000000") }
)

$pass = 0
$fail = 0

foreach ($c in $cases) {
    $f90 = Join-Path $root "tests\$($c.name).f90"
    $cfile = Join-Path $root "tests\$($c.name).c"
    $exe = Join-Path $root "tests\$($c.name).exe"

    & $fortc $f90 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHA (transpilacao): $($c.name)" -ForegroundColor Red
        $fail++; continue
    }

    gcc -O2 -o $exe $cfile 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHA (compilacao): $($c.name)" -ForegroundColor Red
        $fail++; continue
    }

    $out = $c.input | & $exe 2>&1 | Out-String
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

Write-Host ""
Write-Host "Resultado: $pass passaram, $fail falharam"
if ($fail -gt 0) { exit 1 }

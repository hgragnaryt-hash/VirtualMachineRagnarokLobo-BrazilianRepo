#Requires -Version 5.1
<#
.SYNOPSIS
    Empacota a aplicação VM em um único arquivo VmApp.exe standalone (Windows).
.DESCRIPTION
    Requer Python 3 com Tkinter e PyInstaller instalados.
    Gera ./dist/VmApp.exe
#>
param(
    [string]$Name = "VmApp"
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

Write-Host "==> Verificando PyInstaller..." -ForegroundColor Cyan
py -m PyInstaller --version

Write-Host "==> Gerando $Name.exe (onefile, windowed)..." -ForegroundColor Cyan
py -m PyInstaller `
    --onefile `
    --windowed `
    --name $Name `
    --clean `
    --noconfirm `
    main.py

Write-Host ""
Write-Host "OK. Executável gerado em: $(Join-Path $PSScriptRoot 'dist' "$Name.exe")" -ForegroundColor Green

@echo off
REM Empacota a aplicacao VM em um unico VmApp.exe standalone (Windows).
REM Requer Python 3 com Tkinter e PyInstaller instalados.
setlocal
cd /d "%~dp0"

set NAME=VmApp

echo ==^> Verificando PyInstaller...
py -m PyInstaller --version || exit /b 1

echo ==^> Gerando %NAME%.exe (onefile, windowed)...
py -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name %NAME% ^
    --clean ^
    --noconfirm ^
    main.py

echo.
echo OK. Executavel gerado em: "%~dp0dist\%NAME%.exe"
endlocal

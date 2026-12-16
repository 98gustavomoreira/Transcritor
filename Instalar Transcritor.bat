@echo off
chcp 65001 >nul
title Instalar o Transcritor
cd /d "%~dp0"
set "TESTE=import sys, tkinter; assert sys.version_info >= (3, 10); print(sys.executable)"
set "PY="
for /f "delims=" %%i in ('py -3 -c "%TESTE%" 2^>nul') do set "PY=%%i"
if not defined PY for /f "delims=" %%i in ('python -c "%TESTE%" 2^>nul') do set "PY=%%i"
if defined PY goto abrir

echo O Python 3.10 ou mais novo nao foi encontrado neste computador.
choice /m "Instalar o Python 3.12 agora"
if errorlevel 2 exit /b 1
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" (
  echo Nao consegui instalar o Python. Instale pelo site python.org e rode este arquivo de novo.
  pause
  exit /b 1
)

:abrir
echo Abrindo o instalador...
"%PY%" "%~dp0instalador.py"
if errorlevel 1 pause

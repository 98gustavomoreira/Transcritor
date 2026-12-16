@echo off
chcp 65001 >nul
title Transcrever arquivos
if "%~1"=="" (
  echo Arraste videos, audios ou pastas sobre este arquivo para transcrever.
  echo Ao lado de cada um serao criados um .txt, um .srt ^(legenda^) e um .md ^(para IA^).
  pause
  exit /b
)
"%~dp0.venv\Scripts\python.exe" "%~dp0arquivos\transcrever_arquivos.py" %*
pause

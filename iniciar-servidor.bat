@echo off
title Transcritor de audios
cd /d "%~dp0"
".venv\Scripts\python.exe" servidor\servidor.py
pause

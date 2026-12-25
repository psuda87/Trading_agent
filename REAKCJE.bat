@echo off
title Reakcje rynku
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Najpierw uruchom START.bat & pause & exit /b 1)
set PYTHONUTF8=1
set SPOLKI=
set ILE=0
echo Podaj symbole spolek, np. NKE AAPL. Sam Enter = wszystkie 100, trwa ok. 10 minut.
set /p SPOLKI=Spolki: 
echo Ile najwiekszych reakcji ma wyjasnic model na Twoim komputerze? Sam Enter = 0.
set /p ILE=Ile: 
".venv\Scripts\python.exe" reakcje.py %SPOLKI% --opisz %ILE% --otworz
pause

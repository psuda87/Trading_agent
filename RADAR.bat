@echo off
title Radar dywidend GPW (test na papierze)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Najpierw uruchom START.bat & pause & exit /b 1)
set PYTHONUTF8=1
echo Radar sprawdza komunikaty GPW co 3 godziny. Wynik: raporty\radar_dywidend.html
".venv\Scripts\python.exe" -u radar_dywidend.py --petla --otworz
echo Radar zatrzymany.
timeout /t 10 /nobreak >nul

@echo off
title Szukanie klucza
cd /d "%~dp0"
if not exist "swiece.parquet" (echo Najpierw uruchom NAUKA.bat & pause & exit /b 1)
set PYTHONUTF8=1
echo Szukam powiazan miedzy wykresem, wskaznikami i tym, co bylo potem. Potrwa ok. 10-20 minut.
start "" /b /wait /low ".venv\Scripts\python.exe" klucz.py --otworz
pause

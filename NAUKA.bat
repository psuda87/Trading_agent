@echo off
title Nauka agenta
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Najpierw uruchom START.bat & pause & exit /b 1)
set PYTHONUTF8=1
".venv\Scripts\python.exe" -c "import lightgbm, sklearn, scipy, matplotlib, pandas" 2>nul
if errorlevel 1 (
  echo Instaluje biblioteki do nauki, tylko za pierwszym razem...
  ".venv\Scripts\python.exe" -m pip install --quiet lightgbm scikit-learn scipy matplotlib pyarrow
  if errorlevel 1 (echo Nie udalo sie zainstalowac bibliotek. & pause & exit /b 1)
)
if not exist "dane_usa\*.csv" (
  echo Pobieram dane spolek, ok. 15 minut...
  ".venv\Scripts\python.exe" pobierz_spolki.py 300
)
if not exist "otoczenie.csv" ".venv\Scripts\python.exe" pobierz_otoczenie.py
echo Agent uczy sie, dopoki to okno jest otwarte. Postep: raporty\nauka.html
start "" /b /wait /low ".venv\Scripts\python.exe" ucz_sie.py --otworz
echo.
echo Nauka zostala przerwana. Postep jest zapisany, NAUKA.bat wznowi prace.
pause

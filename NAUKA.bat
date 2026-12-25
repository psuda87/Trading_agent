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
  ".venv\Scripts\python.exe" pobierz_spolki.py 700
)
if not exist "otoczenie.csv" ".venv\Scripts\python.exe" pobierz_otoczenie.py
if not exist "dane_dodatkowe.csv" ".venv\Scripts\python.exe" pobierz_wiecej.py
if not exist "swiece.parquet" ".venv\Scripts\python.exe" pobierz_swiece.py
if not exist "tekst.csv" ".venv\Scripts\python.exe" pobierz_tekst.py
echo Agent uczy sie, dopoki to okno jest otwarte. Postep: raporty\nauka.html
set OTWORZ=--otworz
:petla
start "" /b /wait /low ".venv\Scripts\python.exe" ucz_sie.py %OTWORZ%
set KOD=%errorlevel%
set OTWORZ=
if "%KOD%"=="0" goto koniec
if "%KOD%"=="3" (echo Wczytuje nowa wersje... & goto petla)
echo Blad, kod %KOD%. Ponowna proba za minute...
timeout /t 60 /nobreak >nul
goto petla
:koniec
echo Nauka zatrzymana. Postep jest zapisany, NAUKA.bat wznowi prace.
pause

@echo off
title Agent wykresowy (karta graficzna)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Najpierw uruchom START.bat & pause & exit /b 1)
if not exist nauka mkdir nauka
set PYTHONUTF8=1
set LOG=nauka\wykresy_log.txt
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv > nauka\karta.txt 2>&1
type nauka\karta.txt
".venv\Scripts\python.exe" -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>nul
if not errorlevel 1 goto petla
echo Pobieram PyTorch dla karty, kilka GB, tylko za pierwszym razem...
".venv\Scripts\python.exe" -m pip install --no-cache-dir torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130 > nauka\pytorch_log.txt 2>&1
".venv\Scripts\python.exe" -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>>nauka\pytorch_log.txt
if not errorlevel 1 goto petla
echo Probuje wersji dla starszych sterownikow...
".venv\Scripts\python.exe" -m pip install --no-cache-dir --force-reinstall --no-deps torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126 >> nauka\pytorch_log.txt 2>&1
".venv\Scripts\python.exe" -c "import torch,sys; sys.exit(0 if torch.cuda.is_available() else 1)" 2>>nauka\pytorch_log.txt
if errorlevel 1 (echo Karta nie dziala z PyTorch. Szczegoly: nauka\pytorch_log.txt & echo BRAK_KARTY>> nauka\pytorch_log.txt & pause & exit /b 1)
:petla
echo GOTOWE>> nauka\pytorch_log.txt
if not exist wykresy.py (echo Czekam na program... & timeout /t 20 /nobreak >nul & goto petla)
echo Agent wykresowy uczy sie, dopoki to okno jest otwarte. Postep: raporty\nauka.html
:nauka
start "" /b /wait /belownormal ".venv\Scripts\python.exe" -u wykresy.py
set KOD=%errorlevel%
if "%KOD%"=="0" goto koniec
if "%KOD%"=="3" (echo Wczytuje nowa wersje... & goto nauka)
echo Blad, kod %KOD%. Ponowna proba za minute...
timeout /t 60 /nobreak >nul
goto nauka
:koniec
echo Agent wykresowy zatrzymany. Postep jest zapisany.
timeout /t 10 /nobreak >nul

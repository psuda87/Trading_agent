@echo off
rem Uruchamia wszystkich agentow: trzech na procesorze i wykresowego na karcie.
cd /d "%~dp0"
if exist nauka\stop.txt del nauka\stop.txt
start "Nauka agenta" cmd /c NAUKA.bat
start "Agent wykresowy" cmd /c WYKRESY.bat
start "Radar dywidend" /min cmd /c RADAR.bat

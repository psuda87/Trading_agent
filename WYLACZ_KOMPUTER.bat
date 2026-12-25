@echo off
rem Konczy nauke po biezacej rundzie, zapisuje postep i wylacza komputer.
title Wylaczanie komputera
cd /d "%~dp0"
echo Zapisuje postep agentow. Komputer wylaczy sie za ok. 2 minuty.
echo Aby przerwac, zamknij to okno. Po komunikacie Windows: shutdown /a
echo stop> nauka\stop.txt
timeout /t 90 /nobreak >nul
del nauka\stop.txt
shutdown /s /t 60 /c "Agenci zapisali postep. Komputer wylaczy sie za minute."

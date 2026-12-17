@echo off
setlocal
cd /d "%~dp0"
echo Agente de impressao Janjao Burguer
set /p JANJAO_PRINTER_TOKEN=Cole o token privado fornecido pelo suporte: 
set JANJAO_PRINTER_NAME=ELGIN i8
python agent.py
pause

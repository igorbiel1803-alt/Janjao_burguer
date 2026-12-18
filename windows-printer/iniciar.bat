@echo off
setlocal
cd /d "%~dp0"
title Janjao Burguer - Agente de Impressao
echo ==========================================
echo     AGENTE DE IMPRESSAO JANJAO BURGUER
echo ==========================================
echo.
echo Atualizando o agente de impressao...
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/igorbiel1803-alt/Janjao_burguer/main/windows-printer/agent.py' -OutFile 'agent.py' -ErrorAction Stop } catch { Write-Host 'Falha ao baixar a versao atualizada:' $_.Exception.Message; exit 1 }"
if errorlevel 1 (
  echo Nao foi possivel atualizar o agente. Verifique a internet.
  pause
  exit /b 1
)
echo.
set /p JANJAO_PRINTER_TOKEN=Cole o mesmo token privado do agente: 
if "%JANJAO_PRINTER_TOKEN%"=="" (
  echo Token nao informado.
  pause
  exit /b 1
)
set JANJAO_PRINTER_NAME=ELGIN i8
echo.
echo Iniciando conexao com o sistema...
python agent.py
echo.
echo O agente foi encerrado.
pause

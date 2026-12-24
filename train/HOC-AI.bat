@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY="
for %%v in (3.12 3.13 3.11 3.10) do if not defined PY (py -%%v -c "1" >nul 2>nul && set "PY=py -%%v")
if not defined PY (python -c "import sys;sys.exit(not (3,10)<=sys.version_info[:2]<=(3,13))" >nul 2>nul && set "PY=python")
if not defined PY goto nopy
%PY% hoc.py %*
goto end
:nopy
echo Chua co Python. Cai Python 3.12 ban 64-bit tai https://www.python.org/downloads/windows/ roi bam lai tep nay.
:end
echo.
pause

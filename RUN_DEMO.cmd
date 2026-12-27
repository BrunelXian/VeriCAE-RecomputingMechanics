@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0" || exit /b 2
set "PY=%CD%\.venv\Scripts\python.exe"
if exist "%PY%" goto check
if not defined VERICAE_PYTHON goto needpython
if not "%VERICAE_PYTHON:~1,2%"==":\" goto needpython
if not exist "%VERICAE_PYTHON%" goto needpython
if exist ".venv" goto needpython
"%VERICAE_PYTHON%" -B -I -X utf8 -c "import sys,venv,sqlite3,math,hashlib;print(sys.executable,sys.version);assert sys.version_info[:2]==(3,12)" || goto fail
"%VERICAE_PYTHON%" -B -I -m venv --without-pip ".venv" || goto fail
:check
"%PY%" -B -I -X utf8 -c "import sys,sqlite3,math,hashlib,zipfile,fractions,decimal,unittest,subprocess;print(sys.executable,sys.version);assert sys.prefix!=sys.base_prefix and sys.version_info[:2]==(3,12)" || goto fail
"%PY%" -B -E -s -X utf8 -m src.cli demo
set "STATUS=%ERRORLEVEL%"
popd
exit /b %STATUS%
:needpython
echo Set VERICAE_PYTHON to an absolute path to Python 3.12. Existing broken venv folders are not overwritten.
:fail
popd
exit /b 2

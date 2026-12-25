@echo off
setlocal
cd /d "%~dp0"
set "FRAMEWORK=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\selected-framework"
if exist ".cache\runtime\streamlit" if exist "%FRAMEWORK%" goto bundled
where uv >nul 2>nul
if errorlevel 1 goto standard
uv run --no-project --python 3.12 --with-requirements requirements.txt python -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.serverAddress 127.0.0.1
goto finish
:standard
python -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.serverAddress 127.0.0.1
goto finish
:bundled
set /p "RUNTIME="<"%FRAMEWORK%"
set "PYTHONPATH=%CD%\.cache\runtime"
"%RUNTIME%\dependencies\python\python.exe" -m streamlit run app.py --global.developmentMode=false --server.address 127.0.0.1 --server.headless false --browser.serverAddress 127.0.0.1
:finish
if errorlevel 1 pause

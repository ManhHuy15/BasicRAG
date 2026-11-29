@echo off

:: Check command-line argument
if "%1"=="start" (
    goto start_api
) else if "%1"=="stop" (
    goto stop_api
) else (
    echo =========================================
    echo   Invalid command!
    echo   Usage: '.\rag start' or '.\rag stop'
    echo =========================================
    goto end
)

:start_api
echo =========================================
echo   Starting RAG API...
echo =========================================
call venv\Scripts\activate
:: Launch the server in a new window titled "RAG_API_SERVER"
start "RAG_API_SERVER" python app/main.py
echo Done! API has been started in a new window.
echo (You can continue working in this terminal)
goto end

:stop_api
echo =========================================
echo   Stopping RAG API...
echo =========================================
:: Find and terminate the process with window title "RAG_API_SERVER"
taskkill /FI "WINDOWTITLE eq RAG_API_SERVER*" /T /F >nul 2>&1
echo API stopped successfully!
goto end

:end
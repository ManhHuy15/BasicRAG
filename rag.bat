@echo off

:: Kiểm tra tham số người dùng nhập vào
if "%1"=="start" (
    goto start_api
) else if "%1"=="stop" (
    goto stop_api
) else (
    echo =========================================
    echo   Lenh khong hop le! 
    echo   Vui long dung: '.\rag start' hoac '.\rag stop'
    echo =========================================
    goto end
)

:start_api
echo =========================================
echo   Dang khoi chay RAG API...
echo =========================================
call venv\Scripts\activate
:: Lệnh start sẽ mở server ở một cửa sổ ẩn/mới có tên là "RAG_API_SERVER"
start "RAG_API_SERVER" python app/main.py
echo Xong! API da duoc bat va dang chay ở cửa sổ mới.
echo (Ban co the tiep tuc lam viec tai terminal nay)
goto end

:stop_api
echo =========================================
echo   Dang tat RAG API...
echo =========================================
:: Tìm và ép tắt (kill) đúng tiến trình có tên cửa sổ là "RAG_API_SERVER"
taskkill /FI "WINDOWTITLE eq RAG_API_SERVER*" /T /F >nul 2>&1
echo Da tat API thanh cong!
goto end

:end
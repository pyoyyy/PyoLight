@echo off
chcp 65001 > nul
setlocal
cd /d "%~dp0"

echo --------------------------------------------------
echo [1/3] 파이썬 환경 확인 중...
echo --------------------------------------------------

:: 1. Anaconda 파이썬 우선 확인
set "PYTHON_EXE=C:\Users\ziii\anaconda3\python.exe"
if not exist "%PYTHON_EXE%" (
    :: 2. 일반 python 명령 확인
    where python > nul 2>&1
    if %errorlevel% equ 0 (
        set "PYTHON_EXE=python"
    ) else (
        echo [오류] 파이썬을 찾을 수 없습니다. Anaconda가 설치되어 있는지 확인해 주세요.
        pause
        exit
    )
)

echo 사용 중인 파이썬: %PYTHON_EXE%
%PYTHON_EXE% --version

echo.
echo --------------------------------------------------
echo [2/3] 필수 패키지 설치 확인 중...
echo --------------------------------------------------
%PYTHON_EXE% -m pip install Flask pandas originpro openpyxl --quiet

echo.
echo --------------------------------------------------
echo [3/3] 에이전트 협업 시스템 가동 중...
echo --------------------------------------------------
echo * 잠시 후 자동으로 브라우저가 열립니다 (포트: 5001)
echo.

%PYTHON_EXE% app.py
if %errorlevel% neq 0 (
    echo.
    echo [오류 발생] 시스템이 비정상적으로 종료되었습니다.
    echo 아래 에러 메시지를 확인해 주세요.
    pause
)
pause

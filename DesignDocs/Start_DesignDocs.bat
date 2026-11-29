@echo off
setlocal
cd /d "%~dp0"
title Aeo DesignFlow

where py >nul 2>nul
if not errorlevel 1 (
    set "PYTHON=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python 3 was not found. Install Python 3.10 or newer and enable Add Python to PATH.
        pause
        exit /b 1
    )
    set "PYTHON=python"
)

%PYTHON% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo Python 3.10 or newer is required.
    pause
    exit /b 1
)

if not exist "designdocs.config.json" (
    if not exist "designdocs.config.example.json" (
        echo Cannot find the local configuration or its example.
        pause
        exit /b 1
    )
    copy /Y "designdocs.config.example.json" "designdocs.config.json" >nul
    echo Created designdocs.config.json from the example. Set llamaServer.executable and llamaServer.model before enabling automatic model startup.
)

%PYTHON% -c "import bs4, markdown_it" >nul 2>nul
if errorlevel 1 (
    echo Installing the Aeo DesignFlow Python dependencies...
    %PYTHON% -m pip install -r editor\requirements.txt
    if errorlevel 1 (
        echo Dependency installation failed.
        pause
        exit /b 1
    )
)

%PYTHON% editor\tools\start_workspace.py --project-root "%CD%"
if errorlevel 1 (
    echo.
    echo Aeo DesignFlow stopped with an error.
    pause
)
endlocal

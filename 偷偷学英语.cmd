@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m toutou_english %*
) else (
  python -m toutou_english %*
)
endlocal

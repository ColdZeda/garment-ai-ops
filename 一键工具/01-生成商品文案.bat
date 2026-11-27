@echo off
chcp 936 >nul
setlocal
title 1 - 生成商品文案
cd /d "%~dp0.."

set "PY=E:\c\conda3\python.exe"
if not exist "%PY%" set "PY=python"

echo ============================================================
echo    生成商品文案
echo    30 款商品 x 3 个位置 = 90 条，大约 1 分钟
echo ============================================================
echo.

if not exist "..\llm.env" (
  echo [停] 找不到密钥文件 llm.env
  echo.
  echo      它应该在：  garment-ai-ops\llm.env
  echo      也就是「仓库外面那一层」，和 repo 文件夹并排。
  echo      找到它再双击本文件。
  echo.
  pause
  exit /b 1
)

echo 正在生成，不要关这个窗口...
echo.
"%PY%" -m pipeline run --scenes title,bullets,detail --out "..\上新文案.xlsx"
if errorlevel 1 goto failed

echo.
echo ============================================================
echo    完成
echo    文件：上新文案.xlsx（在 garment-ai-ops 文件夹里）
echo ============================================================
echo.
if exist "..\上新文案.xlsx" start "" "..\上新文案.xlsx"
echo 打开后先看「汇总」那个工作表，看「失败」是不是 0。
echo.
pause
exit /b 0

:failed
echo.
echo ============================================================
echo    出错了
echo ============================================================
echo.
echo  1. 把上面这个窗口截图，发给技术同事。
echo  2. 不要自己改代码。
echo  3. 重跑不会重复花钱 —— 已经完成的条目会自动跳过。
echo.
pause
exit /b 1

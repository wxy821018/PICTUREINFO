@echo off
title 图片信息管理器
echo 启动图片信息管理器...
python main.py
if errorlevel 1 (
    echo.
    echo 程序运行出错! 请检查:
    echo 1. Python是否正确安装
    echo 2. 依赖包是否已安装 (运行 install.bat)
    echo 3. 是否有相关权限
    echo.
    pause
)



@echo off
echo 图片信息管理器 - 安装脚本
echo ================================

echo 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python! 请先安装Python 3.7或更高版本
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Python环境正常
echo.

echo 正在安装基础依赖包...
pip install Pillow piexif geopy requests

if errorlevel 1 (
    echo 错误: 基础依赖安装失败!
    pause
    exit /b 1
)

echo.
echo 正在安装图像识别依赖包(可能需要较长时间)...
echo 注意: 首次安装PaddleOCR会下载约100MB的模型文件

echo 步骤1: 安装OpenCV...
pip install "opencv-python>=4.5.0"

echo 步骤2: 安装PaddlePaddle...
pip install paddlepaddle

echo 步骤3: 安装PaddleOCR...
pip install paddleocr

if errorlevel 1 (
    echo.
    echo ⚠️ 图像识别功能安装遇到问题，尝试修复...
    echo 清理并重新安装...
    pip uninstall paddleocr paddlepaddle opencv-python -y
    pip install paddlepaddle -i https://pypi.tuna.tsinghua.edu.cn/simple/
    pip install paddleocr -i https://pypi.tuna.tsinghua.edu.cn/simple/
    
    if errorlevel 1 (
        echo.
        echo ❌ 图像识别功能安装失败，但程序仍可正常使用GPS功能
        echo.
        echo 故障排除建议:
        echo 1. 检查网络连接
        echo 2. 手动执行: pip install paddlepaddle paddleocr
        echo 3. 如问题持续，程序GPS功能仍可正常使用
    ) else (
        echo ✅ 图像识别功能安装成功！
    )
) else (
    echo ✅ 图像识别功能安装成功！
)

echo.
echo 安装完成! 
echo.
echo 功能说明:
echo - ✅ GPS位置识别: 自动搜索附近餐厅、景点
echo - ✅ 图像识别定位: 识别图片文字进行定位(新功能)
echo - ✅ 智能标签管理: 一键添加位置标签
echo.
echo 使用方法:
echo 1. 双击 run.bat 启动程序
echo 2. 或在命令行执行: python main.py
echo.
pause
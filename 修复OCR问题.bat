@echo off
echo PaddleOCR修复脚本
echo ==================

echo 正在修复PaddleOCR兼容性问题...
echo.

echo 步骤1: 卸载现有的有问题的包...
pip uninstall paddleocr paddlepaddle opencv-python -y

echo.
echo 步骤2: 清理pip缓存...
pip cache purge

echo.
echo 步骤3: 重新安装兼容版本...
echo 安装PaddlePaddle...
pip install paddlepaddle -i https://pypi.tuna.tsinghua.edu.cn/simple/

echo.
echo 安装OpenCV...
pip install "opencv-python>=4.5.0,<5.0.0" -i https://pypi.tuna.tsinghua.edu.cn/simple/

echo.
echo 安装PaddleOCR...
pip install paddleocr -i https://pypi.tuna.tsinghua.edu.cn/simple/

echo.
echo 测试OCR功能...
python -c "
try:
    from paddleocr import PaddleOCR
    ocr = PaddleOCR(lang='ch')
    print('✅ OCR引擎测试成功!')
except Exception as e:
    print(f'❌ OCR引擎测试失败: {e}')
    print('请尝试手动安装: pip install paddlepaddle paddleocr')
"

echo.
echo 修复完成！请重新启动程序测试图像识别功能。
echo.
pause


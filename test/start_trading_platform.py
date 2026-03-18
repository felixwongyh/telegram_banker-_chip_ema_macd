import os
import sys
import subprocess
import webbrowser
import time
import logging
from pathlib import Path

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def start_ibkr_connector():
    """启动IBKR API连接器"""
    try:
        # 获取当前脚本所在目录
        current_dir = Path(__file__).parent.absolute()
        
        # 构建ibkr_connector.py的路径
        connector_path = current_dir / "ibkr_connector.py"
        
        if not connector_path.exists():
            logger.error(f"找不到IBKR连接器: {connector_path}")
            return None
            
        # 启动IBKR连接器
        logger.info("正在启动IBKR API连接器...")
        process = subprocess.Popen([sys.executable, str(connector_path)], 
                                  stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,
                                  text=True)
        
        # 等待服务启动
        time.sleep(2)
        
        if process.poll() is not None:
            # 进程已结束，检查是否有错误
            stderr = process.stderr.read()
            if stderr:
                logger.error(f"启动IBKR连接器失败: {stderr}")
                return None
                
        logger.info("IBKR API连接器已启动")
        return process
    except Exception as e:
        logger.error(f"启动IBKR连接器时出错: {str(e)}")
        return None

def open_trading_platform():
    """打开量化交易平台网页"""
    try:
        # 获取当前脚本所在目录
        current_dir = Path(__file__).parent.absolute()
        
        # 构建quan.html的路径
        html_path = current_dir / "quan.html"
        
        if not html_path.exists():
            logger.error(f"找不到交易平台页面: {html_path}")
            return False
            
        # 打开浏览器
        logger.info("正在打开交易平台页面...")
        webbrowser.open(f"file://{html_path}")
        
        logger.info("交易平台页面已打开")
        return True
    except Exception as e:
        logger.error(f"打开交易平台页面时出错: {str(e)}")
        return False

def main():
    """主函数"""
    print("=== 自动量化交易平台启动工具 ===")
    print("1. 正在启动IBKR API连接器...")
    
    # 启动IBKR连接器
    connector_process = start_ibkr_connector()
    if not connector_process:
        print("启动IBKR API连接器失败，请检查日志")
        return
        
    print("2. 正在打开交易平台页面...")
    
    # 打开交易平台页面
    if not open_trading_platform():
        print("打开交易平台页面失败，请检查日志")
        # 关闭连接器进程
        if connector_process:
            connector_process.terminate()
        return
        
    print("\n=== 启动成功! ===")
    print("IBKR API连接器运行在: http://localhost:5000")
    print("交易平台页面已在浏览器中打开")
    print("\n按Ctrl+C停止服务...")
    
    try:
        # 保持程序运行，直到用户按Ctrl+C
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在关闭服务...")
        if connector_process:
            connector_process.terminate()
        print("服务已关闭")

if __name__ == "__main__":
    main()
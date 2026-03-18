import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import time
import os
import random
import requests
from fake_useragent import UserAgent

logger = logging.getLogger(__name__)

try:
    # 尝试导入yfinance库
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    logger.error("未安装yfinance库，请使用 pip install yfinance 安装")
    YFINANCE_AVAILABLE = False

class YFinanceDataProvider:
    """Yahoo Finance数据提供者，基于yfinance库获取股票数据"""
    
    def __init__(self, use_cache=True, cache_dir=None):
        """初始化Yahoo Finance数据提供者
        
        Args:
            use_cache: 是否使用缓存，默认为True
            cache_dir: 缓存目录，默认为None，会使用当前目录下的cache/yfinance目录
        """
        self.use_cache = use_cache
        self.ua = UserAgent()
        
        # 设置缓存目录
        if cache_dir is None:
            self.cache_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache', 'yfinance')
        else:
            self.cache_dir = cache_dir
            
        # 创建缓存目录
        if self.use_cache and not os.path.exists(self.cache_dir):
            try:
                os.makedirs(self.cache_dir)
                logger.info(f"创建Yahoo Finance数据缓存目录: {self.cache_dir}")
            except Exception as e:
                logger.warning(f"创建缓存目录失败: {str(e)}")
                self.use_cache = False
        
        # API调用计数和限制
        self.api_call_count = 0
        self.api_call_time = time.time()
        self.api_call_limit = 20  # 每分钟最多20次请求，Yahoo限制较严
        self.api_call_window = 60  # 60秒窗口期
        
        # 检查yfinance是否可用
        if not YFINANCE_AVAILABLE:
            logger.warning("yfinance库不可用，请安装后再使用")
    
    def _check_api_rate_limit(self):
        """检查API调用频率限制，并添加随机延迟以防止封锁"""
        current_time = time.time()
        time_diff = current_time - self.api_call_time
        
        # 如果在窗口期内已经调用了限制次数的API，则等待
        if time_diff < self.api_call_window and self.api_call_count >= self.api_call_limit:
            wait_time = self.api_call_window - time_diff + random.uniform(1, 5)
            logger.info(f"API调用频率接近限制，额外等待{wait_time:.2f}秒")
            time.sleep(wait_time)
            self.api_call_count = 0
            self.api_call_time = time.time()
        # 如果已经过了窗口期，重置计数器
        elif time_diff >= self.api_call_window:
            self.api_call_count = 0
            self.api_call_time = current_time
        
        # 增加API调用计数
        self.api_call_count += 1
        
        # 每次请求之间的随机延迟
        time.sleep(random.uniform(1.5, 3.5))
    
    def _convert_symbol(self, symbol):
        """转换股票代码为yfinance所需的格式
        
        Args:
            symbol: 原始股票代码，如AAPL, 9988.HK, 600519.SH, 000001.SZ
            
        Returns:
            str: 转换后的股票代码
        """
        # 如果已经是yfinance格式（包含.SS或.SZ或.HK）
        if any(ext in symbol.upper() for ext in ['.SS', '.SZ', '.HK']):
            return symbol.upper()
            
        # 处理美股（通常没有点或后缀）
        if '.' not in symbol:
            return symbol.upper()
            
        # 处理带后缀的代码
        code, market = symbol.split('.')
        market = market.upper()
        
        if market == 'HK':
            # 港股代码，yfinance格式通常是 9988.HK
            # 确保代码是4位或5位（补零）
            if len(code) < 4:
                code = code.zfill(4)
            return f"{code}.HK"
        elif market == 'SH':
            # 上海证券交易所，yfinance格式是 .SS
            return f"{code}.SS"
        elif market == 'SZ':
            # 深圳证券交易所，yfinance格式是 .SZ
            return f"{code}.SZ"
        else:
            return symbol.upper()
    
    def _get_cache_path(self, symbol, start_date, end_date):
        """获取缓存文件路径"""
        formatted_symbol = symbol.replace('.', '_')
        start_str = start_date.strftime('%Y%m%d') if isinstance(start_date, datetime) else start_date.replace('-', '')
        end_str = end_date.strftime('%Y%m%d') if isinstance(end_date, datetime) else end_date.replace('-', '')
        return os.path.join(self.cache_dir, f"{formatted_symbol}_{start_str}_{end_str}.csv")
    
    def _load_from_cache(self, symbol, start_date, end_date):
        """从缓存加载数据"""
        if not self.use_cache:
            return None
            
        cache_path = self._get_cache_path(symbol, start_date, end_date)
        if os.path.exists(cache_path):
            try:
                # 检查缓存文件的修改时间
                file_mtime = os.path.getmtime(cache_path)
                file_age = time.time() - file_mtime
                
                # 如果缓存文件不超过4小时，则使用缓存（yfinance数据更新较快）
                if file_age < 14400:  # 14400秒 = 4小时
                    df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
                    logger.info(f"从缓存加载 {symbol} 的数据")
                    return df
            except Exception as e:
                logger.warning(f"读取缓存失败: {str(e)}")
        
        return None
    
    def _save_to_cache(self, df, symbol, start_date, end_date):
        """保存数据到缓存"""
        if not self.use_cache or df is None or df.empty:
            return
            
        try:
            cache_path = self._get_cache_path(symbol, start_date, end_date)
            df.to_csv(cache_path)
            logger.info(f"已缓存 {symbol} 的数据到 {cache_path}")
        except Exception as e:
            logger.warning(f"保存缓存失败: {str(e)}")
    
    def fetch_stock_data(self, symbol, start_date=None, end_date=None):
        """获取股票历史数据
        
        Args:
            symbol: 股票代码
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            pandas.DataFrame: 股票历史数据
        """
        if not YFINANCE_AVAILABLE:
            logger.error("yfinance库不可用，无法获取数据")
            return None
        
        # 格式化日期
        if start_date is None:
            start_date_obj = datetime.now() - timedelta(days=365)
        elif isinstance(start_date, str):
            start_date_obj = datetime.strptime(start_date, '%Y-%m-%d')
        else:
            start_date_obj = start_date
            
        if end_date is None:
            end_date_obj = datetime.now()
        elif isinstance(end_date, str):
            end_date_obj = datetime.strptime(end_date, '%Y-%m-%d')
        else:
            end_date_obj = end_date
            
        start_str = start_date_obj.strftime('%Y-%m-%d')
        end_str = end_date_obj.strftime('%Y-%m-%d')
        
        # 尝试从缓存加载
        df = self._load_from_cache(symbol, start_str, end_str)
        if df is not None:
            return df
        
        # 转换股票代码
        yf_symbol = self._convert_symbol(symbol)
        
        # 检查API调用限制
        self._check_api_rate_limit()
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # yfinance 0.2.65+ 建议不要手动设置 requests session，
                # 除非使用 curl_cffi。它内部已经处理了防封锁逻辑。
                # 我们只需要提供 ticker 并下载即可。
                ticker = yf.Ticker(yf_symbol)
                df = ticker.history(start=start_str, end=end_str, interval="1d", auto_adjust=True)
                
                if df is not None and not df.empty:
                    # 标准化列名
                    df = self._standardize_columns(df)
                    # 缓存数据
                    self._save_to_cache(df, symbol, start_str, end_str)
                    return df
                else:
                    logger.warning(f"获取 {yf_symbol} 的数据为空 (尝试 {attempt+1}/{max_retries})")
                    time.sleep(2 * (attempt + 1)) # 指数退避
                    
            except Exception as e:
                logger.error(f"获取 {symbol} ({yf_symbol}) 的数据失败: {str(e)}")
                if "rate limit" in str(e).lower() or "429" in str(e):
                    wait_time = 60 * (attempt + 1)
                    logger.info(f"遇到API限制，等待{wait_time}秒后重试...")
                    time.sleep(wait_time)
                else:
                    time.sleep(2 * (attempt + 1))
        
        return None
    
    def _standardize_columns(self, df):
        """标准化数据列名"""
        # yfinance返回的列通常已经是 Open, High, Low, Close, Volume
        # 但我们要确保格式一致
        column_mapping = {
            'Open': 'Open',
            'High': 'High',
            'Low': 'Low',
            'Close': 'Close',
            'Volume': 'Volume',
            'Dividends': 'Dividends',
            'Stock Splits': 'StockSplits'
        }
        
        new_df = pd.DataFrame(index=df.index)
        for old_col, new_col in column_mapping.items():
            if old_col in df.columns:
                new_df[new_col] = df[old_col]
        
        # 确保必要的列存在
        required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        for col in required_columns:
            if col not in new_df.columns:
                logger.warning(f"标准化后的数据缺少必要的列: {col}")
        
        return new_df

# 创建全局实例
data_provider = YFinanceDataProvider()

def fetch_stock_data(symbol, start=None, end=None):
    """便捷函数，用于获取股票数据"""
    return data_provider.fetch_stock_data(symbol, start, end)
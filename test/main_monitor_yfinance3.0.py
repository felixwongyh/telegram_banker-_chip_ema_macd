import time
import logging
import sys
import json
import os
from datetime import datetime, timedelta
import pandas as pd
from macd_divergence_without_talib import MACDDivergenceStrategy
from tunnel_indicator import TunnelIndicator
from banker_chip_master import l1_chips_master_indicator
from notifier import send_telegram_message, send_telegram_photo
from config import TIME_FRAMES, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, CHECK_INTERVAL_MINUTES
from plotter import plot_stock, cleanup_old_charts
from akshare_data_provider import fetch_stock_data

# 股票列表文件路径
#STOCK_LIST_FILE = 'stock_list.json'
STOCK_LIST_FILE = os.path.join(os.path.dirname(__file__), 'stock_list.json')

def load_stock_list():
    """从文件加载股票列表"""
    if os.path.exists(STOCK_LIST_FILE):
        with open(STOCK_LIST_FILE, 'r') as f:
            return json.load(f)
    return []

# 配置日志
class UnicodeStreamHandler(logging.StreamHandler):
    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            stream.write(msg + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('monitor.log', encoding='utf-8'),
        UnicodeStreamHandler(sys.stdout)
    ]
)

# 设置pandas选项
pd.set_option('future.no_silent_downcasting', True)

class StockMonitor:
    def __init__(self):
        self.check_interval = CHECK_INTERVAL_MINUTES * 60  # 转换为秒
        self.stock_list = load_stock_list()
        self.strategies = {
            symbol: {
                timeframe: MACDDivergenceStrategy()
                for timeframe in TIME_FRAMES.keys()
            }
            for symbol in self.stock_list
        }
        self.tunnel_indicators = {
            symbol: {
                timeframe: TunnelIndicator()
                for timeframe in TIME_FRAMES.keys()
            }
            for symbol in self.stock_list
        }
        self.last_signals = {
            symbol: {
                timeframe: {'macd': None, 'tunnel': None, 'banker_chip': {'enter_long': None, 'short_term_entry': None, 'chips': None}}
                for timeframe in TIME_FRAMES.keys()
            }
            for symbol in self.stock_list
        }
        self.time_frames = TIME_FRAMES

    def update_stock_list(self):
        """更新股票列表"""
        new_stock_list = load_stock_list()
        if new_stock_list != self.stock_list:
            self.stock_list = new_stock_list
            # 更新策略和指标
            self.strategies = {
                symbol: {
                    timeframe: MACDDivergenceStrategy()
                    for timeframe in TIME_FRAMES.keys()
                }
                for symbol in self.stock_list
            }
            self.tunnel_indicators = {
                symbol: {
                    timeframe: TunnelIndicator()
                    for timeframe in TIME_FRAMES.keys()
                }
                for symbol in self.stock_list
            }
            self.last_signals = {
                symbol: {
                    timeframe: {'macd': None, 'tunnel': None, 'banker_chip': {'enter_long': None, 'short_term_entry': None, 'chips': None}}
                    for timeframe in TIME_FRAMES.keys()
                }
                for symbol in self.stock_list
            }
            logging.info(f"股票列表已更新: {self.stock_list}")

    def fetch_and_analyze(self, symbol):
        try:
            for timeframe, config in self.time_frames.items():
                strategy = self.strategies[symbol][timeframe]
                tunnel_indicator = self.tunnel_indicators[symbol][timeframe]

                # 获取数据
                end_date = datetime.now()
                period_days = int(config['period'].replace('d', ''))
                start_date = end_date - pd.Timedelta(days=period_days)
                
                try:
                    # 使用yfinance获取数据
                    logging.info(f"使用yfinance获取{symbol}的数据，时间范围：{start_date}到{end_date}")
                    stock_data = fetch_stock_data(symbol, start=start_date, end=end_date)
                    
                    if stock_data is None or stock_data.empty:
                        logging.error(f"yfinance获取{symbol}数据失败，尝试使用原始方法获取")
                        # 如果获取失败，回退到原始方法
                        strategy.fetch_data(symbol, start=start_date, end=end_date)
                    else:
                        # 使用获取到的数据
                        strategy.data = stock_data
                        logging.info(f"成功使用yfinance获取{symbol}数据，共{len(stock_data)}条记录")
                except Exception as e:
                    logging.error(f"使用yfinance获取{symbol}数据时出错: {str(e)}，尝试使用原始方法")
                    # 出错时回退到原始方法
                    strategy.fetch_data(symbol, start=start_date, end=end_date)

                # 计算MACD信号
                strategy.calculate_macd()
                signals = strategy.calculate_signals()
                latest_macd_signal = signals.iloc[-1]['signal']

                # 计算隧道指标信号
                tunnel_results = tunnel_indicator.calculate(strategy.data)
                has_tunnel_signal, tunnel_signal_desc = tunnel_indicator.detect_signals(strategy.data, tunnel_results)
                
                # 计算筹码主控指标
                # 准备数据 - 确保列名匹配banker_chip_master需要的格式
                data_for_banker = strategy.data.copy()
                data_for_banker.columns = [col.lower() for col in data_for_banker.columns]
                if 'low' not in data_for_banker.columns and 'Low' in strategy.data.columns:
                    data_for_banker['low'] = strategy.data['Low']
                if 'close' not in data_for_banker.columns and 'Close' in strategy.data.columns:
                    data_for_banker['close'] = strategy.data['Close']
                if 'open' not in data_for_banker.columns and 'Open' in strategy.data.columns:
                    data_for_banker['open'] = strategy.data['Open']
                if 'volume' not in data_for_banker.columns and 'Volume' in strategy.data.columns:
                    data_for_banker['volume'] = strategy.data['Volume']
                
                # 计算筹码主控指标
                banker_results = l1_chips_master_indicator(data_for_banker)
                latest_banker_signals = {
                    'enter_long': banker_results['enter_long'].iloc[-1],
                    'short_term_entry': banker_results['short_term_entry'].iloc[-1],
                    'chips': banker_results['chips'].iloc[-1]
                }

                # 检查信号变化
                signal_changed = (
                    latest_macd_signal != self.last_signals[symbol][timeframe]['macd'] or
                    has_tunnel_signal != self.last_signals[symbol][timeframe]['tunnel'] or
                    latest_banker_signals['enter_long'] != self.last_signals[symbol][timeframe]['banker_chip']['enter_long'] or
                    latest_banker_signals['short_term_entry'] != self.last_signals[symbol][timeframe]['banker_chip']['short_term_entry'] or
                    (latest_banker_signals['chips'] > 2.0) != (self.last_signals[symbol][timeframe]['banker_chip']['chips'] > 2.0 if self.last_signals[symbol][timeframe]['banker_chip']['chips'] is not None else False)
                )

                # 更新最新信号
                self.last_signals[symbol][timeframe]['macd'] = latest_macd_signal
                self.last_signals[symbol][timeframe]['tunnel'] = has_tunnel_signal
                self.last_signals[symbol][timeframe]['banker_chip'] = latest_banker_signals

                # 如果出现任何信号，发送通知
                has_banker_signal = latest_banker_signals['enter_long'] or latest_banker_signals['short_term_entry'] or latest_banker_signals['chips'] > 2.0
                if signal_changed and (latest_macd_signal != 0 or has_tunnel_signal or has_banker_signal):
                    self.send_notification(symbol, timeframe, latest_macd_signal, has_tunnel_signal,
                                         tunnel_signal_desc, strategy, tunnel_results, banker_results=banker_results)

        except Exception as e:
            logging.error(f"处理 {symbol} 时发生错误: {str(e)}")
            import traceback
            logging.error(traceback.format_exc())
            
            # 处理API限制错误
            if "rate limit" in str(e).lower() or "频率限制" in str(e) or "api limit" in str(e).lower():
                wait_time = 60  # 等待60秒
                logging.info(f"遇到API限制，等待{wait_time}秒后继续...")
                time.sleep(wait_time)
                # 重试
                try:
                    logging.info(f"重试处理 {symbol}")
                    self.fetch_and_analyze(symbol)
                except Exception as retry_error:
                    logging.error(f"重试处理 {symbol} 时发生错误: {str(retry_error)}")
                    logging.error(traceback.format_exc())

    def send_notification(self, symbol, timeframe, macd_signal, tunnel_signal, tunnel_desc, strategy, tunnel_results, banker_results=None):
        # 构建信号描述
        signal_parts = []
        
        if macd_signal == 1:
            signal_parts.append("MACD抄底信号")
        elif macd_signal == -1:
            signal_parts.append("MACD卖出信号")
            
        if tunnel_signal:
            signal_parts.append(f"隧道指标信号: {tunnel_desc}")
            
        # 添加筹码主控信号
        if banker_results is not None:
            last_row = banker_results.iloc[-1]
            if last_row['enter_long']:
                signal_parts.append("筹码主控: 机构买入信号")
            if last_row['short_term_entry']:
                signal_parts.append("筹码主控: 短期投资者信号")
            if last_row['chips'] > 2.0:
                signal_parts.append("筹码主控: 筹码积累")
            
        signal_type = " | ".join(signal_parts)
        
        # 获取当前数据
        current_price = strategy.data['Close'].iloc[-1]
        current_macd = strategy.data['macd'].iloc[-1]
        
        # 在生成图表前，将隧道数据添加到 strategy.data 中
        for tunnel_name in ['tunnel1', 'tunnel2', 'tunnel3', 'tunnel4']:
            strategy.data[f"{tunnel_name}_upper"] = tunnel_results[tunnel_name]['upper']
            strategy.data[f"{tunnel_name}_lower"] = tunnel_results[tunnel_name]['lower']
    
        # 合并 banker_results 数据
        if banker_results is not None:
            # 打印调试信息
            print("Banker Results columns:", banker_results.columns.tolist())
            print("Strategy Data columns before merge:", strategy.data.columns.tolist())
            
            # 确保索引对齐
            banker_results.index = pd.to_datetime(banker_results.index)
            strategy.data.index = pd.to_datetime(strategy.data.index)
            
            # 合并数据
            strategy.data = strategy.data.join(banker_results[['chips', 'institutional_signal', 
                                                             'institutional_build', 'short_term_signal']], 
                                             how='left')
            
            print("Strategy Data columns after merge:", strategy.data.columns.tolist())
        
        # 生成图表
        chart_path = plot_stock(strategy.data, symbol, macd_signal)
        
        # 构建消息
        message = (
            f"<b>{symbol} ({timeframe})</b> 📊出现信号！\n"
            f"信号类型: {signal_type}\n"
            f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"当前价格: ${current_price:.2f}\n"
            f"当前MACD: {current_macd:.4f}\n"
            f"隧道指标:\n"
            f"Tunnel1: {tunnel_results['tunnel1']['upper']:.2f} / {tunnel_results['tunnel1']['lower']:.2f}\n"
            f"Tunnel2: {tunnel_results['tunnel2']['upper']:.2f} / {tunnel_results['tunnel2']['lower']:.2f}\n"
            f"Tunnel3: {tunnel_results['tunnel3']['upper']:.2f} / {tunnel_results['tunnel3']['lower']:.2f}\n"
            f"Tunnel4: {tunnel_results['tunnel4']['upper']:.2f} / {tunnel_results['tunnel4']['lower']:.2f}"
        )
        
        # 添加筹码主控指标信息
        if banker_results is not None:
            last_row = banker_results.iloc[-1]
            banker_info = (
                f"\n\n筹码主控指标:\n"
                f"机构信号: {last_row['institutional_signal']:.4f} (阈值: 0.3)\n"
                f"机构建仓: {last_row['institutional_build']:.4f}\n"
                f"短期投资者信号: {last_row['short_term_signal']:.4f}\n"
                f"筹码积累: {last_row['chips']:.4f} (阈值: 2.0)\n"
                f"状态: {last_row['chips_accum_text']}"
            )
            message += banker_info
        
        try:
            # 发送消息和图表
            send_telegram_message(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, message)
            send_telegram_photo(TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, chart_path, caption=message)
            logging.info(f"已发送 {symbol} ({timeframe}) 的信号通知: {signal_type}")
        except Exception as e:
            logging.error(f"发送通知失败: {str(e)}")

    def run(self):
        logging.info(f"开始监控股票")
        logging.info(f"检查间隔: {CHECK_INTERVAL_MINUTES} 分钟")

        # 立即执行一次检查
        logging.info("执行首次检查...")
        try:
            # 更新股票列表
            self.update_stock_list()
            logging.info(f"当前监控的股票列表: {self.stock_list}")

            if not self.stock_list:
                logging.error("股票列表为空，请检查 stock_list.json 文件")
                return

            for symbol in self.stock_list:
                logging.info(f"正在处理股票: {symbol}")
                try:
                    self.fetch_and_analyze(symbol)
                except Exception as e:
                    logging.error(f"处理 {symbol} 时发生错误: {str(e)}")
                    # 如果遇到速率限制错误，等待更长时间
                    if "YFRateLimitError" in str(e) or "rate limit" in str(e).lower() or "频率限制" in str(e) or "api limit" in str(e).lower():
                        wait_time = 60  # 等待60秒
                        logging.info(f"遇到API限制，等待{wait_time}秒后继续...")
                        time.sleep(wait_time)
                    continue

            # 清理旧图表
            cleanup_old_charts()
            logging.info("首次检查完成")
        except KeyboardInterrupt:
            logging.info("收到退出信号，正在停止监控...")
            sys.exit(0)
        except Exception as e:
            logging.error(f"首次检查发生错误: {str(e)}")
            logging.info("等待60秒后重试...")
            time.sleep(60)

        # 开始定时检查循环
        try:
            while True:
                try:
                    logging.info("开始新一轮检查...")
                    # 更新股票列表
                    self.update_stock_list()
                    logging.info(f"当前监控的股票列表: {self.stock_list}")

                    if not self.stock_list:
                        logging.error("股票列表为空，请检查 stock_list.json 文件")
                        time.sleep(60)
                        continue

                    for symbol in self.stock_list:
                        logging.info(f"正在处理股票: {symbol}")
                        try:
                            self.fetch_and_analyze(symbol)
                        except Exception as e:
                            logging.error(f"处理 {symbol} 时发生错误: {str(e)}")
                            # 如果遇到速率限制错误，等待更长时间
                            if "YFRateLimitError" in str(e) or "rate limit" in str(e).lower() or "频率限制" in str(e) or "api limit" in str(e).lower():
                                wait_time = 60  # 等待60秒
                                logging.info(f"遇到API限制，等待{wait_time}秒后继续...")
                                time.sleep(wait_time)
                            continue

                    # 清理旧图表
                    cleanup_old_charts()
                    
                    # 在每次完整循环后等待
                    logging.info(f"完成一轮检查，等待 {CHECK_INTERVAL_MINUTES} 分钟后继续...")
                    time.sleep(self.check_interval)
                    
                except Exception as e:
                    logging.error(f"监控循环发生错误: {str(e)}")
                    logging.info("等待60秒后重试...")
                    time.sleep(60)  # 发生错误时等待1分钟后重试
        except KeyboardInterrupt:
            logging.info("收到退出信号，正在停止监控...")
            sys.exit(0)

def main():
    # 创建监控器实例
    monitor = StockMonitor()

    # 开始监控
    monitor.run()

if __name__ == "__main__":
    main()
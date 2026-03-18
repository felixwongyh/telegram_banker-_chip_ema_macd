# plotter.py

import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import pandas as pd
import os
from datetime import datetime, timedelta

def plot_stock(data, symbol, macd_signal):
    """生成三段式股票分析图表"""
    import matplotlib.pyplot as plt
    from mplfinance.original_flavor import candlestick_ohlc
    import matplotlib.dates as mpdates
    import numpy as np
    import os
    
    # 设置中文字体
    plt.rcParams['font.sans-serif'] = ['SimHei']
    plt.rcParams['axes.unicode_minus'] = False
    
    # 创建三个子图，设置高度比例
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(15, 12), 
                                       gridspec_kw={'height_ratios': [2, 1, 1]})
    
    # 1. 股价走势图（顶部）- 蜡烛图和隧道指标
    # 准备OHLC数据
    ohlc = data[['Open', 'High', 'Low', 'Close']].copy()
    ohlc.index = mpdates.date2num(ohlc.index)
    ohlc = ohlc.reset_index()
    
    # 绘制蜡烛图
    candlestick_ohlc(ax1, ohlc.values, width=0.6, 
                     colorup='#26A69A',    # 上涨为绿色
                     colordown='#EF5350',  # 下跌为红色
                     alpha=1)
    
    # 绘制隧道指标
    tunnel_names = ['tunnel1', 'tunnel2', 'tunnel3', 'tunnel4']
    colors = ['#FF9800', '#2196F3', '#4CAF50', '#9C27B0']  # 不同隧道的颜色
    
    for tunnel_name, color in zip(tunnel_names, colors):
        if f"{tunnel_name}_upper" in data.columns and f"{tunnel_name}_lower" in data.columns:
            ax1.plot(data.index, data[f"{tunnel_name}_upper"], 
                    color=color, linestyle='--', alpha=0.7, 
                    label=f'{tunnel_name.capitalize()} Upper')
            ax1.plot(data.index, data[f"{tunnel_name}_lower"], 
                    color=color, linestyle='--', alpha=0.7, 
                    label=f'{tunnel_name.capitalize()} Lower')
            # 填充隧道区域
            ax1.fill_between(data.index, 
                           data[f"{tunnel_name}_upper"], 
                           data[f"{tunnel_name}_lower"], 
                           color=color, alpha=0.1)
    
    # 设置 x 轴为日期格式
    ax1.xaxis.set_major_formatter(mpdates.DateFormatter('%Y-%m-%d'))
    ax1.xaxis.set_major_locator(mpdates.AutoDateLocator())
    
    ax1.set_title(f'{symbol} 股票走势与隧道指标', fontsize=12, pad=10)
    ax1.grid(True, linestyle='--', alpha=0.3)
    ax1.legend(loc='upper left', ncol=2)
    
    # 旋转 x 轴标签以防重叠
    plt.setp(ax1.get_xticklabels(), rotation=45, ha='right')
    
    # 2. MACD背离（中部）
    # 计算MACD柱状图的颜色
    macd_colors = ['#26A69A' if x >= 0 else '#EF5350' for x in data['macd']]  # 绿色正值，红色负值
    ax2.bar(data.index, data['macd'], color=macd_colors, label='MACD柱', alpha=0.6)
    ax2.plot(data.index, data['diff'], label='DIFF', color='#2962FF', linewidth=1)
    ax2.plot(data.index, data['dea'], label='DEA', color='#FF6D00', linewidth=1)
    ax2.axhline(y=0, color='gray', linestyle='--', alpha=0.3)
    
    # MACD买卖点标记
    if macd_signal != 0 and len(data) > 0:
        last_date = data.index[-1]
        last_macd = data['macd'].iloc[-1]
        if macd_signal == 1:  # 买入信号
            ax2.scatter(last_date, last_macd, 
                       marker='^', color='#26A69A', s=100, label='买入信号')  # 使用相同的绿色
        elif macd_signal == -1:  # 卖出信号
            ax2.scatter(last_date, last_macd, 
                       marker='v', color='#EF5350', s=100, label='卖出信号')  # 使用相同的红色
    
    ax2.set_title('MACD指标', fontsize=12, pad=10)
    ax2.grid(True, linestyle='--', alpha=0.3)
    ax2.legend(loc='upper left')
    
    # 3. 筹码分布指标（底部）
    if 'chips' in data.columns:
        # 确保数据为数值类型
        data['chips'] = pd.to_numeric(data['chips'], errors='coerce')
        
        # 设置柱状图颜色
        chips_colors = ['#26A69A' if x >= 2.0 else '#EF5350' for x in data['chips']]
        ax3.bar(data.index, data['chips'], 
                color=chips_colors, label='筹码分布', alpha=0.6)
        ax3.axhline(y=2.0, color='#EF5350', linestyle='--', 
                   alpha=0.5, label='筹码阈值(2.0)')
    
    if 'institutional_signal' in data.columns:
        data['institutional_signal'] = pd.to_numeric(data['institutional_signal'], errors='coerce')
        # 使用较窄的柱状图显示机构信号
        ax3.bar(data.index, data['institutional_signal'], 
                width=0.4, color='#673AB7', label='机构信号', alpha=0.4)
        ax3.axhline(y=0.3, color='#26A69A', linestyle='--', 
                   alpha=0.5, label='机构信号阈值(0.3)')
    
    if 'institutional_build' in data.columns:
        data['institutional_build'] = pd.to_numeric(data['institutional_build'], errors='coerce')
        # 使用较窄的柱状图显示机构建仓
        ax3.bar(data.index, data['institutional_build'], 
                width=0.3, color='#2196F3', label='机构建仓', alpha=0.4)
    
    if 'short_term_signal' in data.columns:
        data['short_term_signal'] = pd.to_numeric(data['short_term_signal'], errors='coerce')
        # 使用较窄的柱状图显示短期信号
        ax3.bar(data.index, data['short_term_signal'], 
                width=0.2, color='#4CAF50', label='短期信号', alpha=0.4)
    
    ax3.set_title('筹码分布指标', fontsize=12, pad=10)
    ax3.grid(True, linestyle='--', alpha=0.3)
    ax3.legend(loc='upper left', ncol=2)
    ax3.set_ylabel('信号强度')
    
    # 调整布局
    plt.tight_layout()
    
    # 确保charts目录存在
    if not os.path.exists('charts'):
        os.makedirs('charts')
    
    # 保存图表
    import time
    chart_path = f"charts/{symbol}_{int(time.time())}.png"
    plt.savefig(chart_path, dpi=300, bbox_inches='tight')
    plt.close()
    
    return chart_path

def cleanup_old_charts():
    # 删除一天前的图表
    charts_dir = 'charts'
    if os.path.exists(charts_dir):
        now = datetime.now()
        for filename in os.listdir(charts_dir):
            if filename.endswith('.png'):
                file_path = os.path.join(charts_dir, filename)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                if now - file_time > timedelta(days=1):
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        print(f"Error removing old chart {filename}: {str(e)}")

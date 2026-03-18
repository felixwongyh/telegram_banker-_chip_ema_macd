import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl

# 设置matplotlib支持中文显示
def set_chinese_font():
    """设置matplotlib支持中文字体"""
    # 检查系统中文字体
    font_list = ['Microsoft YaHei', 'SimHei', 'SimSun', 'NSimSun', 'FangSong']
    
    # 设置全局字体配置
    mpl.rcParams['font.sans-serif'] = font_list + ['DejaVu Sans']
    mpl.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
    mpl.rcParams['font.family'] = 'sans-serif'  # 使用无衬线字体族
    
    # 创建字体属性对象，用于后续设置
    global chinese_font_prop
    chinese_font_prop = mpl.font_manager.FontProperties(family=mpl.rcParams['font.sans-serif'][0])
    
    print(f"设置中文字体: {mpl.rcParams['font.sans-serif'][0]}")
    print(f"当前使用的字体族: {mpl.rcParams['font.family']}")

# 初始化中文字体设置
set_chinese_font()

# === Helper Functions ===
def reference_value(values, length):
    """
    Replicates Pine Script's reference_value function.
    Returns the most recent non-NaN value within the specified length.
    """
    ref_val = np.nan
    if length >= 1:
        for i in range(min(length, len(values))):
            if pd.isna(ref_val) and not pd.isna(values.iloc[i]):
                ref_val = values.iloc[i]
    return ref_val

def ta_sma(series, length):
    """Simple Moving Average."""
    return series.rolling(window=length, min_periods=1).mean()

def ta_ema(series, length):
    """Exponential Moving Average."""
    return series.ewm(span=length, adjust=False, min_periods=1).mean()

def ta_lowest(series, length):
    """Lowest value over a specified period."""
    return series.rolling(window=length, min_periods=1).min()

def ta_highest(series, length):
    """Highest value over a specified period."""
    return series.rolling(window=length, min_periods=1).max()

def ta_sum(series, length):
    """Sum over a specified period."""
    return series.rolling(window=length, min_periods=1).sum()

# === L1 Banker Move Calculation ===
def calculate_institutional_and_short_term_signals(low, close, open_, volume):
    """
    Calculates L1 Banker Move signals: institutional_signal, institutional_build, short_term_investor_signal.
    """
    # Previous low (shift by 1)
    prev_low = low.shift(1)
    
    # Price change ratio
    price_change_abs = np.abs(low - prev_low)
    price_change_max = np.maximum(low - prev_low, 0)
    sma_abs = ta_sma(price_change_abs, 3)
    sma_max = ta_sma(price_change_max, 3)
    price_change_ratio = (sma_abs / sma_max * 100).replace([np.inf, -np.inf], 0)
    
    # Smoothed price change
    condition = close * 1.2
    # 将numpy数组转换为pandas Series以使用ewm方法
    price_change_values = np.where(condition, price_change_ratio * 10, price_change_ratio / 10)
    price_change_series = pd.Series(price_change_values, index=close.index)
    smoothed_price_change = ta_ema(price_change_series, 3)
    
    # Lowest low and highest smoothed change
    lowest_low_38 = ta_lowest(low, 38)
    highest_smoothed_change_38 = ta_highest(smoothed_price_change, 38)
    lowest_1 = ta_lowest(low, 90)
    
    # Long-term signal
    long_term_signal = np.where(lowest_1.notna(), 1, 0)
    
    # Institutional signal
    inst_condition = low <= lowest_low_38
    # 将numpy数组转换为pandas Series
    inst_values = np.where(inst_condition, (smoothed_price_change + highest_smoothed_change_38 * 2) / 2, 0)
    inst_series = pd.Series(inst_values, index=low.index)
    institutional_signal = ta_ema(inst_series, 3) / 618 * long_term_signal
    
    # Institutional build
    lowest_2 = ta_lowest(low, 30)
    sma_1 = ta_sma(np.abs(low - prev_low), 30)
    sma_2 = ta_sma(np.maximum(low - prev_low, 0), 30)
    # 将numpy数组转换为pandas Series
    build_values = np.where(low <= lowest_2, sma_1 / sma_2, 0)
    build_series = pd.Series(build_values, index=low.index)
    institutional_build = ta_ema(build_series, 3) * 10
    institutional_build = institutional_build.replace([np.inf, -np.inf], 0)
    
    # Short-term investor signal
    sma_5 = ta_sma(close, 5)
    sma_10 = ta_sma(close, 10)
    sma_30 = ta_sma(close, 30)
    volume_weighted_price_28 = ta_sum(close * volume * 100, 28) / ta_sum(volume * 100, 28)
    ema_diff_5_10 = ta_ema(close, 5) - ta_ema(close, 10)
    ema_diff_5_10_smoothed = ta_ema(ema_diff_5_10, 9)
    ema_diff_change_5_10_smoothed = ema_diff_5_10_smoothed - ema_diff_5_10_smoothed.shift(1)
    ema_diff_change_5_10 = ema_diff_5_10 - ema_diff_5_10.shift(1)
    
    # 确保所有条件都是有效的布尔值
    short_term_condition = (
        (open_ <= sma_5) &
        (open_ <= sma_10) &
        (open_ <= sma_30) &
        (close >= sma_5) &
        (close >= volume_weighted_price_28) &
        (ema_diff_change_5_10_smoothed > 0) &
        (ema_diff_change_5_10 > 0)
    )
    # 将numpy数组转换为pandas Series
    short_term_values = np.where(short_term_condition, -10, 0)
    short_term_investor_signal = pd.Series(short_term_values, index=close.index)
    
    return institutional_signal, institutional_build, short_term_investor_signal

# === Chips Master Calculation ===
def calculate_chips_master(low, close, volume):
    """
    Calculates Chips Master indicator.
    """
    # DMA function
    def DMA(X, Y, Z):
        alpha = Z / Y
        D = pd.Series(0.0, index=X.index)
        M = pd.Series(0.0, index=X.index)
        A = pd.Series(np.nan, index=X.index)
        
        for i in range(1, len(X)):
            if not pd.isna(X.iloc[i - Y]):
                D.iloc[i] = D.iloc[i - 1] - X.iloc[i - Y] + X.iloc[i]
                M.iloc[i] = D.iloc[i] / Y
            if pd.isna(A.iloc[i - 1]):
                A.iloc[i] = Z
            else:
                A.iloc[i] = alpha * X.iloc[i] + (1 - alpha) * A.iloc[i - 1]
        return A
    
    x_nu = np.abs(low.diff())
    x_de = np.maximum(low.diff(), 0)
    loss = DMA(x_nu, 3, 1)
    gain = DMA(x_de, 3, 1)
    cm1 = loss / gain
    cm1 = cm1.replace([np.inf, -np.inf], 0)
    # 确保条件是布尔值
    condition = close > 0  # 简单条件，只要价格大于0
    cm2 = np.where(condition, cm1 * 10, cm1 / 10)
    # 已经转换为Series，直接使用
    cm3 = ta_ema(pd.Series(cm2, index=low.index), 5)
    cm4 = ta_lowest(low, 30)
    cm5 = ta_highest(cm3, 30)
    cm6 = np.where(ta_lowest(low, 60).notna(), 1, 0)
    # 确保条件比较是有效的
    cm7 = np.where(low <= cm4, (cm3 + cm5 * 2) / 2, 0)
    # 转换为Series后使用ta_ema
    cm7_series = pd.Series(cm7, index=low.index)
    cm8 = 10 * ta_ema(cm7_series, 3) / 618 * cm6
    chips = np.where(volume > 0, cm8, 0)
    
    return pd.Series(chips, index=low.index)

# === Main Function to Process Data ===
def l1_chips_master_indicator(df, show_l1=True, show_chips=True, show_table=True):
    """
    Main function to compute L1 + Chips Master indicators.
    Input: DataFrame with columns 'low', 'close', 'open', 'volume'
    Returns: DataFrame with computed signals
    """
    # Initialize result DataFrame
    result = df.copy()
    
    # L1 Banker Move
    if show_l1:
        institutional_signal, institutional_build, short_term_signal = calculate_institutional_and_short_term_signals(
            df['low'], df['close'], df['open'], df['volume']
        )
        result['institutional_signal'] = institutional_signal
        result['institutional_build'] = institutional_build
        result['short_term_signal'] = short_term_signal
        result['enter_long'] = institutional_signal > 0.3
        result['short_term_entry'] = short_term_signal < 0
    else:
        result['institutional_signal'] = np.nan
        result['institutional_build'] = np.nan
        result['short_term_signal'] = np.nan
        result['enter_long'] = False
        result['short_term_entry'] = False
    
    # Chips Master
    if show_chips:
        result['chips'] = calculate_chips_master(df['low'], df['close'], df['volume'])
    else:
        result['chips'] = np.nan
    
    # Table-like output for Chips Master
    if show_table:
        result['chips_accum_text'] = np.where(result['chips'] > 2.0, 'Accumulation', 'No Alert')
    
    return result

# === Visualization Function ===
def plot_indicators(result, show_l1=True, show_chips=True, show_table=True):
    """
    绘制指标信号和标记。
    """
    # 确保中文字体设置生效
    set_chinese_font()
    
    # 创建两个子图：上面是价格，下面是指标
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), gridspec_kw={'height_ratios': [2, 1]})
    
    # 绘制价格图表
    ax1.plot(result.index, result['close'], color='black', linewidth=1, label='价格')
    ax1.set_title('股票价格', fontproperties=chinese_font_prop)
    ax1.set_ylabel('价格', fontproperties=chinese_font_prop)
    ax1.grid(True)
    ax1.legend(loc='upper left', prop=chinese_font_prop)
    
    # 在价格图上标记信号
    if show_l1:
        # 标记机构买入信号
        enter_long = result[result['enter_long']]
        if not enter_long.empty:
            ax1.scatter(enter_long.index, enter_long['close'], color='green', marker='^', s=100, label='机构买入信号')
        
        # 标记短期投资者信号
        short_term_entry = result[result['short_term_entry']]
        if not short_term_entry.empty:
            ax1.scatter(short_term_entry.index, short_term_entry['close'], color='red', marker='v', s=100, label='短期投资者信号')
            
        # 重新设置图例，确保中文字体正确显示
        handles, labels = ax1.get_legend_handles_labels()
        ax1.legend(handles, labels, loc='upper left', prop=chinese_font_prop)
    
    # 绘制指标信号
    if show_l1:
        ax2.bar(result.index, result['institutional_signal'].fillna(0), color='red', alpha=0.3, label='机构信号')
        ax2.bar(result.index, result['institutional_build'].fillna(0), color='blue', alpha=0.3, label='机构建仓')
        ax2.bar(result.index, result['short_term_signal'].fillna(0), color='green', alpha=0.3, label='短期投资者信号')
    
    # 绘制筹码主控
    if show_chips:
        chips = result['chips']
        # 使用不同颜色区分筹码积累强度
        colors = np.where(chips > 2.0, 'yellow', np.where(chips > 1.0, 'orange', 'gray'))
        ax2.bar(result.index, chips.fillna(0), color=colors, alpha=0.5, label='筹码积累')
    
    ax2.axhline(0, color='black', linestyle='-', linewidth=1)
    ax2.axhline(2.0, color='red', linestyle='--', linewidth=1, label='筹码积累阈值')
    ax2.axhline(0.3, color='green', linestyle='--', linewidth=1, label='机构信号阈值')
    
    # 重新设置图例，确保中文字体正确显示
    handles, labels = ax2.get_legend_handles_labels()
    ax2.legend(handles, labels, loc='upper left', prop=chinese_font_prop)
    ax2.set_title('L1 + 筹码主控指标', fontproperties=chinese_font_prop)
    ax2.set_xlabel('日期', fontproperties=chinese_font_prop)
    ax2.set_ylabel('信号值', fontproperties=chinese_font_prop)
    ax2.grid(True)
    
    # 调整布局
    plt.tight_layout()
    plt.show()
    
    # 显示表格式信息
    if show_table:
        last_row = result.iloc[-1]
        print("筹码主控状态:")
        print(f"筹码主控: {last_row['chips_accum_text']}")
        
        # 显示当前信号状态
        signals = []
        if last_row['enter_long']:
            signals.append("机构买入信号 (是)")
        else:
            signals.append("机构买入信号 (否)")
            
        if last_row['short_term_entry']:
            signals.append("短期投资者信号 (是)")
        else:
            signals.append("短期投资者信号 (否)")
            
        if last_row['chips'] > 2.0:
            signals.append("筹码积累 (是)")
        else:
            signals.append("筹码积累 (否)")
            
        print("\n当前信号状态:")
        for signal in signals:
            print(f"- {signal}")

# === 获取股票数据函数 ===
def get_stock_data(symbol, start="2023-01-01", end=None):
    """
    获取指定股票的历史数据
    """
    import yfinance as yf
    from datetime import datetime
    
    # 如果没有指定结束日期，使用当前日期
    if end is None:
        end = datetime.now().strftime("%Y-%m-%d")
    
    # 获取股票数据
    stock = yf.Ticker(symbol)
    df = stock.history(start=start, end=end)
    
    # 确保列名小写，以匹配我们的函数
    df.columns = [col.lower() for col in df.columns]
    
    # 重命名一些列以匹配我们的函数需要
    if 'adj close' in df.columns:
        df.rename(columns={'adj close': 'close'}, inplace=True)
    
    return df

# === Example Usage ===
if __name__ == "__main__":
    # 获取股票数据并分析
    def test_stock(symbol, start="2023-01-01", end=None):
        print(f"获取{symbol}股票数据，从{start}到{end if end else '现在'}")
        try:
            # 检查yfinance是否已安装
            try:
                import yfinance as yf
            except ImportError:
                print("需要安装yfinance库，正在安装...")
                import subprocess
                subprocess.check_call([sys.executable, "-m", "pip", "install", "yfinance"])
                import yfinance as yf
                print("yfinance安装成功")
            
            # 获取股票数据
            stock_data = get_stock_data(symbol, start, end)
            
            if stock_data.empty:
                print(f"未能获取到{symbol}的数据，请检查股票代码是否正确或尝试不同的日期范围")
                return
                
            print(f"获取到{len(stock_data)}条数据")
            print("\n数据样本:")
            print(stock_data.head())
            
            # 计算指标
            print("\n计算技术指标...")
            result = l1_chips_master_indicator(stock_data, show_l1=True, show_chips=True, show_table=True)
            
            # 绘制结果
            print("\n绘制图表...")
            plot_indicators(result, show_l1=True, show_chips=True, show_table=True)
            
            # 显示最近的信号
            recent_days = min(10, len(result))
            recent_signals = result.tail(recent_days)
            
            print(f"\n最近{recent_days}天的信号:")
            signal_count = 0
            for date, row in recent_signals.iterrows():
                signals = []
                if row['enter_long']:
                    signals.append("机构买入信号")
                if row['short_term_entry']:
                    signals.append("短期投资者信号")
                if row['chips'] > 2.0:
                    signals.append("筹码积累")
                    
                if signals:
                    print(f"{date.date()}: {', '.join(signals)}")
                    signal_count += 1
            
            if signal_count == 0:
                print("在最近的数据中没有发现任何信号")
                
            # 统计信号
            total_inst_signals = result['enter_long'].sum()
            total_short_signals = result['short_term_entry'].sum()
            total_chips_signals = (result['chips'] > 2.0).sum()
            
            print(f"\n整个周期内的信号统计:")
            print(f"- 机构买入信号: {total_inst_signals}次")
            print(f"- 短期投资者信号: {total_short_signals}次")
            print(f"- 筹码积累信号: {total_chips_signals}次")
                    
        except Exception as e:
            print(f"处理{symbol}数据时出错: {str(e)}")
            import traceback
            traceback.print_exc()
    
    # 处理命令行参数
    import sys
    if len(sys.argv) > 1:
        # 如果提供了命令行参数
        symbol = sys.argv[1].strip('"')
        start = "2023-01-01"  # 默认开始日期
        end = None  # 默认结束日期
        
        # 检查是否提供了开始日期
        if len(sys.argv) > 2:
            start = sys.argv[2]
            
        # 检查是否提供了结束日期
        if len(sys.argv) > 3:
            end = sys.argv[3]
            
        test_stock(symbol, start=start, end=end)
    else:
        # 默认测试MSTR股票
        test_stock("MSTR", start="2023-01-01", end="2024-04-07")
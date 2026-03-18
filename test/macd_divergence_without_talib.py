import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from datetime import datetime, timezone

class MACDDivergenceStrategy:
    # 设置中文字体
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']  # 使用微软雅黑
    plt.rcParams['axes.unicode_minus'] = False  # 用来正常显示负号
    
    # 确保字体可用
    def check_chinese_font():
        all_fonts = [f.name for f in fm.fontManager.ttflist]
        if 'Microsoft YaHei' not in all_fonts:
            plt.rcParams['font.sans-serif'] = ['SimHei']  # 如果没有微软雅黑，使用黑体
            if 'SimHei' not in all_fonts:
                print("警告：系统中没有找到合适的中文字体，图表中的中文可能无法正确显示")
                return False
        return True
    
    # 在 __init__ 方法中添加
    def __init__(self, short_period=12, long_period=26, signal_period=9):
        self.short_period = short_period
        self.long_period = long_period
        self.signal_period = signal_period
        self.data = pd.DataFrame()
        self.signals = pd.DataFrame()
        self.symbol = ""
        self.debug_data = pd.DataFrame()

    def fetch_data(self, symbol, start=None, end=None):
        """获取数据并标准化列名"""
        self.symbol = symbol
        print(f"正在下载 {symbol} 的数据...")
        
        # 如果没有指定开始时间，默认获取最近30天的数据
        if start is None:
            start = (datetime.now() - pd.Timedelta(days=30)).strftime('%Y-%m-%d')
        if end is None:
            end = datetime.now().strftime('%Y-%m-%d')
            
        print(f"时间范围: {start} 到 {end}")
        
        # 获取数据
        df = yf.download(symbol, start=start, end=end, auto_adjust=True)
        
        # 处理MultiIndex列名
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        
        # 重命名列，使用大写形式
        column_mapping = {
            'Adj Close': 'Close',
            'Close': 'Close',
            'Open': 'Open',
            'High': 'High',
            'Low': 'Low',
            'Volume': 'Volume'
        }
        df = df.rename(columns=lambda x: column_mapping.get(x, x))
        
        # 确保所有必要的列都存在
        required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
        for col in required_columns:
            if col not in df.columns:
                raise ValueError(f"缺少必要的列: {col}")
        
        self.data = df
        
        print(f"\n数据时间范围:")
        print(f"开始: {df.index.min()}")
        print(f"结束: {df.index.max()}")
        print(f"总天数: {len(df)}")
        print(f"数据列: {self.data.columns.tolist()}")
        
        return self.data

    def calculate_macd(self):
        """计算MACD指标"""
        if self.data.empty:
            raise ValueError("请先获取数据")
        
        close = self.data['Close']
        
        # 计算MACD
        fast_ema = close.ewm(span=self.short_period, adjust=False, min_periods=1).mean()
        slow_ema = close.ewm(span=self.long_period, adjust=False, min_periods=1).mean()
        diff = fast_ema - slow_ema
        dea = diff.ewm(span=self.signal_period, adjust=False, min_periods=1).mean()
        macd = (diff - dea) * 2
        
        self.data['diff'] = diff
        self.data['dea'] = dea
        self.data['macd'] = macd
        
        print("MACD计算完成")
        self.test_basic_signals()
        return self.data

    def test_basic_signals(self):
        """测试基本的MACD信号"""
        df = self.data.copy()
        
        # 测试MACD交叉
        macd_crosses = (df['macd'] * df['macd'].shift(1)) < 0
        print("\nMACD交叉测试:")
        print(f"发现 {macd_crosses.sum()} 个MACD交叉点")
        
        # 测试DIFF和DEA的关系
        diff_dea_crosses = (df['diff'] - df['dea']) * (df['diff'].shift(1) - df['dea'].shift(1)) < 0
        print(f"发现 {diff_dea_crosses.sum()} 个DIFF-DEA交叉点")
        
        # 输出一些交叉点的样本数据
        if macd_crosses.any():
            print("\nMACD交叉点样本:")
            cross_dates = df.index[macd_crosses].strftime('%Y-%m-%d').tolist()[:5]
            for date in cross_dates:
                idx = df.index.get_loc(date)
                print(f"日期: {date}")
                print(f"MACD: {df['macd'].iloc[idx-1]:.4f} -> {df['macd'].iloc[idx]:.4f}")
                print(f"DIFF: {df['diff'].iloc[idx]:.4f}")
                print(f"DEA: {df['dea'].iloc[idx]:.4f}")

    def calculate_signals(self):
        """计算交易信号"""
        if 'macd' not in self.data.columns:
            self.calculate_macd()
            
        df = self.data.copy()
        n = len(df)
        
        # 计算MACD交叉
        df['macd_cross_down'] = (df['macd'] < 0) & (df['macd'].shift(1) >= 0)
        df['macd_cross_up'] = (df['macd'] > 0) & (df['macd'].shift(1) <= 0)
        
        # 计算n1和mm1（完全匹配Pine Script的barssince）
        def calculate_barssince(condition):
            result = pd.Series(np.nan, index=df.index)
            for i in range(len(df)):
                # 从当前位置向后查找最近的条件满足点
                past_values = condition.iloc[max(0, i-n+1):i+1][::-1]
                if past_values.any():
                    result.iloc[i] = past_values.values.argmax()
                else:
                    result.iloc[i] = np.nan
            return result
        
        df['n1'] = calculate_barssince(df['macd_cross_down'])
        df['mm1'] = calculate_barssince(df['macd_cross_up'])
        
        print("\nBarssince计算结果:")
        print(f"n1范围: {df['n1'].min():.0f} - {df['n1'].max():.0f}")
        print(f"mm1范围: {df['mm1'].min():.0f} - {df['mm1'].max():.0f}")
        
        # 修正：安全函数实现
        def safe_length(x):
            if pd.isna(x):
                return 1
            return max(float(x), 1)
        
        def safe_offset(x):
            if pd.isna(x):
                return 1
            return min(float(x) + 1, n)
        
        # 初始化价格极值列
        price_cols = ['cc1', 'cc2', 'cc3', 'ch1', 'ch2', 'ch3',
                      'diffl1', 'diffl2', 'diffl3', 'difh1', 'difh2', 'difh3']
        for col in price_cols:
            df[col] = np.nan
        # 计算价格极值
        for i in range(n):
            n1_val = df['n1'].iloc[i]
            mm1_val = df['mm1'].iloc[i]
            
            lookback_n1 = int(safe_length(n1_val))
            lookback_mm1 = int(safe_length(mm1_val))
            
            # 底部信号相关计算
            if lookback_n1 > 0:
                df.loc[df.index[i], 'cc1'] = df['Close'].iloc[max(0, i-lookback_n1):i+1].min()
                df.loc[df.index[i], 'diffl1'] = df['diff'].iloc[max(0, i-lookback_n1):i+1].min()
            
            if i >= lookback_mm1:
                idx = max(0, i - lookback_mm1)
                cc1_val = df.loc[df.index[idx], 'cc1']
                # 确保cc1_val是单个值而不是Series
                if isinstance(cc1_val, pd.Series):
                    cc1_val = cc1_val.iloc[0]
                if not pd.isna(cc1_val):
                    df.loc[df.index[i], 'cc2'] = cc1_val
                    df.loc[df.index[i], 'diffl2'] = df.loc[df.index[idx], 'diffl1']
                
                if idx >= lookback_mm1:
                    idx2 = max(0, idx - lookback_mm1)
                    cc1_val2 = df.loc[df.index[idx2], 'cc1']
                    # 确保cc1_val2是单个值而不是Series
                    if isinstance(cc1_val2, pd.Series):
                        cc1_val2 = cc1_val2.iloc[0]
                    if not pd.isna(cc1_val2):
                        df.loc[df.index[i], 'cc3'] = cc1_val2
                        df.loc[df.index[i], 'diffl3'] = df.loc[df.index[idx2], 'diffl1']
            
            # 顶部信号相关计算
            if lookback_mm1 > 0:
                df.loc[df.index[i], 'ch1'] = df['Close'].iloc[max(0, i-lookback_mm1):i+1].max()
                df.loc[df.index[i], 'difh1'] = df['diff'].iloc[max(0, i-lookback_mm1):i+1].max()
            
            if i >= lookback_n1:
                idx = max(0, i - lookback_n1)
                ch1_val = df.loc[df.index[idx], 'ch1']
                # 确保ch1_val是单个值而不是Series
                if isinstance(ch1_val, pd.Series):
                    ch1_val = ch1_val.iloc[0]
                if not pd.isna(ch1_val):
                    df.loc[df.index[i], 'ch2'] = ch1_val
                    df.loc[df.index[i], 'difh2'] = df.loc[df.index[idx], 'difh1']
                
                if idx >= lookback_n1:
                    idx2 = max(0, idx - lookback_n1)
                    ch1_val2 = df.loc[df.index[idx2], 'ch1']
                    # 确保ch1_val2是单个值而不是Series
                    if isinstance(ch1_val2, pd.Series):
                        ch1_val2 = ch1_val2.iloc[0]
                    if not pd.isna(ch1_val2):
                        df.loc[df.index[i], 'ch3'] = ch1_val2
                        df.loc[df.index[i], 'difh3'] = df.loc[df.index[idx2], 'difh1']
        
        # 数据验证
        print("\n价格极值计算结果:")
        for col in ['cc1', 'cc2', 'diffl1', 'diffl2', 'ch1', 'ch2', 'difh1', 'difh2']:
            valid_data = df[col].dropna()
            if not valid_data.empty:
                print(f"\n{col} 统计:")
                print(f"NaN数量: {df[col].isna().sum()}")
                print(f"有效值范围: [{valid_data.min():.2f}, {valid_data.max():.2f}]")
            else:
                print(f"\n{col} 统计: 全部为NaN")
        
        # 计算底部信号条件
        df['AAA'] = ((df['cc1'] < df['cc2']) & 
                     (df['diffl1'] > df['diffl2']) & 
                     (df['macd'].shift(1) < 0) & 
                     (df['diff'] < 0))
        
        df['BBB'] = ((df['cc1'] < df['cc3']) & 
                     (df['diffl1'] < df['diffl2']) & 
                     (df['diffl1'] > df['diffl3']) & 
                     (df['macd'].shift(1) < 0) & 
                     (df['diff'] < 0))
        
        df['CCC'] = (df['AAA'] | df['BBB']) & (df['diff'] < 0)
        df['LLL'] = (~df['CCC'].shift(1).fillna(False)) & df['CCC']
        
        df['JJJ'] = (df['CCC'].shift(1) & 
                     (df['diff'].shift(1).abs() >= (df['diff'].abs() * 1.01)))
        
        df['DXDX'] = (~df['JJJ'].shift(1).fillna(False)) & df['JJJ']
        
        # 顶部信号条件
        df['ZJDBL'] = ((df['ch1'] > df['ch2']) & 
                       (df['difh1'] < df['difh2']) & 
                       (df['macd'].shift(1) > 0) & 
                       (df['diff'] > 0))
        
        df['GXDBL'] = ((df['ch1'] > df['ch3']) & 
                       (df['difh1'] > df['difh2']) & 
                       (df['difh1'] < df['difh3']) & 
                       (df['macd'].shift(1) > 0) & 
                       (df['diff'] > 0))
        
        df['DBBL'] = (df['ZJDBL'] | df['GXDBL']) & (df['diff'] > 0)
        
        df['DBJG'] = (df['DBBL'].shift(1) & 
                      (df['diff'].shift(1) >= df['diff'] * 1.01))
        
        df['DBJGXC'] = (~df['DBJG'].shift(1).fillna(False)) & df['DBJG']
        
        # 打印条件触发统计
        print("\n信号条件触发统计:")
        for col in ['AAA', 'BBB', 'CCC', 'JJJ', 'DXDX', 'ZJDBL', 'GXDBL', 'DBBL', 'DBJG', 'DBJGXC']:
            true_count = df[col].sum()
            if true_count > 0:
                print(f"\n{col} 条件:")
                print(f"触发次数: {true_count}")
                trigger_dates = df.index[df[col]].strftime('%Y-%m-%d').tolist()
                print(f"首次触发日期: {trigger_dates[0]}")
                print(f"触发日期样本: {trigger_dates[:5]}")
                
                # 添加更详细的触发点信息
                if col in ['DXDX', 'DBJGXC']:
                    print("\n详细信号信息:")
                    for date in trigger_dates[:5]:
                        idx = df.index.get_loc(date)
                        print(f"\n{date}:")
                        print(f"收盘价: {df['Close'].iloc[idx]:.2f}")
                        print(f"DIFF: {df['diff'].iloc[idx]:.4f}")
                        print(f"DEA: {df['dea'].iloc[idx]:.4f}")
                        print(f"MACD: {df['macd'].iloc[idx]:.4f}")
        
        # 创建信号
        self.signals = pd.DataFrame(index=df.index)
        self.signals['signal'] = 0
        
        # 设置信号
        self.signals.loc[df['DXDX'], 'signal'] = 1  # 抄底信号
        self.signals.loc[df['DBJGXC'], 'signal'] = -1  # 卖出信号
        
        # 保存调试数据
        self.debug_data = df
        
        return self.signals

    def plot_signals(self):
        """绘制图表"""
        # 创建图表
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 12), height_ratios=[3, 2])
        
        # 绘制价格
        ax1.plot(self.data.index, self.data['Close'], label='价格', color='#2196F3', linewidth=1)
        
        # 绘制信号
        buy_signals = self.signals[self.signals['signal'] == 1]
        sell_signals = self.signals[self.signals['signal'] == -1]
        
        if not buy_signals.empty:
            ax1.scatter(buy_signals.index, 
                       self.data.loc[buy_signals.index, 'Close'] * 0.99,
                       marker='^', color='#4CAF50', s=100, label='抄底')
            
        if not sell_signals.empty:
            ax1.scatter(sell_signals.index,
                       self.data.loc[sell_signals.index, 'Close'] * 1.01,
                       marker='v', color='#F44336', s=100, label='卖出')
        
        ax1.set_title(f'{self.symbol} - MACD背离策略', fontsize=12)
        ax1.set_ylabel('价格', fontsize=10)
        ax1.grid(True, alpha=0.3)
        ax1.legend()
        
        # 绘制MACD
        ax2.plot(self.data.index, self.data['diff'], label='DIFF', color='#2962FF', linewidth=1)
        ax2.plot(self.data.index, self.data['dea'], label='DEA', color='#FF6D00', linewidth=1)
        
        # 绘制MACD柱状图
        colors = np.where(self.data['macd'] >= 0,
                         np.where(self.data['macd'].shift(1) < self.data['macd'], '#26A69A', '#B2DFDB'),
                         np.where(self.data['macd'].shift(1) < self.data['macd'], '#FFCDD2', '#FF5252'))
        
        ax2.bar(self.data.index, self.data['macd'], color=colors, alpha=0.3)
        
        # 在MACD图上也标记信号
        if not buy_signals.empty:
            ax2.scatter(buy_signals.index,
                       self.data.loc[buy_signals.index, 'diff'] / 0.81,
                       marker='^', color='#4CAF50', s=100, label='抄底')
            
        if not sell_signals.empty:
            ax2.scatter(sell_signals.index,
                       self.data.loc[sell_signals.index, 'diff'] * 1.21,
                       marker='v', color='#F44336', s=100, label='卖出')
        
        ax2.set_title('MACD指标', fontsize=12)
        ax2.set_ylabel('MACD值', fontsize=10)
        ax2.axhline(y=0, color='gray', linestyle='--', alpha=0.3)
        ax2.grid(True, alpha=0.3)
        ax2.legend()
        
        plt.tight_layout()
        plt.show()

def main():
    # 设置pandas选项
    pd.set_option('display.max_rows', None)
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', None)
    pd.set_option('display.float_format', lambda x: '%.4f' % x)
    
    # 创建策略实例
    strategy = MACDDivergenceStrategy()
    
    try:
        # 获取数据 - 可以尝试不同的股票
        # strategy.fetch_data("AAPL", start="2023-01-01", end="2024-04-07")  # 苹果
        # strategy.fetch_data("SPY", start="2023-01-01", end="2024-04-07")   # 标普500ETF
        strategy.fetch_data("MSTR", start="2023-01-01", end="2024-04-07")  # 英伟达
        
        # 计算MACD和信号
        strategy.calculate_macd()
        signals = strategy.calculate_signals()
        
        # 打印信号统计
        print("\n最终信号统计:")
        signal_counts = signals['signal'].value_counts()
        print(signal_counts)
        
        print("\n具体信号时间点:")
        
        print("\n抄底信号时间点:")
        buy_signals = signals[signals['signal'] == 1]
        if not buy_signals.empty:
            for idx in buy_signals.index:
                print(f"{idx.strftime('%Y-%m-%d')}: 价格={strategy.data.loc[idx, 'Close']:.2f}, "
                      f"MACD={strategy.data.loc[idx, 'macd']:.4f}")
        else:
            print("没有抄底信号")
            
        print("\n卖出信号时间点:")
        sell_signals = signals[signals['signal'] == -1]
        if not sell_signals.empty:
            for idx in sell_signals.index:
                print(f"{idx.strftime('%Y-%m-%d')}: 价格={strategy.data.loc[idx, 'Close']:.2f}, "
                      f"MACD={strategy.data.loc[idx, 'macd']:.4f}")
        else:
            print("没有卖出信号")
        
        # 绘制图表
        strategy.plot_signals()
        
    except Exception as e:
        print(f"发生错误: {str(e)}")
        import traceback
        print(traceback.format_exc())

if __name__ == "__main__":
    main()
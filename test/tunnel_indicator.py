import numpy as np
import pandas as pd

class TunnelIndicator:
    def __init__(self):
        """
        初始化隧道指标
        设置四个通道的参数
        """
        # 通道1参数
        self.ma_type1 = 'EMA'
        self.upper_length1 = 23
        self.lower_length1 = 23
        self.upper_offset1 = 0
        self.lower_offset1 = 0
        
        # 通道2参数
        self.ma_type2 = 'EMA'
        self.upper_length2 = 90
        self.lower_length2 = 90
        self.upper_offset2 = 0
        self.lower_offset2 = 0
        
        # 通道3参数
        self.ma_type3 = 'EMA'
        self.upper_length3 = 200
        self.lower_length3 = 200
        self.upper_offset3 = 0
        self.lower_offset3 = 0
        
        # 通道4参数
        self.ma_type4 = 'EMA'
        self.upper_length4 = 606
        self.lower_length4 = 645
        self.upper_offset4 = 0
        self.lower_offset4 = 0

    def _calc_ma(self, src, length, ma_type):
        """
        计算指定类型的移动平均线
        :param src: 源数据
        :param length: 周期
        :param ma_type: 移动平均线类型 ('SMA', 'EMA', 'SSMA')
        :return: 移动平均线数据
        """
        if ma_type == 'SMA':
            return src.rolling(window=length).mean()
        elif ma_type == 'EMA':
            return src.ewm(span=length).mean()
        elif ma_type == 'SSMA':
            sma = src.rolling(window=length).mean()
            return sma.rolling(window=length).mean()
        else:
            raise ValueError(f"不支持的移动平均线类型: {ma_type}")

    def calculate(self, df):
        """
        计算隧道指标
        :param df: 包含价格数据的DataFrame
        :return: 包含隧道指标结果的字典
        """
        # 计算通道1
        df['upper1'] = self._calc_ma(df['High'], self.upper_length1, self.ma_type1).shift(self.upper_offset1)
        df['lower1'] = self._calc_ma(df['Low'], self.lower_length1, self.ma_type1).shift(self.lower_offset1)
        
        # 计算通道2
        df['upper2'] = self._calc_ma(df['High'], self.upper_length2, self.ma_type2).shift(self.upper_offset2)
        df['lower2'] = self._calc_ma(df['Low'], self.lower_length2, self.ma_type2).shift(self.lower_offset2)
        
        # 计算通道3
        df['upper3'] = self._calc_ma(df['High'], self.upper_length3, self.ma_type3).shift(self.upper_offset3)
        df['lower3'] = self._calc_ma(df['Low'], self.lower_length3, self.ma_type3).shift(self.lower_offset3)
        
        # 计算通道4
        df['upper4'] = self._calc_ma(df['High'], self.upper_length4, self.ma_type4).shift(self.upper_offset4)
        df['lower4'] = self._calc_ma(df['Low'], self.lower_length4, self.ma_type4).shift(self.lower_offset4)
        
        return {
            'tunnel1': {
                'upper': df['upper1'].iloc[-1],
                'lower': df['lower1'].iloc[-1]
            },
            'tunnel2': {
                'upper': df['upper2'].iloc[-1],
                'lower': df['lower2'].iloc[-1]
            },
            'tunnel3': {
                'upper': df['upper3'].iloc[-1],
                'lower': df['lower3'].iloc[-1]
            },
            'tunnel4': {
                'upper': df['upper4'].iloc[-1],
                'lower': df['lower4'].iloc[-1]
            }
        }

    def detect_signals(self, df, tunnel_results):
        """
        检测隧道指标信号
        :param df: 包含价格数据的DataFrame
        :param tunnel_results: 隧道指标计算结果
        :return: (是否有信号, 信号描述)
        """
        if df is None or len(df) < 2:
            return False, ""
            
        try:
            latest = df.iloc[-1]
            prev = df.iloc[-2]
            
            signals = []
            
            # 检测tunnel1上轨突破
            if latest['Close'].item() > latest['upper1'].item() and prev['Close'].item() <= prev['upper1'].item():
                signals.append("突破tunnel1上轨")
                
            # 检测tunnel1下轨突破
            if latest['Close'].item() < latest['lower1'].item() and prev['Close'].item() >= prev['lower1'].item():
                signals.append("跌破tunnel1下轨")
                
            # 检测tunnel1和tunnel2的交叉
            # 向上交叉：tunnel1从下方穿过tunnel2
            if (latest['upper1'].item() > latest['upper2'].item() and prev['upper1'].item() <= prev['upper2'].item()) or \
               (latest['lower1'].item() > latest['lower2'].item() and prev['lower1'].item() <= prev['lower2'].item()):
                signals.append("tunnel1向上突破tunnel2")
                
            # 向下交叉：tunnel1从上方穿过tunnel2
            if (latest['upper1'].item() < latest['upper2'].item() and prev['upper1'].item() >= prev['upper2'].item()) or \
               (latest['lower1'].item() < latest['lower2'].item() and prev['lower1'].item() >= prev['lower2'].item()):
                signals.append("tunnel1向下突破tunnel2")
            
            if signals:
                return True, " | ".join(signals)
                
            return False, ""
        except Exception as e:
            print(f"Error detecting tunnel signals: {str(e)}")
            return False, "" 
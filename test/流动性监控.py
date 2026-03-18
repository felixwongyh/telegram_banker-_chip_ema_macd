import pandas as pd
import yfinance as yf
import pandas_datareader.data as web
import datetime
import requests
import os
import traceback
import importlib
import subprocess
import sys

def ensure_packages(packages):
    """
    自动检测并安装缺失的依赖包。
    packages: dict，键是 pip 包名，值是导入时的模块名
    """
    loaded_modules = {}
    for pip_name, import_name in packages.items():
        try:
            loaded_modules[import_name] = importlib.import_module(import_name)
        except ImportError:
            print(f"缺少依赖 {pip_name}，正在安装...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", pip_name])
            loaded_modules[import_name] = importlib.import_module(import_name)
    return loaded_modules

# 在这里列出你需要的依赖
modules = ensure_packages({
    "fake-useragent": "fake_useragent",
    "pandas": "pandas",
    "numpy": "numpy",
    "yfinance": "yfinance",
    "akshare": "akshare"
})

# 使用示例
UserAgent = modules["fake_useragent"].UserAgent


# ================= 配置区 =================
# 1. 填入你的 Telegram Bot Token (从 @BotFather 获取)
TELEGRAM_TOKEN = '7743550006:AAENbji_WgWBK2JXZ-LSeAurk3zSwkBZZKU' 
# 2. 填入你的 Chat ID (从 @userinfobot 获取)
CHAT_ID = '5570072410' 

# 3. 网络代理设置 (中国大陆运行必填，通常是 7890 或 1080)
# os.environ['http_proxy'] = 'http://127.0.0.1:7890'
# os.environ['https_proxy'] = 'http://127.0.0.1:7890'
# ==========================================

def send_telegram_msg(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    params = {
        "chat_id": CHAT_ID, 
        "text": text, 
        "parse_mode": "Markdown"
    }
    try:
        response = requests.get(url, params=params, timeout=15)
        if response.status_code == 200:
            print("✅ 消息已成功发送到 Telegram！")
        else:
            print(f"❌ 发送失败，状态码: {response.status_code}, 原因: {response.text}")
    except Exception as e:
        print(f"📡 无法连接到 Telegram 服务器: {e}")

def analyze_liquidity():
    print("🚀 正在启动监控系统...")
    
    end = datetime.datetime.now()
    start = end - datetime.timedelta(days=365)

    try:
        # 1. 抓取 FRED 宏观数据
        print("📥 正在读取 FRED 数据库 (M2, 负债表, 利率, 利差)...")
        fred_symbols = ["M2SL", "WALCL", "FEDFUNDS", "T10Y2Y"]
        df_fred = web.DataReader(fred_symbols, "fred", start, end)
        
        # 2. 抓取 Yahoo VIX 数据
        print("📥 正在读取 Yahoo 财经 (VIX)...")
        vix_raw = yf.download("^VIX", start=start, end=end, progress=False)
        
        # 修复 yfinance 多层索引或列名变动问题
        if isinstance(vix_raw.columns, pd.MultiIndex):
            df_vix = vix_raw['Close']['^VIX']
        elif 'Adj Close' in vix_raw.columns:
            df_vix = vix_raw['Adj Close']
        else:
            df_vix = vix_raw['Close']

        # 3. 数据清洗与合并
        df_fred.index = pd.to_datetime(df_fred.index).tz_localize(None)
        df_vix.index = pd.to_datetime(df_vix.index).tz_localize(None)
        
        data = pd.concat([df_fred, df_vix], axis=1)
        data.columns = ["M2", "BalanceSheet", "Rate", "YieldSpread", "VIX"]
        data = data.ffill().dropna()

        if len(data) < 30:
            print("⚠️ 抓取到的数据点不足，请检查网络连接。")
            return

        # 4. 计算关键数值 (最新 vs 历史)
        curr_m2, prev_m2 = data['M2'].iloc[-1], data['M2'].iloc[-22] 
        curr_bs, prev_bs = data['BalanceSheet'].iloc[-1], data['BalanceSheet'].iloc[-7] 
        curr_rate = data['Rate'].iloc[-1]
        curr_vix = data['VIX'].iloc[-1]
        curr_spread = data['YieldSpread'].iloc[-1]
        prev_spread = data['YieldSpread'].iloc[-5]

        # 5. 核心逻辑评定
        risk_notes = []
        m2_dropping = curr_m2 < prev_m2
        bs_shrinking = curr_bs < prev_bs
        
        # 综合状态评定
        if m2_dropping and bs_shrinking and curr_rate > 3.0:
            alert_level = "💀 极端高危 (流动性三杀)"
            status = "⚠️ 缩表 + M2下降 + 高利率！建议大幅减仓。市场处于干涸期。"
        elif m2_dropping or bs_shrinking:
            alert_level = "⚠️ 风险预警 (流动性收紧)"
            status = "水位正在下降。不宜追高，控制仓位。"
        else:
            alert_level = "✅ 环境安全 (流动性充裕)"
            status = "货币供应支持市场继续博弈，适合趋势跟踪。"

        # 进阶报警点
        if curr_vix < 16 and (m2_dropping or bs_shrinking):
            risk_notes.append("🔥 *自满警报*：基本面转弱但 VIX 极低，小心突发暴跌。")
        
        if curr_spread < 0:
            risk_notes.append(f"🚩 *利差倒挂* ({curr_spread:.2f})：长线衰退压力。")
        elif curr_spread > 0 and prev_spread < 0:
            risk_notes.append("⚡ *倒挂转正 (Un-Inversion)*：极其危险！通常是衰退爆发前的最终信号。")

        # 6. 生成报告并发送
        extra_risk_text = "\n".join(risk_notes) if risk_notes else "目前无极端异常信号"
        
        report = f"""
📡 *宏观流动性 & 风险监控*
-----------------------
评级: {alert_level}

📊 *最新宏观指标:*
- M2 货币: {curr_m2:.1f}B ({'↓' if m2_dropping else '↑'})
- 联储负债表: {curr_bs:.1f}M ({'↓' if bs_shrinking else '↑'})
- 基准利率: {curr_rate:.2f}%
- VIX 指数: {curr_vix:.2f}
- 10Y-2Y 利差: {curr_spread:.2f}

💡 *策略建议:* {status}

🚨 *进阶风险预警:*
{extra_risk_text}
-----------------------
_更新于: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}_
        """
        
        print(report)
        send_telegram_msg(report)

    except Exception as e:
        print(f"❌ 运行中发生错误")
        traceback.print_exc()

if __name__ == "__main__":
    analyze_liquidity()
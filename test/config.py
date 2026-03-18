#config.py

# 时间级别设置
TIME_FRAMES = {
    '30m': {'interval': '30m', 'period': '7d'},
    '1h': {'interval': '1h', 'period': '14d'},
    '4h': {'interval': '4h', 'period': '60d'},
    '1d': {'interval': '1d', 'period': '120d'}
}

# Telegram设置
TELEGRAM_BOT_TOKEN = '7743550006:AAENbji_WgWBK2JXZ-LSeAurk3zSwkBZZKU'
TELEGRAM_CHAT_ID = '5570072410'

# 检查间隔（分钟）
CHECK_INTERVAL_MINUTES = 30

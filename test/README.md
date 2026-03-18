# 股票监控系统

## 项目概述

这是一个基于Python的自动化股票监控系统，能够实时跟踪多只股票的技术指标，并在出现买入或卖出信号时通过Telegram发送通知。系统主要使用MACD背离策略和隧道指标来识别潜在的交易机会。

## 主要功能

- **多股票监控**：同时监控多只股票的价格和技术指标
- **多时间周期分析**：支持30分钟、1小时、4小时和日线等多个时间周期
- **MACD背离策略**：检测价格与MACD指标之间的背离，识别潜在的反转点
- **隧道指标分析**：使用四个不同周期的移动平均线通道来确认趋势和支撑/阻力位
- **自动通知**：当检测到交易信号时，通过Telegram发送详细通知和图表
- **代理池管理**：使用代理池轮换IP地址，避免被数据源封锁
- **反爬虫措施**：实现多种反爬虫技术，模拟真实用户行为

## 技术架构

系统由以下几个主要组件构成：

1. **数据获取模块**：使用Selenium和WebDriver从Yahoo Finance获取股票数据
2. **策略分析模块**：
   - MACD背离策略：计算并分析MACD指标与价格的关系
   - 隧道指标：使用多个EMA通道分析价格趋势和支撑/阻力位
3. **通知模块**：通过Telegram API发送信号通知和图表
4. **代理管理模块**：维护和轮换代理IP池

## 安装指南

### 前提条件

- Python 3.8+
- Chrome浏览器
- Telegram账号和Bot

### 安装步骤

1. 克隆或下载项目代码
2. 安装依赖包：
   ```
   pip install -r requirements.txt
   ```
3. 配置`config.py`文件：
   - 设置Telegram Bot Token和Chat ID
   - 调整监控时间间隔和时间周期
4. 创建或编辑`stock_list.json`文件，添加要监控的股票代码

## 使用方法

### 配置股票列表

在项目目录下创建`stock_list.json`文件，格式如下：

```json
["AAPL", "MSFT", "GOOGL", "AMZN"]
```

### 启动监控系统

```
python main_monitor.py
```

系统将按照配置的时间间隔定期检查所有股票，并在发现信号时发送通知。

## 配置说明

### config.py

- `TIME_FRAMES`：定义监控的时间周期，包括间隔和历史数据长度
- `TELEGRAM_BOT_TOKEN`：Telegram机器人的访问令牌
- `TELEGRAM_CHAT_ID`：接收通知的Telegram聊天ID
- `CHECK_INTERVAL_MINUTES`：检查股票的时间间隔（分钟）

### 策略参数

#### MACD参数 (macd_divergence_without_talib.py)

- `short_period`：MACD快线周期，默认12
- `long_period`：MACD慢线周期，默认26
- `signal_period`：MACD信号线周期，默认9

#### 隧道指标参数 (tunnel_indicator.py)

系统使用四个不同周期的EMA通道：
- 通道1：23周期EMA
- 通道2：90周期EMA
- 通道3：200周期EMA
- 通道4：606/645周期EMA

## 注意事项

- 系统依赖于网络爬虫获取数据，可能受到数据源的访问限制
- 使用免费代理可能导致连接不稳定，建议使用付费代理服务
- 交易信号仅供参考，请结合其他分析方法和风险管理策略进行实际交易
- 请确保遵守相关法律法规和数据源的使用条款

## 日志和调试

系统运行日志保存在`monitor.log`文件中，包含详细的运行信息和错误记录。

## 许可证

[MIT License](LICENSE)
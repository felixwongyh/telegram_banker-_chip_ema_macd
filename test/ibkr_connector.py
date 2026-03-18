import sys
import os
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

# 添加父目录到系统路径，以便导入trade_executor
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from trade_executor import IBKRTradeExecutor
from indicators.kdj_indicator import KDJIndicator

# 配置日志
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                    handlers=[logging.FileHandler("ibkr_connector.log"), 
                              logging.StreamHandler()])
logger = logging.getLogger(__name__)

# 创建Flask应用
app = Flask(__name__)
CORS(app)  # 允许跨域请求

# 创建交易执行器实例
trade_executor = IBKRTradeExecutor()

# 创建KDJ指标计算器
kdj_calculator = KDJIndicator()

@app.route('/api/connect', methods=['POST'])
def connect_to_ibkr():
    """连接到IBKR API"""
    try:
        trade_executor.connect()
        if trade_executor.connected:
            return jsonify({
                'status': 'success',
                'message': '成功连接到IBKR API'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '连接IBKR API失败'
            }), 500
    except Exception as e:
        logger.error(f"连接IBKR API时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'连接IBKR API时出错: {str(e)}'
        }), 500

@app.route('/api/disconnect', methods=['POST'])
def disconnect_from_ibkr():
    """断开与IBKR API的连接"""
    try:
        trade_executor.disconnect()
        return jsonify({
            'status': 'success',
            'message': '已断开与IBKR API的连接'
        })
    except Exception as e:
        logger.error(f"断开IBKR API连接时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'断开IBKR API连接时出错: {str(e)}'
        }), 500

@app.route('/api/account', methods=['GET'])
def get_account_info():
    """获取账户信息"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        account_info = trade_executor.get_account_value()
        return jsonify({
            'status': 'success',
            'data': account_info
        })
    except Exception as e:
        logger.error(f"获取账户信息时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'获取账户信息时出错: {str(e)}'
        }), 500

@app.route('/api/positions', methods=['GET'])
def get_positions():
    """获取持仓信息"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        # 获取所有持仓
        positions = trade_executor.positions
        
        # 转换为可序列化的格式
        serializable_positions = {}
        for symbol, pos_info in positions.items():
            serializable_positions[symbol] = {
                'position': pos_info['position'],
                'avg_cost': pos_info['avg_cost'],
                'market_value': pos_info['market_value'],
                'unrealized_pnl': pos_info['unrealized_pnl']
            }
            
        return jsonify({
            'status': 'success',
            'data': serializable_positions
        })
    except Exception as e:
        logger.error(f"获取持仓信息时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'获取持仓信息时出错: {str(e)}'
        }), 500

@app.route('/api/market_data/<symbol>', methods=['GET'])
def get_market_data(symbol):
    """获取市场数据"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        market_data = trade_executor.get_market_data(symbol)
        if market_data:
            return jsonify({
                'status': 'success',
                'data': market_data
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'获取{symbol}市场数据失败'
            }), 500
    except Exception as e:
        logger.error(f"获取市场数据时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'获取市场数据时出错: {str(e)}'
        }), 500

@app.route('/api/historical_data/<symbol>', methods=['GET'])
def get_historical_data(symbol):
    """获取历史数据"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        # 获取查询参数
        duration = request.args.get('duration', '1 D')
        bar_size = request.args.get('bar_size', '1 min')
        
        # 获取历史数据
        data = trade_executor.get_historical_data(symbol, duration, bar_size)
        if data is not None:
            # 将DataFrame转换为JSON
            data_json = data.reset_index().to_json(orient='records', date_format='iso')
            return jsonify({
                'status': 'success',
                'data': json.loads(data_json)
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'获取{symbol}历史数据失败'
            }), 500
    except Exception as e:
        logger.error(f"获取历史数据时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'获取历史数据时出错: {str(e)}'
        }), 500

@app.route('/api/calculate_kdj', methods=['POST'])
def calculate_kdj():
    """计算KDJ指标"""
    try:
        # 获取请求数据
        data = request.json
        if not data or 'ohlc' not in data:
            return jsonify({
                'status': 'error',
                'message': '请求数据格式错误，缺少OHLC数据'
            }), 400
            
        # 解析参数
        n = int(data.get('n', 9))
        m1 = int(data.get('m1', 3))
        m2 = int(data.get('m2', 3))
        
        # 创建KDJ计算器
        kdj = KDJIndicator(n=n, m1=m1, m2=m2)
        
        # 将JSON数据转换为DataFrame
        import pandas as pd
        ohlc_data = pd.DataFrame(data['ohlc'])
        
        # 确保日期列是日期时间类型
        if 'date' in ohlc_data.columns:
            ohlc_data['date'] = pd.to_datetime(ohlc_data['date'])
            ohlc_data.set_index('date', inplace=True)
        
        # 计算KDJ指标
        result = kdj.calculate(ohlc_data)
        result = kdj.generate_signals(result)
        
        # 生成分析文本
        analysis = kdj.analyze(result)
        
        # 将结果转换为JSON
        result_json = result.reset_index().to_json(orient='records', date_format='iso')
        
        return jsonify({
            'status': 'success',
            'data': json.loads(result_json),
            'analysis': analysis
        })
    except Exception as e:
        logger.error(f"计算KDJ指标时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'计算KDJ指标时出错: {str(e)}'
        }), 500

@app.route('/api/place_order', methods=['POST'])
def place_order():
    """下单"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        # 获取请求数据
        data = request.json
        if not data:
            return jsonify({
                'status': 'error',
                'message': '请求数据格式错误'
            }), 400
            
        # 解析参数
        symbol = data.get('symbol')
        action = data.get('action')  # 'BUY' 或 'SELL'
        quantity = float(data.get('quantity', 0))
        price = float(data.get('price')) if 'price' in data and data['price'] else None
        stop_loss = float(data.get('stop_loss')) if 'stop_loss' in data and data['stop_loss'] else None
        take_profit = float(data.get('take_profit')) if 'take_profit' in data and data['take_profit'] else None
        
        # 参数验证
        if not symbol or not action or quantity <= 0:
            return jsonify({
                'status': 'error',
                'message': '参数错误: 股票代码、交易方向和数量为必填项，且数量必须大于0'
            }), 400
            
        # 下单
        order_info = trade_executor.place_order(
            symbol=symbol,
            action=action,
            quantity=quantity,
            price=price,
            stop_loss=stop_loss,
            take_profit=take_profit
        )
        
        if order_info:
            return jsonify({
                'status': 'success',
                'message': f'下单成功: {action} {quantity} {symbol}',
                'data': order_info
            })
        else:
            return jsonify({
                'status': 'error',
                'message': '下单失败'
            }), 500
    except Exception as e:
        logger.error(f"下单时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'下单时出错: {str(e)}'
        }), 500

@app.route('/api/cancel_order/<order_id>', methods=['POST'])
def cancel_order(order_id):
    """取消订单"""
    try:
        if not trade_executor.connected:
            return jsonify({
                'status': 'error',
                'message': '未连接到IBKR API'
            }), 400
            
        # 取消订单
        success = trade_executor.cancel_order(int(order_id))
        
        if success:
            return jsonify({
                'status': 'success',
                'message': f'成功取消订单 {order_id}'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': f'取消订单 {order_id} 失败'
            }), 500
    except Exception as e:
        logger.error(f"取消订单时出错: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': f'取消订单时出错: {str(e)}'
        }), 500

@app.route('/api/status', methods=['GET'])
def get_status():
    """获取连接状态"""
    return jsonify({
        'status': 'success',
        'connected': trade_executor.connected,
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    # 启动Flask应用
    app.run(host='0.0.0.0', port=5000, debug=True)
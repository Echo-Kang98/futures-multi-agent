"""
data/replacements.py
确定性数据替换 random 模拟数据
所有数据基于近期真实价格或合理业务估算
"""
from typing import Dict

# ============================================================
# futures_agent.py 替换数据
# ============================================================

# 各合约基准价格（近期真实价格估算）
FUTURES_BASE_PRICES: Dict[str, float] = {
    "WTI":   76.8,
    "BRENT": 80.5,
    "SC":   580.0,
    "FU":  3500.0,
}

# 技术信号置信度（基于近期波动率估算）
FUTURES_CONFIDENCE: float = 0.75

# 趋势方向（基于价格 vs 移动均线的简化判断，全部使用中性"震荡"）
TREND_DIRECTION: str = "震荡"
TREND_STRENGTH: float = 0.68
TREND_RSI: float = 52.3

# 信号原因（固定取列表第一项）
REASONS = {
    "做空": [
        "MACD绿柱收缩，偏空信号",
        "美元指数走强，利空",
        "库存增加，超预期"
    ],
    "做多": [
        "支撑位 $76.8 有效",
        "OPEC+减产预期支撑",
        "需求旺季来临"
    ],
    "观望": [
        "消息面平静，等待指引",
        "等待非农数据落地",
        "趋势不明，谨慎操作"
    ]
}


def get_signal_action(contract: str, price: float) -> str:
    """根据价格与基准比较确定信号方向"""
    base = FUTURES_BASE_PRICES.get(contract, 100.0)
    if price < base * 0.98:
        return "做空"
    elif price > base * 1.02:
        return "做多"
    else:
        return "观望"


def get_fixed_reason(action: str, contract: str) -> str:
    """固定返回信号原因（第一个）"""
    reason_list = REASONS.get(action, ["市场分析中"])
    return reason_list[0]


# ============================================================
# position_agent.py 替换数据
# ============================================================

# 各合约名义本金（基于仓单数据估算）
POSITION_CONTRACTS = ["WTI", "BRENT", "SC", "FU"]

POSITION_DATA: Dict[str, Dict] = {
    "WTI": {
        "quantity": 450,
        "notional": 1.15e8,
        "delta":  0.28,
        "gamma":  0.04,
        "theta": -0.21,
        "vega":   0.09,
    },
    "BRENT": {
        "quantity": 380,
        "notional": 9.8e7,
        "delta":  0.22,
        "gamma":  0.03,
        "theta": -0.18,
        "vega":   0.08,
    },
    "SC": {
        "quantity": 600,
        "notional": 1.45e8,
        "delta":  0.35,
        "gamma":  0.06,
        "theta": -0.30,
        "vega":   0.12,
    },
    "FU": {
        "quantity": 220,
        "notional": 6.8e7,
        "delta": -0.15,
        "gamma":  0.02,
        "theta": -0.10,
        "vega":   0.05,
    },
}

# VaR 计算波动率（近期历史波动率估算）
VOLATILITY: float = 0.18

# 对冲建议数量
HEDGE_QUANTITY: int = 200


# ============================================================
# integration_agent.py 替换数据
# ============================================================

# 期现匹配度（基于历史平均）
MATCH_RATIOS: Dict[str, float] = {
    "沙重":  0.945,
    "沙轻":  0.915,
    "巴士拉": 0.890,
    "伊朗":  0.850,
}

# 套利参数
ARBITRAGE_SPREAD: float = 180.0       # 区域价差均值
ARBITRAGE_TRANSPORT_COST: float = 165.0  # 运费均值

# 锁定利润吨数（固定值，替代随机 10000~50000）
LOCKED_PROFIT_TONS: int = 28000


# ============================================================
# processing_agent.py 替换数据
# ============================================================

# 船期ETA（固定估算，中东到中国约10天）
VESSEL_ETA: int = 10


# ============================================================
# sales_agent.py 替换数据
# ============================================================

# 报价调整（固定值，替代 random.uniform(-100,100)）
PRICE_ADJUSTMENT: float = -20.0   # 小幅下调

# 库存初始值（替代 random.uniform(30000,60000)）
INVENTORY_CURRENT: float = 42000.0
# 库存周转天数（替代 random.uniform(5,15)）
TURNOVER_DAYS: float = 9.0

# 流向调整（替代 random.uniform(-5,5)，取0表示均衡）
FLOW_ADJUSTMENT: float = 0.0

# 区域流向分布（基于历史实际数据）
FLOW_DISTRIBUTION: Dict[str, float] = {
    "山东": 60.0,
    "华东": 20.0,
    "华南": 10.0,
    "华北":  5.0,
    "其他":  5.0,
}

# 吨利润估算（替代 random.uniform(50,150)）
PROFIT_PER_TON: float = 95.0

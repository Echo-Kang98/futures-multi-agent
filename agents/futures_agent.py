"""
期货研究 Agent
外盘期货分析，交易信号生成
"""
import random
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType


class FuturesAgent(BaseAgent):
    """期货研究Agent"""

    name = "FuturesResearchAgent"
    capabilities = ["技术分析", "宏观研判", "信号生成", "WTI分析", "Brent分析", "跨区套利"]

    def __init__(self, agent_id: str = "futures_agent"):
        super().__init__(agent_id)
        self.positions = {}  # 当前持仓
        self.signals = []     # 生成的信号
        self.price_data = {}  # 价格数据缓存

    def process_message(self, message: Message) -> Optional[Message]:
        """处理消息"""
        if message.header["msg_type"] == MessageType.TASK.value:
            task_type = message.body["payload"].get("task_type")
            if task_type == "analyze":
                result = self.analyze_futures(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
        return None

    def analyze_futures(self, params: Dict) -> Dict:
        """分析期货市场"""
        self.status = AgentStatus.WORKING
        contract = params.get("contract", "WTI")
        action = params.get("action", "analyze")

        # 模拟分析过程
        price = self._get_simulated_price(contract)
        signal = self._generate_signal(contract, price)
        trend = self._analyze_trend(contract)

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "contract": contract,
            "price": price,
            "trend": trend,
            "signal": signal,
            "recommendation": signal.get("action"),
            "stop_loss": signal.get("stop_loss"),
            "target": signal.get("target"),
            "confidence": signal.get("confidence", 0.7),
            "status": "completed"
        }

        self.signals.append(result)
        self.status = AgentStatus.IDLE
        return result

    def _get_simulated_price(self, contract: str) -> float:
        """模拟获取价格"""
        prices = {
            "WTI": 76.8,
            "BRENT": 80.5,
            "SC": 580.0,
            "FU": 3500.0
        }
        base = prices.get(contract, 100.0)
        return base + random.uniform(-2, 2)

    def _generate_signal(self, contract: str, price: float) -> Dict:
        """生成交易信号"""
        rand = random.random()
        if rand < 0.3:
            action = "做空"
            stop_loss = price * 1.03
            target = price * 0.95
        elif rand < 0.6:
            action = "做多"
            stop_loss = price * 0.97
            target = price * 1.08
        else:
            action = "观望"
            stop_loss = None
            target = None

        return {
            "action": action,
            "entry_price": price,
            "stop_loss": stop_loss,
            "target": target,
            "confidence": round(random.uniform(0.6, 0.9), 2),
            "reason": self._generate_reason(action, contract)
        }

    def _generate_reason(self, action: str, contract: str) -> str:
        """生成信号原因"""
        reasons = {
            "做空": [
                f"{contract} MACD绿柱收缩，偏空信号",
                f"{contract} 美元指数走强，利空",
                f"{contract} 库存增加，超预期"
            ],
            "做多": [
                f"{contract} 支撑位 $76.8 有效",
                f"{contract} OPEC+减产预期支撑",
                f"{contract} 需求旺季来临"
            ],
            "观望": [
                f"{contract} 消息面平静，等待指引",
                f"{contract} 等待非农数据落地",
                f"{contract} 趋势不明，谨慎操作"
            ]
        }
        return random.choice(reasons.get(action, ["市场分析中"]))

    def _analyze_trend(self, contract: str) -> Dict:
        """分析趋势"""
        trends = ["上涨", "下跌", "震荡"]
        trend = random.choice(trends)
        return {
            "direction": trend,
            "strength": round(random.uniform(0.5, 0.95), 2),
            "macd": "金叉" if trend == "上涨" else "死叉" if trend == "下跌" else "收敛",
            "rsi": round(random.uniform(30, 70), 1)
        }

    def get_capabilities(self) -> List[str]:
        return self.capabilities

    def get_latest_signals(self) -> List[Dict]:
        """获取最新信号"""
        return self.signals[-10:] if self.signals else []

    def broadcast_signal_to_agents(self) -> Message:
        """广播信号给其他Agent"""
        if not self.signals:
            return None
        latest = self.signals[-1]
        return Message(
            msg_type=MessageType.EVENT,
            sender=self.agent_id,
            payload={
                "event_type": "TRADING_SIGNAL",
                "data": latest
            }
        )


# 单元测试
if __name__ == "__main__":
    agent = FuturesAgent()
    result = agent.analyze_futures({"contract": "WTI", "action": "analyze"})
    print(f"期货研究结果: {result}")

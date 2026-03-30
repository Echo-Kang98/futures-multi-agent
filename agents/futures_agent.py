"""
期货研究 Agent
外盘期货分析，交易信号生成
"""
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType, AgentStatus
from .data.replacements import (
    FUTURES_BASE_PRICES, FUTURES_CONFIDENCE,
    TREND_DIRECTION, TREND_STRENGTH, TREND_RSI,
    get_signal_action, get_fixed_reason,
)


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
        """获取近期基准价格（确定性）"""
        return FUTURES_BASE_PRICES.get(contract, 100.0)

    def _generate_signal(self, contract: str, price: float) -> Dict:
        """生成交易信号（确定性：基于价格偏离度）"""
        action = get_signal_action(contract, price)
        if action == "做空":
            stop_loss = price * 1.03
            target = price * 0.95
        elif action == "做多":
            stop_loss = price * 0.97
            target = price * 1.08
        else:
            stop_loss = None
            target = None

        return {
            "action": action,
            "entry_price": price,
            "stop_loss": stop_loss,
            "target": target,
            "confidence": FUTURES_CONFIDENCE,
            "reason": get_fixed_reason(action, contract)
        }

    def _analyze_trend(self, contract: str) -> Dict:
        """分析趋势（确定性）"""
        return {
            "direction": TREND_DIRECTION,
            "strength": TREND_STRENGTH,
            "macd": "收敛",
            "rsi": TREND_RSI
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

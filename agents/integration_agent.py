"""
期现结合 Agent
现货-期货匹配，套利监控
"""
import random
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType


class IntegrationAgent(BaseAgent):
    """期现结合Agent"""

    name = "SpotFuturesIntegrationAgent"
    capabilities = ["点价管理", "升贴水监控", "期限匹配", "套利监控", "利润锁定"]

    def __init__(self, agent_id: str = "integration_agent"):
        super().__init__(agent_id)
        self.spot_positions = []    # 现货持仓
        self.futures_hedges = []    # 期货对冲
        self.arbitrage_opportunities = []
        self.locked_profit = 0.0
        self.match_ratio = 0.0

    def process_message(self, message: Message) -> Optional[Message]:
        """处理消息"""
        if message.header["msg_type"] == MessageType.TASK.value:
            task_type = message.body["payload"].get("task_type")
            if task_type == "match":
                result = self.match_spot_futures(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
            elif task_type == "arbitrage":
                result = self.monitor_arbitrage(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
        return None

    def match_spot_futures(self, params: Dict) -> Dict:
        """匹配现货和期货"""
        self.status = AgentStatus.WORKING

        crude_type = params.get("crude_type", "沙重")
        spot_price = params.get("spot_price", 77.2)
        futures_price = params.get("futures_price", 76.8)
        exchange_rate = params.get("exchange_rate", 7.25)

        # 计算对冲后成本
        hedged_cost = futures_price * exchange_rate

        # 计算期限匹配度
        self._simulate_positions(crude_type, spot_price)

        # 锁定利润计算
        profit_per_ton = (spot_price - futures_price) * exchange_rate
        total_profit = profit_per_ton * random.randint(10000, 50000)

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "crude_type": crude_type,
            "spot_price": spot_price,
            "futures_price": futures_price,
            "hedged_cost": round(hedged_cost, 2),
            "profit_per_ton": round(profit_per_ton, 2),
            "locked_profit": round(total_profit, 2),
            "locked_profit_formatted": f"¥{total_profit/1e4:.0f}万",
            "match_ratio": round(self.match_ratio, 3),
            "match_ratio_formatted": f"{self.match_ratio*100:.1f}%",
            "status": "completed"
        }

        self.locked_profit = total_profit
        self.status = AgentStatus.IDLE
        return result

    def _simulate_positions(self, crude_type: str, spot_price: float):
        """模拟期现匹配持仓"""
        # 模拟不同油种的匹配度
        match_ratios = {
            "沙重": random.uniform(0.92, 0.97),
            "沙轻": random.uniform(0.88, 0.95),
            "巴士拉": random.uniform(0.85, 0.93),
            "伊朗": random.uniform(0.80, 0.90)
        }
        self.match_ratio = match_ratios.get(crude_type, 0.90)

        self.spot_positions = [
            {"type": crude_type, "volume": 30000, "price": spot_price, "hedge_ratio": 0.95}
        ]
        self.futures_hedges = [
            {"contract": "SC", "volume": 28500, "price": spot_price * 0.995}
        ]

    def monitor_arbitrage(self, params: Dict) -> Dict:
        """监控套利机会"""
        region_from = params.get("region_from", "山东")
        region_to = params.get("region_to", "华东")
        product = params.get("product", "汽油")

        # 模拟套利窗口检测
        spread = random.uniform(100, 300)
        transport_cost = random.uniform(150, 200)
        profit = spread - transport_cost

        arbitrage_signal = "打开" if profit > 50 else "关闭"

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "region_from": region_from,
            "region_to": region_to,
            "product": product,
            "spread": round(spread, 2),
            "transport_cost": round(transport_cost, 2),
            "profit": round(profit, 2),
            "arbitrage_signal": arbitrage_signal,
            "recommendation": "套利窗口已打开" if arbitrage_signal == "打开" else "套利空间不足",
            "status": "completed"
        }

        if arbitrage_signal == "打开":
            self.arbitrage_opportunities.append(result)
            self.status = AgentStatus.WARNING
        else:
            self.status = AgentStatus.IDLE

        return result

    def get_capabilities(self) -> List[str]:
        return self.capabilities

    def get_locked_profit(self) -> Dict:
        """获取已锁定利润"""
        return {
            "locked_profit": self.locked_profit,
            "locked_profit_formatted": f"¥{self.locked_profit/1e4:.0f}万",
            "match_ratio": self.match_ratio,
            "match_ratio_formatted": f"{self.match_ratio*100:.1f}%"
        }

    def sync_with_futures_signal(self, signal_data: Dict) -> Optional[Message]:
        """同步期货信号，更新匹配策略"""
        futures_price = signal_data.get("price")
        if futures_price:
            # 重新计算匹配
            return Message(
                msg_type=MessageType.EVENT,
                sender=self.agent_id,
                payload={
                    "event_type": "MATCH_UPDATE",
                    "data": {"futures_price": futures_price, "match_ratio": self.match_ratio}
                }
            )
        return None


# 单元测试
if __name__ == "__main__":
    agent = IntegrationAgent()
    result = agent.match_spot_futures({"crude_type": "沙重", "spot_price": 77.2, "futures_price": 76.8})
    print(f"期现匹配结果: {result}")

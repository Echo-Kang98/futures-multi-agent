"""
销售 Agent
成品报价策略，库存管理
"""
import random
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType


class SalesAgent(BaseAgent):
    """销售Agent"""

    name = "SalesAgent"
    capabilities = ["报价策略", "流向优化", "合同管理", "库存管理", "区域分析"]

    def __init__(self, agent_id: str = "sales_agent"):
        super().__init__(agent_id)
        self.inventories = {}      # 库存
        self.contracts = []        # 合同
        self.price_strategies = {} # 报价策略
        self.flow_distribution = {}  # 流向分布

    def process_message(self, message: Message) -> Optional[Message]:
        """处理消息"""
        if message.header["msg_type"] == MessageType.TASK.value:
            task_type = message.body["payload"].get("task_type")
            if task_type == "quote":
                result = self.generate_quote(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
            elif task_type == "optimize_flow":
                result = self.optimize_flow(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
            elif task_type == "manage_inventory":
                result = self.manage_inventory(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
        return None

    def generate_quote(self, params: Dict) -> Dict:
        """生成报价"""
        self.status = AgentStatus.WORKING

        region = params.get("region", "华东")
        product = params.get("product", "汽油")
        base_price = params.get("base_price", 8200)

        # 模拟区域价差
        region_premium = self._get_region_premium(region)
        price_adjustment = random.uniform(-100, 100)
        final_price = base_price + region_premium + price_adjustment

        # 计算套利窗口
        arbitrage_window = self._check_arbitrage_window(region)

        # 更新流向分布
        self._update_flow_distribution(region, product)

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "region": region,
            "product": product,
            "base_price": base_price,
            "region_premium": round(region_premium, 0),
            "final_price": round(final_price, 0),
            "price_change": round(price_adjustment, 0),
            "arbitrage_window": arbitrage_window,
            "recommendation": f"{region}{product}报价¥{final_price:.0f}/吨，{'上调' if price_adjustment > 0 else '下调'}{abs(price_adjustment):.0f}",
            "status": "completed"
        }

        self.price_strategies[f"{region}_{product}"] = result
        self.status = AgentStatus.IDLE
        return result

    def _get_region_premium(self, region: str) -> float:
        """获取区域升水"""
        premiums = {
            "华东": 50,
            "华南": 80,
            "华北": 30,
            "西南": 100,
            "西北": -20,
            "山东": 0
        }
        return premiums.get(region, 0)

    def _check_arbitrage_window(self, region: str) -> Dict:
        """检查套利窗口"""
        shandong_price = 8200
        region_price = shandong_price + self._get_region_premium(region)
        transport_cost = random.uniform(150, 250)
        profit = region_price - shandong_price - transport_cost

        return {
            "window": "打开" if profit > 50 else "关闭",
            "shandong_price": shandong_price,
            "region_price": round(region_price, 0),
            "transport_cost": round(transport_cost, 0),
            "profit": round(profit, 0),
            "direction": f"山东→{region}" if profit > 0 else "无套利空间"
        }

    def _update_flow_distribution(self, region: str, product: str):
        """更新流向分布"""
        regions = ["山东", "华东", "华南", "华北", "其他"]
        base_dist = [60, 20, 10, 5, 5]

        # 模拟流向调整
        self.flow_distribution = {
            r: max(0, d + random.uniform(-5, 5)) for r, d in zip(regions, base_dist)
        }
        # 归一化
        total = sum(self.flow_distribution.values())
        self.flow_distribution = {k: round(v/total*100, 1) for k, v in self.flow_distribution.items()}

    def optimize_flow(self, params: Dict) -> Dict:
        """优化流向"""
        self.status = AgentStatus.WORKING

        product = params.get("product", "汽油")
        inventory = params.get("inventory", 50000)

        # 模拟优化计算
        optimal_flow = {}
        regions = ["山东", "华东", "华南", "华北", "其他"]
        for region in regions:
            weight = self.flow_distribution.get(region, 20)
            volume = inventory * weight / 100
            optimal_flow[region] = {
                "volume": round(volume, 0),
                "percentage": weight,
                "profit": round(volume * random.uniform(50, 150), 0)
            }

        total_profit = sum([v["profit"] for v in optimal_flow.values()])

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "product": product,
            "total_inventory": inventory,
            "optimal_flow": optimal_flow,
            "flow_distribution": self.flow_distribution,
            "flow_distribution_formatted": " · ".join([f"{k}{v}%" for k, v in self.flow_distribution.items()]),
            "estimated_total_profit": round(total_profit, 0),
            "status": "completed"
        }

        self.status = AgentStatus.IDLE
        return result

    def manage_inventory(self, params: Dict) -> Dict:
        """管理库存"""
        self.status = AgentStatus.WORKING

        product = params.get("product", "汽油")
        action = params.get("action", "status")  # status, restock, deplete

        # 模拟库存数据
        if not self.inventories.get(product):
            self.inventories[product] = {
                "current": random.uniform(30000, 60000),
                "capacity": 80000,
                "safe_level": 20000,
                "turnover_days": random.uniform(5, 15)
            }

        inv = self.inventories[product]
        if action == "restock":
            restock_amount = params.get("amount", 10000)
            inv["current"] = min(inv["current"] + restock_amount, inv["capacity"])
        elif action == "deplete":
            deplete_amount = params.get("amount", 5000)
            inv["current"] = max(inv["current"] - deplete_amount, 0)

        # 计算库存预警
        usage_rate = inv["current"] / inv["capacity"]
        if usage_rate < 0.25:
            alert_level = "danger"
            alert_msg = "库存不足，建议补货"
        elif usage_rate < 0.5:
            alert_level = "warning"
            alert_msg = "库存偏低，关注补货时机"
        else:
            alert_level = "normal"
            alert_msg = "库存充足"

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "product": product,
            "current_inventory": round(inv["current"], 0),
            "capacity": inv["capacity"],
            "usage_rate": round(usage_rate * 100, 1),
            "turnover_days": round(inv["turnover_days"], 1),
            "alert_level": alert_level,
            "alert_message": alert_msg,
            "status": "completed"
        }

        if alert_level != "normal":
            self.status = AgentStatus.WARNING
        else:
            self.status = AgentStatus.IDLE

        return result

    def get_capabilities(self) -> List[str]:
        return self.capabilities

    def get_flow_distribution(self) -> Dict:
        """获取流向分布"""
        return {
            "distribution": self.flow_distribution,
            "formatted": " · ".join([f"{k}{v}%" for k, v in self.flow_distribution.items()])
        }

    def receive_production_signal(self, signal_data: Dict) -> Optional[Message]:
        """接收生产信号，更新库存和报价"""
        yield_change = signal_data.get("yield_change", {})
        if yield_change:
            return Message(
                msg_type=MessageType.EVENT,
                sender=self.agent_id,
                payload={
                    "event_type": "INVENTORY_UPDATE",
                    "data": {"yield_change": yield_change, "recommendation": "根据产量变化调整报价策略"}
                }
            )
        return None


# 单元测试
if __name__ == "__main__":
    agent = SalesAgent()
    result = agent.generate_quote({"region": "华东", "product": "汽油", "base_price": 8200})
    print(f"报价结果: {result}")

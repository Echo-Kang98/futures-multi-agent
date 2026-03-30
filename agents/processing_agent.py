"""
加工+采购 Agent
FCC装置优化、原油报价评估
"""
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType, AgentStatus
from .data.replacements import VESSEL_ETA


class ProcessingAgent(BaseAgent):
    """加工+采购Agent"""

    name = "ProcessingProcurementAgent"
    capabilities = ["FCC优化", "收率优化", "能耗管理", "原油评估", "船期监控"]

    # 装置参数
    DEFAULT_LOAD = 95.0
    OPTIMAL_LOAD = 97.0

    def __init__(self, agent_id: str = "processing_agent"):
        super().__init__(agent_id)
        self.fcc_load = self.DEFAULT_LOAD
        self.yields = {"gasoline": 0.0, "diesel": 0.0, " feedstock": 0.0}
        self.energy_consumption = 0.0
        self.crude_quality = {}

    def process_message(self, message: Message) -> Optional[Message]:
        """处理消息"""
        if message.header["msg_type"] == MessageType.TASK.value:
            task_type = message.body["payload"].get("task_type")
            if task_type == "optimize_fcc":
                result = self.optimize_fcc(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
            elif task_type == "evaluate_crude":
                result = self.evaluate_crude(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
        return None

    def optimize_fcc(self, params: Dict) -> Dict:
        """优化FCC装置"""
        self.status = AgentStatus.WORKING

        target_load = params.get("target_load", self.OPTIMAL_LOAD)
        reaction_temp_delta = params.get("temp_delta", 0)

        # 计算最优负荷
        current_load = self.fcc_load
        load_delta = target_load - current_load

        # 模拟收率计算
        base_gasoline_yield = 47.3
        base_diesel_yield = 38.2

        # 温度升高有利于汽油增产
        temp_factor = 1 + (reaction_temp_delta / 100)
        gasoline_yield = base_gasoline_yield * temp_factor
        diesel_yield = base_diesel_yield * (1 - reaction_temp_delta / 200)

        # 计算增产
        load_factor = target_load / current_load if current_load > 0 else 1
        daily_gasoline_increase = (gasoline_yield - base_gasoline_yield) * load_factor * 10
        daily_diesel_increase = (diesel_yield - base_diesel_yield) * load_factor * 10

        # 能耗估算
        energy_increase = abs(load_delta) * 0.5

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "current_load": round(current_load, 1),
            "target_load": round(target_load, 1),
            "load_change": round(load_delta, 1),
            "reaction_temp_delta": reaction_temp_delta,
            "yields": {
                "gasoline": round(gasoline_yield, 1),
                "diesel": round(diesel_yield, 1),
                "feedstock": round(100 - gasoline_yield - diesel_yield, 1)
            },
            "yields_formatted": f"汽油{gasoline_yield:.1f}% · 柴油{diesel_yield:.1f}%",
            "daily_increase": {
                "gasoline": round(daily_gasoline_increase, 0),
                "diesel": round(daily_diesel_increase, 0)
            },
            "energy_impact": round(energy_increase, 2),
            "recommendation": f"建议上调FCC负荷至{target_load}%，预计日增产汽油 {daily_gasoline_increase:.0f}吨",
            "status": "completed"
        }

        self.fcc_load = target_load
        self.yields = result["yields"]
        self.energy_consumption += energy_increase
        self.status = AgentStatus.IDLE
        return result

    def evaluate_crude(self, params: Dict) -> Dict:
        """评估原油报价"""
        self.status = AgentStatus.WORKING

        crude_type = params.get("crude_type", "沙重")
        offers = params.get("offers", [])  # [{"trader": "维多", "premium": 1.8}, ...]
        date_price = params.get("date_price", 77.5)

        # 评估各贸易商报价
        evaluated = []
        best_offer = None
        best_score = -999

        for offer in offers:
            trader = offer.get("trader", "未知")
            premium = offer.get("premium", 0)

            # 计算得分（价格+升贴水）
            score = -(date_price + premium)
            quality_adjustment = self._get_quality_adjustment(crude_type, trader)
            final_score = score + quality_adjustment

            eval_result = {
                "trader": trader,
                "premium": premium,
                "score": round(final_score, 2),
                "quality_adjustment": quality_adjustment,
                "recommendation": "推荐" if final_score > best_score else ("偏高" if premium > 1.6 else "可接受")
            }
            evaluated.append(eval_result)

            if final_score > best_score:
                best_score = final_score
                best_offer = eval_result

        # 船期ETA（固定估算：中东到中国约10天）
        vessel_eta = VESSEL_ETA

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "crude_type": crude_type,
            "date_price": date_price,
            "evaluated_offers": sorted(evaluated, key=lambda x: x["score"], reverse=True),
            "best_offer": best_offer,
            "vessel_eta": vessel_eta,
            "vessel_eta_formatted": f"{vessel_eta}天后",
            "overall_recommendation": self._get_recommendation(best_offer, vessel_eta),
            "status": "completed"
        }

        self.crude_quality[crude_type] = evaluated
        self.status = AgentStatus.IDLE
        return result

    def _get_quality_adjustment(self, crude_type: str, trader: str) -> float:
        """根据油种和贸易商获取质量调整"""
        adjustments = {
            ("沙重", "嘉能可"): 0.3,
            ("沙重", "维多"): 0.1,
            ("沙重", "道达尔"): 0.2,
            ("沙轻", "嘉能可"): 0.4,
            ("沙轻", "维多"): 0.2,
            ("沙轻", "道达尔"): 0.3,
        }
        return adjustments.get((crude_type, trader), 0.0)

    def _get_recommendation(self, best_offer: Dict, vessel_eta: int) -> str:
        """获取综合建议"""
        if not best_offer:
            return "暂无有效报价，建议观望"
        premium = best_offer.get("premium", 0)
        if premium > 1.8:
            return f"升贴水偏高(+{premium})，建议观望 {min(vessel_eta, 3)} 天"
        elif premium > 1.5:
            return f"升贴水可接受(+{premium})，建议采购1船"
        else:
            return f"升贴水偏低(+{premium})，建议积极采购"

    def get_capabilities(self) -> List[str]:
        return self.capabilities

    def get_current_yields(self) -> Dict:
        """获取当前收率"""
        return {
            "fcc_load": self.fcc_load,
            "yields": self.yields,
            "yields_formatted": f"汽油{self.yields.get('gasoline', 0):.1f}% · 柴油{self.yields.get('diesel', 0):.1f}%"
        }

    def receive_crude_price_signal(self, signal_data: Dict) -> Optional[Message]:
        """接收原油价格信号，评估采购时机"""
        price_change = signal_data.get("price_change", 0)
        if abs(price_change) > 2:
            return Message(
                msg_type=MessageType.EVENT,
                sender=self.agent_id,
                payload={
                    "event_type": "PROCUREMENT_OPPORTUNITY",
                    "data": {"price_change": price_change, "recommendation": "价格波动大，建议评估采购时机"}
                }
            )
        return None


# 单元测试
if __name__ == "__main__":
    agent = ProcessingAgent()
    result = agent.optimize_fcc({"target_load": 97, "temp_delta": 5})
    print(f"FCC优化结果: {result}")

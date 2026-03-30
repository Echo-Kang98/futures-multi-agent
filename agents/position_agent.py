"""
头寸管理 Agent
敞口扫描，风险预警
"""
import random
from typing import Dict, List, Optional
from datetime import datetime
from .base_agent import BaseAgent, Message, MessageType


class PositionAgent(BaseAgent):
    """头寸管理Agent"""

    name = "PositionManagementAgent"
    capabilities = ["VaR计算", "希腊值管理", "敞口扫描", "对冲建议", "风险预警"]

    # 风险阈值配置
    EXPOSURE_WARNING_THRESHOLD = 1.5e8  # 1.5亿预警
    EXPOSURE_DANGER_THRESHOLD = 2.0e8    # 2亿危险
    VAR_CONFIDENCE = 0.95

    def __init__(self, agent_id: str = "position_agent"):
        super().__init__(agent_id)
        self.positions = {}
        self.exposure = 0.0
        self.var = 0.0
        self.greeks = {}
        self.alerts = []

    def process_message(self, message: Message) -> Optional[Message]:
        """处理消息"""
        if message.header["msg_type"] == MessageType.TASK.value:
            task_type = message.body["payload"].get("task_type")
            if task_type == "scan":
                result = self.scan_exposure(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
            elif task_type == "hedge":
                result = self.calculate_hedge(message.body["payload"])
                return Message(
                    msg_type=MessageType.RESULT,
                    sender=self.agent_id,
                    receiver=message.header["sender"],
                    payload=result,
                    correlation_id=message.header["msg_id"]
                )
        return None

    def scan_exposure(self, params: Dict) -> Dict:
        """扫描敞口"""
        self.status = AgentStatus.WORKING

        # 模拟持仓数据
        self._simulate_positions()

        # 计算敞口
        self.exposure = sum([p["notional"] for p in self.positions.values()])

        # 计算VaR
        self.var = self._calculate_var()

        # 计算希腊值
        self.greeks = self._calculate_greeks()

        # 生成预警
        alert_level, alert_msg = self._check_risk_level()

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "exposure": self.exposure,
            "exposure_formatted": f"{self.exposure/1e8:.2f}亿",
            "var": self.var,
            "var_formatted": f"{self.var/1e8:.2f}亿",
            "greeks": self.greeks,
            "positions_count": len(self.positions),
            "alert_level": alert_level,
            "alert_message": alert_msg,
            "status": "completed" if alert_level != "danger" else "warning"
        }

        if alert_level in ["warning", "danger"]:
            self.alerts.append(result)
            self.status = AgentStatus.WARNING
        else:
            self.status = AgentStatus.IDLE

        return result

    def _simulate_positions(self):
        """模拟持仓数据"""
        contracts = ["WTI", "BRENT", "SC", "FU"]
        for i, contract in enumerate(contracts):
            self.positions[contract] = {
                "contract": contract,
                "quantity": random.randint(100, 1000),
                "notional": random.uniform(5e7, 3e8),
                "delta": random.uniform(-0.5, 0.5),
                "gamma": random.uniform(0, 0.1),
                "theta": random.uniform(-0.5, 0),
                "vega": random.uniform(0, 0.2)
            }

    def _calculate_var(self) -> float:
        """计算VaR (Value at Risk)"""
        if not self.exposure:
            return 0.0
        # 简化VaR计算：敞口 * 波动率 * Z值(95% = 1.645)
        volatility = random.uniform(0.1, 0.3)
        z_value = 1.645
        return self.exposure * volatility * z_value

    def _calculate_greeks(self) -> Dict:
        """计算希腊值汇总"""
        return {
            "total_delta": sum([p["delta"] for p in self.positions.values()]),
            "total_gamma": sum([p["gamma"] for p in self.positions.values()]),
            "total_theta": sum([p["theta"] for p in self.positions.values()]),
            "total_vega": sum([p["vega"] for p in self.positions.values()])
        }

    def _check_risk_level(self) -> tuple:
        """检查风险等级"""
        if self.exposure >= self.EXPOSURE_DANGER_THRESHOLD:
            return "danger", f"敞口 {self.exposure/1e8:.2f}亿 > 危险线 {self.EXPOSURE_DANGER_THRESHOLD/1e8:.1f}亿"
        elif self.exposure >= self.EXPOSURE_WARNING_THRESHOLD:
            return "warning", f"敞口 {self.exposure/1e8:.2f}亿 > 预警线 {self.EXPOSURE_WARNING_THRESHOLD/1e8:.1f}亿"
        else:
            return "normal", f"敞口 {self.exposure/1e8:.2f}亿，在可控范围内"

    def calculate_hedge(self, params: Dict) -> Dict:
        """计算对冲方案"""
        target_exposure = params.get("target_exposure", self.EXPOSURE_WARNING_THRESHOLD)
        current = self.exposure
        reduce_ratio = max(0, (current - target_exposure) / current) if current > 0 else 0

        # 建议对冲手数
        hedge_contracts = ["SC", "WTI"]
        hedge_amounts = {}
        for contract in hedge_contracts:
            hedge_amounts[contract] = {
                "action": "卖出",
                "quantity": int(reduce_ratio * random.randint(100, 500)),
                "estimated_cost": reduce_ratio * current * 0.001
            }

        result = {
            "agent": self.name,
            "timestamp": datetime.utcnow().isoformat(),
            "current_exposure": current,
            "target_exposure": target_exposure,
            "reduce_ratio": round(reduce_ratio, 3),
            "hedge_recommendations": hedge_amounts,
            "expected_new_exposure": current * (1 - reduce_ratio),
            "status": "completed"
        }

        return result

    def get_capabilities(self) -> List[str]:
        return self.capabilities

    def get_active_alerts(self) -> List[Dict]:
        """获取活跃预警"""
        return self.alerts[-10:] if self.alerts else []

    def receive_trading_signal(self, signal_data: Dict) -> Optional[Message]:
        """接收期货信号，评估对冲需求"""
        action = signal_data.get("signal", {}).get("action")
        if action in ["做空", "做多"]:
            # 信号可能导致敞口变化，需要重新扫描
            scan_result = self.scan_exposure({})
            return Message(
                msg_type=MessageType.EVENT,
                sender=self.agent_id,
                payload={
                    "event_type": "EXPOSURE_UPDATE",
                    "data": scan_result
                }
            )
        return None


# 单元测试
if __name__ == "__main__":
    agent = PositionAgent()
    result = agent.scan_exposure({})
    print(f"头寸扫描结果: {result}")

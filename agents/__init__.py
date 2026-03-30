"""
数字炼厂五大板块Agent系统 - 初始化模块
"""
from typing import Dict
from .base_agent import BaseAgent, Message, MessageType, AgentStatus
from .futures_agent import FuturesAgent
from .position_agent import PositionAgent
from .integration_agent import IntegrationAgent
from .processing_agent import ProcessingAgent
from .sales_agent import SalesAgent

__all__ = [
    "BaseAgent",
    "Message",
    "MessageType",
    "AgentStatus",
    "FuturesAgent",
    "PositionAgent",
    "IntegrationAgent",
    "ProcessingAgent",
    "SalesAgent",
]

# Agent注册表
AGENT_REGISTRY = {
    "futures_agent": FuturesAgent,
    "position_agent": PositionAgent,
    "integration_agent": IntegrationAgent,
    "processing_agent": ProcessingAgent,
    "sales_agent": SalesAgent,
}


def get_agent(agent_id: str) -> BaseAgent:
    """获取Agent实例"""
    agent_class = AGENT_REGISTRY.get(agent_id)
    if agent_class:
        return agent_class(agent_id)
    raise ValueError(f"Unknown agent: {agent_id}")


def list_agents() -> Dict[str, str]:
    """列出所有可用Agent"""
    return {aid: cls.name for aid, cls in AGENT_REGISTRY.items()}

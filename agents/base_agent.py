"""
数字炼厂五大板块Agent系统 - 基础Agent框架
基于 refinery_demo 架构开发
"""
import json
import uuid
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any
from abc import ABC, abstractmethod


class MessageType(Enum):
    TASK = "TASK"
    RESULT = "RESULT"
    EVENT = "EVENT"
    ERROR = "ERROR"
    HEARTBEAT = "HEARTBEAT"


class AgentStatus(Enum):
    IDLE = "idle"
    WORKING = "working"
    WARNING = "warning"
    ERROR = "error"


class Message:
    """标准消息协议"""
    def __init__(
        self,
        msg_type: MessageType,
        sender: str,
        receiver: str = "*",
        payload: Dict = None,
        correlation_id: str = None
    ):
        self.header = {
            "msg_id": str(uuid.uuid4()),
            "msg_type": msg_type.value,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "sender": sender,
            "receiver": receiver,
            "correlation_id": correlation_id,
            "version": "1.0"
        }
        self.body = {
            "payload": payload or {},
            "metadata": {
                "priority": 5,
                "retry_count": 0
            }
        }

    def to_dict(self) -> Dict:
        return {"header": self.header, "body": self.body}

    @classmethod
    def from_dict(cls, data: Dict) -> "Message":
        msg = cls(MessageType(data["header"]["msg_type"]),
                  data["header"]["sender"], data["header"]["receiver"])
        msg.header = data["header"]
        msg.body = data["body"]
        return msg

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> "Message":
        return cls.from_dict(json.loads(json_str))


class BaseAgent(ABC):
    """Agent基类"""
    name: str = "BaseAgent"
    capabilities: List[str] = []

    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.status = AgentStatus.IDLE
        self.last_heartbeat = datetime.utcnow()
        self.message_queue: List[Message] = []
        self.subscriptions: List[str] = []

    @abstractmethod
    def process_message(self, message: Message) -> Optional[Message]:
        """处理收到的消息，返回响应消息（可选）"""
        pass

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        """返回Agent能力列表"""
        return self.capabilities

    def send_heartbeat(self) -> Message:
        """发送心跳"""
        return Message(
            msg_type=MessageType.HEARTBEAT,
            sender=self.agent_id,
            payload={"status": self.status.value}
        )

    def send_event(self, event_type: str, data: Dict) -> Message:
        """发送事件"""
        return Message(
            msg_type=MessageType.EVENT,
            sender=self.agent_id,
            payload={"event_type": event_type, "data": data}
        )

    def send_error(self, error_msg: str, context: Dict = None) -> Message:
        """发送错误"""
        return Message(
            msg_type=MessageType.ERROR,
            sender=self.agent_id,
            payload={"error": error_msg, "context": context or {}}
        )

    def handle_task(self, task_data: Dict) -> Dict:
        """处理任务（由子类实现）"""
        return {"status": "completed", "result": {}}

    def check_health(self) -> bool:
        """健康检查"""
        return (datetime.utcnow() - self.last_heartbeat).seconds < 60

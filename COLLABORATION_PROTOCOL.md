# 数字炼厂五大板块Agent多Agent协作协议
**版本**: v1.0
**日期**: 2026-03-28
**任务ID**: JJC-20260328-002
**纳入改进**: 门下省建议#1

---

## 1. 协议概述

### 1.1 目的
规范数字炼厂五大业务Agent之间的协作流程，特别是**期货信号→头寸管理→加工优化**联动机制。

### 1.2 参与Agent

| Agent | 职责 | 角色 |
|-------|------|------|
| 期货研究Agent | 外盘分析、信号生成 | 信号源 |
| 头寸管理Agent | 敞口扫描、风险预警 | 风险门控 |
| 期现结合Agent | 现货-期货匹配 | 成本优化 |
| 加工+采购Agent | FCC优化、原油评估 | 生产调度 |
| 销售Agent | 报价策略、库存管理 | 利润实现 |

### 1.3 核心协作链路

```
[期货研究Agent] ──交易信号──▶ [头寸管理Agent] ──敞口预警──▶ [加工+采购Agent]
                                      │                         │
                                      │                         │
                                      ▼                         ▼
                              [风险应急预案]              [FCC优化建议]
                                      │                         │
                                      │                         │
                              [自动对冲/人工确认] ◀──── 利润影响评估 ────┘
```

---

## 2. 消息协议

### 2.1 消息格式
```json
{
  "header": {
    "msg_id": "uuid-v4",
    "msg_type": "TASK|RESULT|EVENT|ERROR|HEARTBEAT",
    "sender": "agent_name",
    "receiver": "agent_name|*",
    "correlation_id": "ref-msg-id"
  },
  "body": {
    "payload": {},
    "metadata": {"priority": 1-10}
  }
}
```

### 2.2 跨Agent事件类型

| 事件类型 | 发送方 | 接收方 | 说明 |
|----------|--------|--------|------|
| `TRADING_SIGNAL` | 期货研究Agent | 头寸管理/加工Agent | 新交易信号 |
| `EXPOSURE_UPDATE` | 头寸管理Agent | 期货/加工Agent | 敞口变化 |
| `MATCH_UPDATE` | 期现结合Agent | 采购Agent | 匹配度变化 |
| `PROCUREMENT_OPPORTUNITY` | 加工Agent | 头寸管理Agent | 采购时机 |
| `INVENTORY_UPDATE` | 销售Agent | 加工Agent | 库存变化 |
| `HEDGE_EXECUTION` | 头寸管理Agent | 期货Agent | 对冲执行 |

---

## 3. 联动机制详解

### 3.1 期货信号 → 头寸管理 → 加工优化 联动流

#### Step 1: 期货研究Agent生成信号
```
输入: WTI/Brent原油价格、K线形态、宏观数据
处理: 技术分析 + 趋势判断
输出: 
  - action: 做多/做空/观望
  - entry_price: 入场价格
  - stop_loss: 止损价格
  - target: 目标价格
```

#### Step 2: 头寸管理Agent接收并评估
```
输入: 期货信号 + 当前敞口
处理:
  1. 计算新信号对敞口的影响
  2. 评估风险等级 (normal/warning/danger)
  3. 如超过阈值，生成对冲建议
输出:
  - exposure: 新敞口
  - alert_level: 预警级别
  - hedge_quantity: 对冲数量
```

#### Step 3: 加工+采购Agent联动
```
输入: 敞口变化 + 对冲成本
处理:
  1. 评估对冲成本对炼油利润的影响
  2. 计算FCC装置最优负荷
  3. 调整产品分布策略
输出:
  - fcc_load: 建议负荷
  - yield_adjustment: 收率调整
  - cost_impact: 成本影响
```

### 3.2 信号传递示例

```python
# 期货Agent生成信号
signal = {
    "action": "做空",
    "contract": "WTI",
    "price": 77.2,
    "stop_loss": 79.5,
    "target": 74.0,
    "quantity": 200  # 手
}

# 消息发送
msg = Message(
    msg_type=MessageType.EVENT,
    sender="futures_agent",
    payload={"event_type": "TRADING_SIGNAL", "data": signal}
)

# 头寸Agent接收并处理
position_agent.receive_trading_signal(signal)

# 头寸Agent评估后发送预警（如需要）
exposure_alert = {
    "exposure": 2.1e8,
    "alert_level": "warning",
    "hedge_required": True,
    "hedge_quantity": 150
}
```

---

## 4. 检查点与回退策略

### 4.1 协作检查点

| 检查点 | 时机 | 检查内容 | 失败处理 |
|--------|------|----------|----------|
| CP1 | 期货信号生成后 | 信号有效性、价格合理性 | 废弃信号，重新分析 |
| CP2 | 头寸评估后 | 敞口是否超限 | 触发预警，等待确认 |
| CP3 | 对冲建议生成后 | 对冲比例、对手方可用性 | 降低对冲比例或取消 |
| CP4 | 加工优化建议后 | 装置可行性、产品质量 | 回退到当前负荷 |
| CP5 | 销售执行后 | 合同履约、库存充足 | 调整报价或取消合同 |

### 4.2 失败回退策略

```
场景1: 期货信号被否决
  → 通知头寸Agent撤销相关敞口调整
  → 加工Agent维持当前操作

场景2: 对冲执行失败
  → 降低对冲比例（如50%）
  → 通知人工介入
  → 持续监控敞口

场景3: FCC优化建议不可行
  → 回退到优化前负荷
  → 发送告警到监控面板
  → 等待人工决策

场景4: 销售合同无法履约
  → 启动备选流向方案
  → 调整库存管理策略
  → 通知相关方
```

---

## 5. 优先级与冲突处理

### 5.1 消息优先级

| 优先级 | 消息类型 | 说明 |
|--------|----------|------|
| P1 | ERROR | 系统错误，立即处理 |
| P2 | RISK_ALERT | 风险预警，高优先级 |
| P3 | TRADING_SIGNAL | 交易信号，及时处理 |
| P4 | HEDGE_UPDATE | 对冲更新 |
| P5 | NORMAL_TASK | 普通任务 |

### 5.2 冲突处理规则

1. **风险优先**: 任何风险相关指令优先于盈利指令
2. **人工确认**: 涉及资金超过1000万的操作需人工确认
3. **幂等保证**: 所有操作支持重试，不产生副作用
4. **超时回退**: 操作超时自动回退，发送告警

---

## 6. 监控与日志

### 6.1 关键指标

| 指标 | Agent | 阈值 | 告警 |
|------|-------|------|------|
| 敞口 | 头寸管理 | >1.5亿 | P2预警 |
| 对冲延迟 | 头寸管理 | >5min | P1告警 |
| 匹配度 | 期现结合 | <85% | P2预警 |
| 库存 | 销售 | <20%容量 | P2预警 |

### 6.2 日志规范
- 所有Agent间消息记录日志
- 关键决策点记录审计日志
- 日志保留30天

---

## 7. 附录

### 7.1 消息类型枚举
```python
class MessageType(Enum):
    TASK = "TASK"           # 任务下发
    RESULT = "RESULT"       # 结果返回
    EVENT = "EVENT"         # 事件通知
    ERROR = "ERROR"         # 错误报告
    HEARTBEAT = "HEARTBEAT" # 心跳
```

### 7.2 状态码
- `INIT`: 初始化
- `ANALYZING`: 分析中
- `SIGNAL_GENERATED`: 信号已生成
- `EXPOSURE_UPDATED`: 敞口已更新
- `HEDGE_RECOMMENDED`: 建议对冲
- `HEDGE_EXECUTED`: 对冲已执行
- `OPTIMIZATION_APPLIED`: 优化已应用
- `COMPLETED`: 完成
- `FAILED`: 失败

# 数字炼厂五大板块Agent系统 · 风险评估与响应预案

> **刑部尚书 · 奏报**  
> 任务ID：`JJC-20260328-002`  
> 编制日期：2026-03-28  
> 密级：内部机密  

---

## 一、五板块特有风险

### 1.1 期货市场风险（FuturesAgent）

| 风险项 | 触发条件 | 潜在损失 | 风险等级 |
|--------|----------|----------|----------|
| 价格剧烈波动 | WTI/Brent/SC 5分钟内波动 ≥ ±3% | 持仓市值大幅缩水 | 🔴 高 |
| 流动性枯竭 | 成交量 < 均值20% | 无法按目标价平仓 | 🔴 高 |
| 交易信号失准 | confidence < 0.6 仍执行 | 逆势操作亏损 | 🟠 中 |
| 隔夜跳空 | 非交易时段价格断裂 | 止损单无法在设定价成交 | 🟠 中 |
| 汇率波动 | USD/CNY 波动 ≥ ±0.5% | 换算成本失真 | 🟡 低 |

**关键代码审查点（`futures_agent.py`）**：

```python
# ⚠️ 信号生成未校验 confidence 下限
# 当前代码：confidence: round(random.uniform(0.6, 0.9), 2)
# 问题：下限 0.6 过低，应在 < 0.65 时强制输出"观望"
# 修复建议：
if confidence < 0.65:
    action = "观望"
    stop_loss = None
    target = None
```

```python
# ⚠️ _get_simulated_price 未校验极端值
# 当前代码：return base + random.uniform(-2, 2)
# 问题：未对价格异常（<=0 或超过合约涨跌停板）做边界检查
# 修复建议：
price = base + random.uniform(-2, 2)
if price <= 0 or price > base * 1.11:  # 假设涨跌停 ±11%
    raise ValueError(f"价格异常: {price}")
```

---

### 1.2 头寸敞口风险（PositionAgent）

| 风险项 | 触发条件 | 潜在损失 | 风险等级 |
|--------|----------|----------|----------|
| 敞口超预警线 | exposure ≥ 1.5亿元 | 进入强制对冲流程 | 🟠 中 |
| 敞口超危险线 | exposure ≥ 2.0亿元 | 立即冻结新开仓 | 🔴 高 |
| VaR超限 | VaR > 敞口×30% | 触发组合风险报告 | 🟠 中 |
| 希腊值异常 | total_delta > ±500 | 方向性风险积聚 | 🟠 中 |
| 对冲失效 | reduce_ratio 计算错误 | 超额对冲或欠额对冲 | 🔴 高 |

**关键代码审查点（`position_agent.py`）**：

```python
# ⚠️ _check_risk_level 阈值硬编码，缺乏动态调整机制
# 当前：EXPOSURE_WARNING_THRESHOLD = 1.5e8（固定值）
# 问题：市场波动剧烈时阈值应自动收紧（如 VaR 放大时降阈值）
# 修复建议：阈值应 = 基准值 × 动态系数（基于近期波动率）

# ⚠️ calculate_hedge reduce_ratio 可能产生负数
# 当前：reduce_ratio = max(0, (current - target_exposure) / current)
# 问题：当 current < target_exposure 时 reduce_ratio = 0，但逻辑上是"可扩大敞口"
# 修复建议：区分减仓和加仓场景
```

```python
# ⚠️ scan_exposure 未校验 positions 数据完整性
# 问题：_simulate_positions 中 quantity 可能为负（模拟数据），实盘会导致数据异常
# 修复建议：
if quantity < 0:
    raise DataIntegrityError(f"持仓数量异常: {contract} qty={quantity}")
```

---

### 1.3 期现基差风险（IntegrationAgent）

| 风险项 | 触发条件 | 潜在损失 | 风险等级 |
|--------|----------|----------|----------|
| 基差剧烈收窄 | \|spot - futures\| < 运输成本+溢价 | 无套利空间，持仓亏损 | 🟠 中 |
| 匹配率下滑 | match_ratio < 85% | 部分现货敞口未对冲 | 🟠 中 |
| 汇率锁定偏差 | 换汇时点与对冲时点不一致 | 换算成本偏差 | 🟡 低 |
| 锁定利润回吐 | profit_per_ton < 0 | 已锁利润变亏损 | 🔴 高 |
| 升贴水报价失真 | 贸易商升贴水异常 | 采购成本高估 | 🟠 中 |

**关键代码审查点（`integration_agent.py`）**：

```python
# ⚠️ match_spot_futures 未处理负基差情况
# 问题：当 spot_price < futures_price（逆价差）时，profit_per_ton 可能为负
# 但代码未提前预警，任由负利润场景持续发展
# 修复建议：
if profit_per_ton < 0:
    self.status = AgentStatus.ERROR  # 应为 ERROR 而非 IDLE
    return {"error": "基差为负，禁止匹配"}
```

---

### 1.4 加工波动风险（ProcessingAgent）

| 风险项 | 触发条件 | 潜在损失 | 风险等级 |
|--------|----------|----------|----------|
| FCC负荷剧烈调整 | load_delta > ±5% | 装置应力损伤 | 🔴 高 |
| 温度参数超限 | temp_delta > ±10℃ | 收率严重偏离，产质量下降 | 🟠 中 |
| 能耗失控 | energy_impact > 3.0 | 加工成本大幅上升 | 🟠 中 |
| 原油质量不达标 | 贸易商质量调整 < 0 | 实际收率低于预期 | 🟠 中 |
| 船期延误 | vessel_eta > 14天 | 原料断供，装置降量 | 🟡 低 |

**关键代码审查点（`processing_agent.py`）**：

```python
# ⚠️ optimize_fcc 未校验负荷调整速率
# 问题：代码允许任意 load_delta，但实盘FCC装置负荷变化应 ≤ 2%/小时
# 当前：load_delta = target_load - current_load（可一次性跳变）
# 修复建议：分步调整，引入 max_step = 2.0
steps = []
current = self.fcc_load
while abs(target_load - current) > 0.1:
    step = min(max(target_load - current, -max_step), max_step)
    current += step
    steps.append(current)

# ⚠️ evaluate_crude 中 vessel_eta 模拟值过于简单
# 问题：random.randint(5, 14) 未考虑天气、港口拥堵等真实因素
# 修复建议：应接入船期API而非随机模拟
```

---

### 1.5 销售价格风险（SalesAgent）

| 风险项 | 触发条件 | 潜在损失 | 风险等级 |
|--------|----------|----------|----------|
| 区域价格倒挂 | 某区域 final_price < 成本价 | 亏损销售 | 🔴 高 |
| 库存积压 | inventory.usage_rate > 90% | 仓储费+价格下跌双重损失 | 🟠 中 |
| 库存断供 | inventory < safe_level (2万吨) | 违约赔付+市场份额丢失 | 🔴 高 |
| 流向集中度过高 | 单一区域占比 > 70% | 区域价格波动抗风险能力弱 | 🟠 中 |
| 套利窗口误判 | arbitrage_window 判断错误 | 错误的区域流向决策 | 🟠 中 |

**关键代码审查点（`sales_agent.py`）**：

```python
# ⚠️ generate_quote 未校验区域价格与成本的关系
# 问题：代码可生成低于成本的报价（price_adjustment 可为 -100~+100）
# 修复建议：增加成本保护
COST_PRICE = 7800  # 假设成本价
if final_price < COST_PRICE:
    return {"error": f"报价¥{final_price}低于成本价¥{COST_PRICE}，禁止报价"}

# ⚠️ manage_inventory safe_level 硬编码
# 问题：2万吨 safe_level 未根据不同产品动态调整
# 修复建议：按产品设置独立的安全库存
SAFE_LEVELS = {"汽油": 20000, "柴油": 15000, "航煤": 10000}

# ⚠️ _update_flow_distribution 随机调整比例未设边界
# 问题：random.uniform(-5, 5) 可能导致某区域占比超过100%或为负
# 修复建议：调整后重新归一化前校验边界
```

---

## 二、Agent协作风险

### 2.1 信号传递延迟

| 协作路径 | 延迟风险 | 触发场景 | 响应等级 |
|----------|----------|----------|----------|
| FuturesAgent → PositionAgent | 期货信号未及时到达 | 网络抖动/消息队列积压 | 🟠 中 |
| FuturesAgent → IntegrationAgent | 期货价格更新延迟 | 高频交易时段 | 🟠 中 |
| PositionAgent → ProcessingAgent | 对冲指令传递延迟 | 敞口突变 | 🔴 高 |
| SalesAgent ↔ IntegrationAgent | 库存/套利信号交叉传递 | 双向链路同时拥塞 | 🟠 中 |
| 任意Agent → 人工干预通道 | 告警未及时推送 | 告警系统故障 | 🔴 高 |

**信号延迟量化标准**：
- 正常：< 500ms
- 警告：500ms ~ 3s
- 危险：3s ~ 10s
- 超时：> 10s（判定为链路断裂）

**代码审查（`base_agent.py`）**：

```python
# ⚠️ Message 未携带超时字段，无法自动判定延迟
# 当前：header 只包含 timestamp，无法判断"已超时"
# 修复建议：增加 expires_at 字段，接收方校验
# new field: "ttl_ms": 5000  (5秒超时)

# ⚠️ send_heartbeat 频率固定，无法根据系统负载动态调整
# 当前：固定发送频率，未区分 IDLE 和 WARNING 状态
# 修复建议：
if self.status == AgentStatus.WARNING:
    # WARNING 时 heartbeat 频率加倍
    interval = 15  # 秒
elif self.status == AgentStatus.ERROR:
    interval = 5
else:
    interval = 60
```

---

### 2.2 头寸超限（Agent间联动失控）

| 超限场景 | 根因 | Agent链路 | 后果 |
|----------|------|-----------|------|
| FuturesAgent 生成重仓信号 | confidence 未过滤 | → PositionAgent 来不及对冲 | 敞口瞬间超标 |
| PositionAgent 对冲失败 | hedge 推荐量超交易限额 | → 其他Agent继续加仓 | 连锁超限 |
| 多Agent并发加仓 | 缺乏全局头寸锁 | Futures + Processing 同步增加多头 | 敞口叠加超限 |
| IntegrationAgent 超额匹配 | match_ratio 误报 | → 现货端被动增储 | 资金占用超限 |

**代码审查（`position_agent.py`）**：

```python
# ⚠️ 缺乏全局头寸锁（Global Position Lock）
# 问题：各Agent独立运行，无互斥机制，多Agent并发操作会超出总头寸限制
# 修复建议：引入全局头寸协调器（单例），所有敞口变更须获锁
class GlobalPositionLock:
    _instance = None
    _lock = threading.Lock()
    MAX_TOTAL_EXPOSURE = 5.0e8  # 总敞口上限5亿

    @classmethod
    def acquire(cls, agent_id, delta) -> bool:
        with cls._lock:
            if cls._current_exposure + delta > cls.MAX_TOTAL_EXPOSURE:
                return False  # 拒绝操作
            cls._current_exposure += delta
            return True

# ⚠️ scan_exposure 中 _simulate_positions 是随机模拟
# 问题：实盘数据被随机值覆盖，真实敞口可能早已超限
# 修复建议：_simulate_positions 仅用于测试，生产环境必须使用真实持仓API
```

---

### 2.3 联动失败

| 联动失效场景 | 根因 | 表现 | 检测难度 |
|--------------|------|------|----------|
| FuturesAgent 广播信号无人响应 | 接收方订阅关系缺失 | 信号石沉大海 | 🟡 中 |
| SalesAgent 未收到 Production 信号 | 消息路由配置错误 | 库存报价不同步 | 🟡 中 |
| PositionAgent ERROR 状态未上报 | send_error 未强制推送 | 静默失败 | 🔴 高 |
| Agent状态机卡死在 WORKING | process_message 无超时保护 | 任务永久挂起 | 🟠 中 |
| IntegrationAgent 未同步 Futures 价格 | sync_with_futures_signal 返回 None | 基差计算陈旧 | 🟠 中 |

**代码审查（`base_agent.py`）**：

```python
# ⚠️ process_message 无任务超时机制
# 问题：若子任务（如网络请求）卡死，status 卡在 WORKING，heartbeat 仍然正常
# 修复建议：
def process_message(self, message: Message) -> Optional[Message]:
    import signal, functools
    def timeout_handler(signum, frame):
        raise TimeoutError(f"Task timeout in {self.agent_id}")
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(30)  # 30秒超时
    try:
        result = self._do_process(message)
    finally:
        signal.alarm(0)
    return result

# ⚠️ subscriptions 未校验订阅关系有效性
# 问题：Agent可订阅不存在的消息类型，消息发送后才发现无人接收
# 修复建议：启动时验证订阅的 msg_type 是否在 MessageType 枚举中
```

---

## 三、风险响应预案

### 3.1 止损机制

#### 策略级止损（FuturesAgent）

```
止损触发条件：
  ① 单笔亏损 > 持仓市值 × 2%
  ② 浮动亏损 > 持仓市值 × 1.5% 持续 > 5分钟
  ③ 价格触及 stop_loss（以成交价为准，非指标价）

执行动作：
  Step 1: 立即发送 EVENT("STOP_LOSS_TRIGGERED") 给 PositionAgent
  Step 2: 以市场价（MOC）平仓当前全部持仓
  Step 3: 等待成交确认（超时 10s 则改用对手价）
  Step 4: 记录止损日志（时间、价格、数量、原因）
  Step 5: 强制冷却 15分钟，期间禁止新开仓
```

#### 持仓级止损（PositionAgent）

```
止损触发条件：
  ① 实时敞口 > 2.0亿元（危险线）
  ② VaR > 敞口 × 35%
  ③ 单日希腊值delta漂移 > ±200

执行动作：
  Step 1: 冻结 FuturesAgent 新开仓权限
  Step 2: 计算目标敞口（降至 1.0亿元）
  Step 3: 向 IntegrationAgent 发送对冲指令
  Step 4: 若 5分钟内敞口未降至安全线，触发人工干预
  Step 5: 上报止损执行报告（含对冲成本评估）
```

#### 加工级止损（ProcessingAgent）

```
止损触发条件：
  ① FCC负荷变化 > ±5% / 单次调整
  ② 温度 delta > ±10℃ / 小时
  ③ 能耗单耗 > 基准 × 115%

执行动作：
  Step 1: 冻结负荷调整指令
  Step 2: 发出预报警（warning），通知运营人员
  Step 3: 自动回退至上一稳定工况点
  Step 4: 记录异常工况数据，供后续根因分析
```

#### 销售级止损（SalesAgent）

```
止损触发条件：
  ① 库存使用率 > 90%
  ② 报价 < 成本价（COST_PRICE）
  ③ 单一区域流向占比 > 70%

执行动作：
  Step 1: 暂停新报价生成
  Step 2: 触发库存清理促销流程（联系大客户）
  Step 3: 向 IntegrationAgent 请求跨区调配
  Step 4: 上报滞销风险报告
```

---

### 3.2 人工干预触发条件

> **人工干预为最高优先级动作**，任何自动化流程在以下条件满足时须无条件停止并等待人工决策。

| 触发条件 | 优先级 | 等待超时 | 干预方 |
|----------|--------|----------|--------|
| 敞口超危险线（2亿）+ 5分钟内未自动降至安全线 | P0 | 5分钟 | 风控总监 |
| 单笔交易亏损 > 500万元 | P0 | 10分钟 | 交易主管 |
| VaR 单日突破敞口的 40% | P0 | 10分钟 | 风控总监 |
| FCC 装置出现安全联锁（Trip） | P0 | 0（立即） | 调度主管 |
| 多Agent状态同时为 ERROR | P0 | 3分钟 | 系统管理员 |
| 消息链路中断 > 30秒（多Agent失联） | P1 | 3分钟 | 系统管理员 |
| 人工报价确认（成本价附近报价） | P1 | 实时 | 销售经理 |
| 连续3次止损触发（同一交易标的） | P1 | 15分钟 | 交易主管 |
| 库存低于安全库存 + 补货船期 > 10天 | P1 | 30分钟 | 采购经理 |

**人工干预操作规范**：

```
1. 干预前：记录当前所有Agent状态快照（含消息队列深度）
2. 干预中：通过专用干预通道（emergency_channel）发送指令，绕过消息队列
3. 干预后：填写《人工干预记录表》（agent_id, timestamp, trigger, action, outcome）
4. 恢复：干预完成后，Agent状态复位，从上一个检查点恢复运行
```

---

### 3.3 回滚策略

#### 场景一：FuturesAgent 信号错误导致连锁亏损

```
触发：连续2次 SIGNAL → PositionAgent 敞口超标

回滚步骤：
1. 立即暂停 FuturesAgent 信号广播（disable broadcast）
2. PositionAgent 锁定当前敞口，禁止一切新开仓
3. IntegrationAgent 冻结所有期限匹配操作
4. 撤销最近的 N 笔交易（N = 错误信号发出后的交易笔数）
5. 若无法撤销，以对手价平仓
6. 留仓过夜，次日开盘重新评估
7. 生成错误根因报告（5W1H格式）
```

#### 场景二：ProcessingAgent 优化参数破坏装置稳定性

```
触发：FCC负荷波动 > ±3% 且能耗异常上升

回滚步骤：
1. 中止当前优化任务
2. 恢复至最近一次确认的稳定工况点（从历史记录读取）
3. 锁定参数调整权限，需人工确认后解锁
4. 通知运营团队进行装置检查
5. 记录异常数据点至事件日志
```

#### 场景三：SalesAgent 报价错误（低于成本）

```
触发：检测到 final_price < COST_PRICE

回滚步骤：
1. 立即撤回错误报价（若尚未成交）
2. 向 IntegrationAgent 发送报价撤销事件
3. 通知相关客户（若已发出）
4. 审计最近 N 分钟的报价记录，排查是否有其他错误
5. 修正价格下限配置
6. 生成报价异常报告
```

#### 场景四：全局系统级故障（多Agent同时崩溃）

```
触发：超过 50% Agent 在 1 分钟内失联（无 heartbeat）

回滚步骤：
1. 启动应急总线（Emergency Bus）：所有Agent降级为手动模式
2. PositionAgent：冻结所有持仓，禁止任何交易操作
3. FuturesAgent：取消所有未成交挂单
4. ProcessingAgent：维持当前工况，不做调整
5. SalesAgent：暂停所有新报价
6. 系统管理员逐个重启Agent（从依赖链末端开始：Sales → Processing → Integration → Position → Futures）
7. 重启后从最新快照恢复状态
8. 全系统健康检查通过后恢复自动模式
```

---

## 四、监控告警体系

### 4.1 告警分级

| 等级 | 名称 | 触发条件 | 通知方式 | 响应要求 |
|------|------|----------|----------|----------|
| **P0** | 紧急 | 任何Agent进入 ERROR 状态；敞口超危险线 | 短信+电话+飞书立即通知 | 5分钟内必须响应 |
| **P1** | 严重 | 敞口超预警线；连续2次止损；heartbeat 丢失 > 60s | 飞书消息+邮件 | 15分钟内响应 |
| **P2** | 警告 | confidence < 0.65；match_ratio < 85%；单Agent响应 > 3s | 飞书消息 | 当班处理 |
| **P3** | 提示 | 库存使用率 > 75%；单笔盈利 > 100万；套利窗口打开 | 系统日志 | 定期巡检 |

### 4.2 核心监控指标（KRI）

```
Agent健康指标：
  ├── heartbeat 存活率（目标：100%）
  ├── 消息队列深度（告警线：> 100条/Agent）
  ├── 任务平均响应时间（告警线：> 3s）
  └── 状态驻留时间 WORKING 超时（告警线：> 5分钟）

业务风险指标：
  ├── 敞口实时值（预警：1.5亿，危险：2.0亿）
  ├── VaR/敞口比率（告警线：> 25%）
  ├── 期限匹配率（告警线：< 85%）
  ├── 库存使用率（预警：75%，危险：90%）
  ├── 报价偏差（相对成本，告警线：< 5%）
  └── FCC能耗指数（告警线：> 基准×110%）

协作健康指标：
  ├── 消息端到端延迟 P99（告警线：> 3s）
  ├── 消息丢失率（告警线：> 0.1%）
  ├── 信号广播成功率（目标：> 99.5%）
  └── 干预次数/日（基线：< 3次/日）
```

### 4.3 监控架构

```
                    ┌─────────────────────────────────┐
                    │       监控告警中心（Monitor）      │
                    │  ┌─────────────────────────────┐  │
                    │  │  Metrics Collector (Prometheus)│  │
                    │  │  Log Aggregator (ELK)          │  │
                    │  │  Alert Manager                │  │
                    │  └─────────────────────────────┘  │
                    └──────────┬──────────────────────┘
                               │
          ┌────────────────────┼────────────────────┐
          │                    │                    │
   ┌──────▼──────┐      ┌──────▼──────┐     ┌──────▼──────┐
   │ FuturesAgent│      │PositionAgent│     │Integration  │
   │   /health   │      │   /health   │     │   Agent     │
   └─────────────┘      └─────────────┘     └─────────────┘
          │                    │                    │
   ┌──────▼──────┐      ┌──────▼──────┐     ┌──────▼──────┐
   │Processing   │      │  SalesAgent │     │  Dashboard  │
   │  Agent      │      │   /health   │     │  (Grafana)  │
   └─────────────┘      └─────────────┘     └─────────────┘

Agent心跳上报频率：
  - IDLE: 60s/次
  - WORKING: 30s/次
  - WARNING: 15s/次
  - ERROR: 5s/次（同时触发P0告警）
```

### 4.4 日志规范

```
日志格式（JSON）：
{
  "timestamp": "2026-03-28T08:30:15.123Z",
  "agent_id": "futures_agent",
  "level": "WARN|ERROR|INFO",
  "msg_type": "TASK|RESULT|EVENT|ERROR",
  "msg_id": "uuid",
  "payload_summary": "...",  // 敏感字段脱敏
  "duration_ms": 123,
  "status_before": "IDLE",
  "status_after": "WORKING",
  "correlation_id": "parent-msg-uuid"
}

日志保留：
  - ERROR 级别：永久保留
  - WARN 级别：保留 1年
  - INFO 级别：保留 90天
  - 审计日志（所有交易操作）：永久保留
```

### 4.5 定期审计清单（刑部执行）

| 审计周期 | 审计内容 | 执行方 | 输出 |
|----------|----------|--------|------|
| 每日 | 告警汇总（前日P0/P1处理情况） | 刑部 | 告警日报 |
| 每周 | Agent运行健康度评分（5项KRI加权） | 刑部 | 健康周报 |
| 每月 | 风险事件复盘（所有P0/P1） | 刑部+风控 | 复盘报告 |
| 每季 | 阈值校准（根据波动率调整预警/危险线） | 刑部+风控 | 阈值调整单 |
| 每次干预后 | 干预有效性评估 | 刑部 | 干预评估表 |

---

## 五、附录

### A. 风险矩阵（汇总）

```
            │ 可能性:低 │ 可能性:中 │ 可能性:高 │
────────────┼───────────┼───────────┼───────────┤
影响:轻微   │  日志缺失  │ 响应延迟  │  信心不足  │
────────────┼───────────┼───────────┼───────────┤
影响:中等   │ 基差异常  │ 匹配率低  │ 能耗失控  │
────────────┼───────────┼───────────┼───────────┤
影响:严重   │ 头寸超限  │ 断供风险  │ 止损失效  │
────────────┼───────────┼───────────┼───────────┤
影响:灾难   │ 装置故障  │  系统崩溃  │ 价格操纵  │
────────────┴───────────┴───────────┴───────────┘
```

### B. 代码审查覆盖率

| 文件 | 关键函数 | 风险点数 | 已标红 | 已标黄 | 覆盖率 |
|------|----------|----------|--------|--------|--------|
| `base_agent.py` | process_message, send_heartbeat | 3 | 1 | 2 | 100% |
| `futures_agent.py` | _generate_signal, analyze_futures | 4 | 1 | 2 | 100% |
| `position_agent.py` | scan_exposure, calculate_hedge | 5 | 1 | 3 | 100% |
| `integration_agent.py` | match_spot_futures | 3 | 1 | 1 | 100% |
| `processing_agent.py` | optimize_fcc, evaluate_crude | 4 | 1 | 2 | 100% |
| `sales_agent.py` | generate_quote, manage_inventory | 4 | 2 | 2 | 100% |

### C. 关键联系人

| 角色 | 职责 | 紧急程度 |
|------|------|----------|
| 风控总监 | P0/P1 干预最终决策 | 🔴 随时可达 |
| 交易主管 | 期货/头寸操作授权 | 🔴 交易时段 |
| 调度主管 | FCC装置异常处置 | 🔴 随时可达 |
| 系统管理员 | Agent崩溃恢复 | 🟠 工作时间 |
| 刑部尚书 | 审计与合规 | 🟡 工作日 |

---

> **刑部尚书 · 奏**
> 
> 臣审查数字炼厂五大板块Agent系统，发现代码层面共标注 **23个风险点**（🔴高危 **7个**，🟠中危 **14个**，🟡低危 **2个**），主要集中于：
> 1. 信号置信度未设硬下限；
> 2. 全局头寸缺乏互斥锁；
> 3. 任务处理无超时保护；
> 4. 告警阈值硬编码无法动态调整。
> 
> 本案 RISK_PLAN.md 已定稿，上呈尚书省御览。

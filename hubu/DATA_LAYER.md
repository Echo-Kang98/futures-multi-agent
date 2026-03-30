# 数字炼厂五大板块 Agent 系统 · 数据层与存储方案

> 户部尚书 拟定  
> 任务ID: JJC-20260328-002  
> 依据工部框架 `/six_departments/gongbu/agents/` 制定

---

## 一、五大板块专属数据模型

### 1.1 期货信号模型（FuturesAgent）

**数据特性**：时序为主，高频写入，信号生命周期短（分钟级）

```python
# 核心表: futures_signals
{
    "signal_id": "UUID",                    # 主键
    "contract": "WTI|BRENT|SC|FU",          # 合约代码
    "signal_type": "做多|做空|观望",         # 信号方向
    "entry_price": 76.8,                    # 入场价
    "stop_loss": 74.5,                      # 止损价（可null）
    "target_price": 82.0,                   # 目标价（可null）
    "confidence": 0.85,                     # 置信度 0~1
    "reason": "MACD绿柱收缩，偏空信号",       # 生成原因
    "trend": {                              # 技术指标快照
        "direction": "下跌",
        "strength": 0.72,
        "macd": "死叉",
        "rsi": 65.3
    },
    "agent_id": "futures_agent",            # 来源Agent
    "generated_at": "2026-03-28T08:30:00Z", # 生成时间
    "valid_until": "2026-03-28T09:00:00Z",  # 有效期
    "status": "active|expired|triggered",   # 状态
    "triggered_at": null,                   # 触发时间（成交时填）
    "correlation_id": "UUID"                # 关联消息ID
}

# 核心表: futures_price_cache
{
    "price_id": "UUID",
    "contract": "WTI",
    "price": 76.85,                         # 最新价
    "bid": 76.84,                           # 买价
    "ask": 76.86,                           # 卖价
    "volume": 12500,                        # 成交量
    "open_interest": 280000,               # 持仓量
    "timestamp": "2026-03-28T08:30:00Z"
}
```

**数据量预估**：
- 信号表：约 500 条/日（每个合约每日 5~10 次信号）
- 价格缓存：约 86,400 条/合约/日（2秒刷新频率）

---

### 1.2 头寸数据模型（PositionAgent）

**数据特性**：高频繁式更新，关系型主数据，风险快照需定期归档

```python
# 核心表: positions
{
    "position_id": "UUID",
    "contract": "WTI",                       # 合约/油种
    "position_type": "futures|options|physical",  # 头寸类型
    "direction": "long|short",             # 多空方向
    "quantity": 500,                       # 持仓数量
    "notional": 2.85e8,                     # 名义金额（元）
    "entry_price": 75.5,                    # 开仓均价
    "current_price": 76.8,                  # 当前市值价
    "unrealized_pnl": 162500.0,             # 浮动盈亏
    "realized_pnl": 0.0,                    # 已实现盈亏
    "delta": 0.42,                          # Delta
    "gamma": 0.08,                          # Gamma
    "theta": -0.35,                         # Theta
    "vega": 0.15,                           # Vega
    "agent_id": "position_agent",
    "opened_at": "2026-03-20T10:00:00Z",   # 开仓时间
    "updated_at": "2026-03-28T08:30:00Z"
}

# 核心表: exposure_snapshots（时序归档）
{
    "snapshot_id": "UUID",
    "timestamp": "2026-03-28T08:00:00Z",
    "total_exposure": 1.72e8,               # 总敞口
    "exposure_formatted": "1.72亿",
    "var_95": 28500000.0,                  # 95% VaR
    "var_99": 42000000.0,                  # 99% VaR
    "greeks_summary": {                     # 希腊值汇总
        "total_delta": 1.85,
        "total_gamma": 0.42,
        "total_theta": -1.82,
        "total_vega": 0.68
    },
    "alert_level": "normal|warning|danger",
    "alert_message": "敞口 1.72亿，在可控范围内",
    "positions_snapshot": [...],            # 当期持仓快照JSON
    "agent_id": "position_agent"
}

# 核心表: risk_alerts
{
    "alert_id": "UUID",
    "alert_type": "exposure_breach|var_breach|threshold_cross",
    "alert_level": "warning|danger",
    "threshold_value": 1.5e8,
    "actual_value": 1.72e8,
    "message": "敞口超出预警线",
    "position_snapshot_id": "UUID",        # 关联快照
    "acknowledged": false,
    "created_at": "2026-03-28T08:00:00Z",
    "acknowledged_at": null
}
```

**数据量预估**：
- 持仓表：约 500 条实时持仓（多合约 × 多方向）
- 敞口快照：每日 288 条（5分钟采集一次）
- 风险预警：低频，约 1~5 条/日

---

### 1.3 期现匹配数据模型（IntegrationAgent）

**数据特性**：多源关联数据，点价时间敏感，套利窗口状态需实时追踪

```python
# 核心表: spot_futures_matches
{
    "match_id": "UUID",
    "crude_type": "沙重|沙轻|巴士拉|伊朗",
    "spot_position_id": "UUID",             # 关联现货持仓
    "futures_hedge_id": "UUID",             # 关联期货对冲
    "spot_price": 77.20,                    # 现货价格
    "futures_price": 76.80,                 # 期货对冲价
    "exchange_rate": 7.25,                  # 汇率
    "hedge_ratio": 0.95,                    # 对冲比例
    "hedged_cost": 556.80,                  # 对冲后单位成本
    "profit_per_ton": 2.90,                # 每吨锁利
    "matched_volume": 28500,               # 匹配数量（吨）
    "locked_profit": 82650.0,              # 已锁定总利润
    "match_ratio": 0.951,                   # 期现匹配度
    "price_basis": -0.40,                  # 基差（现货-期货）
    "created_at": "2026-03-28T08:30:00Z",
    "matched_at": "2026-03-28T08:30:00Z",
    "status": "active|matched|released"
}

# 核心表: arbitrage_windows
{
    "window_id": "UUID",
    "region_from": "山东",
    "region_to": "华东",
    "product": "汽油|柴油|航煤",
    "spread": 185.0,                        # 区域价差
    "transport_cost": 165.0,               # 运费
    "profit": 20.0,                         # 套利利润
    "window_status": "open|close",         # 窗口状态
    "open_since": "2026-03-28T06:00:00Z", # 窗口打开时间
    "profit_history": [                    # 利润历史（时序）
        {"timestamp": "...", "profit": 15.0},
        {"timestamp": "...", "profit": 22.0}
    ],
    "agent_id": "integration_agent",
    "created_at": "2026-03-28T06:00:00Z"
}

# 核心表: hedge_contracts
{
    "contract_id": "UUID",
    "hedge_type": "futures|options|swap",
    "underlying": "SC|WTI|BRENT",
    "hedge_ratio_target": 0.90,
    "actual_hedge_ratio": 0.87,
    "contract_month": "2026-05",
    "hedge_volume": 30000,
    "entry_futures_price": 575.0,
    "current_futures_price": 580.0,
    "mark_to_market": 75000.0,             # 盯市盈亏
    "counterparty": "嘉能可|维多",
    "settle_date": "2026-05-15",
    "created_at": "2026-03-15T10:00:00Z"
}
```

**数据量预估**：
- 匹配记录：约 200 条/日（滚动匹配）
- 套利窗口：每品种每 5 分钟一条状态记录，约 1,000 条/日
- 对冲合约：低频，新增约 5 条/周

---

### 1.4 加工采购数据模型（ProcessingAgent）

**数据特性**：工艺参数需历史回溯，采购决策需关联船期，批次追溯

```python
# 核心表: fcc_operations
{
    "operation_id": "UUID",
    "unit": "FCC-1",                        # 装置编号
    "load_percentage": 96.5,               # 当前负荷率
    "optimal_load": 97.0,                   # 最优负荷率
    "reaction_temp": 538.0,                 # 反应温度（℃）
    "temp_delta": 3.0,                      # 温度调整量
    "yields": {                             # 收率数据
        "gasoline": 48.2,
        "diesel": 37.5,
        "lpg": 8.3,
        "coke": 4.2,
        "feedstock": 1.8
    },
    "daily_throughput": 8500,              # 日处理量（吨）
    "energy_consumption": 42.5,            # 能耗（kg标油/吨进料）
    "optimization_recommendation": "建议上调FCC负荷至97%",
    "calculated_gain": {                    # 优化增产估算
        "gasoline_increase_tpd": 45.0,
        "diesel_increase_tpd": -8.0
    },
    "agent_id": "processing_agent",
    "recorded_at": "2026-03-28T08:00:00Z"
}

# 核心表: crude_offers
{
    "offer_id": "UUID",
    "crude_type": "沙重|沙轻|巴士拉|伊朗|科威特",
    "trader": "嘉能可|维多|道达尔|托克",
    "premium": 1.85,                        # 升贴水（美元/桶）
    "date_price": 77.50,                    # 当日计价
    "calculated_price": 79.35,             # 到岸价
    "quality_adjustment": 0.2,             # 质量调整
    "total_score": -79.15,                  # 综合评分（越低越好）
    "offer_status": "pending|accepted|rejected|expired",
    "vessel_name": "Nordic Explorer",
    "vessel_eta": "2026-04-05T00:00:00Z",  # 预计到港
    "vessel_eta_days": 8,                   # 距到港天数
    "par_delta": 38.2,                      # 进料差压
    "sulfur_content": 2.85,                # 含硫量%
    "api_gravity": 31.5,                    # API度
    "evaluation_result": "推荐|偏高|可接受",
    "agent_id": "processing_agent",
    "offered_at": "2026-03-28T08:00:00Z",
    "decided_at": null
}

# 核心表: procurement_decisions
{
    "decision_id": "UUID",
    "offer_id": "UUID",                     # 关联报价
    "decision": "accept|reject|wait",
    "accepted_volume": 30000,              # 采购量（吨）
    "accepted_premium": 1.75,
    "expected_arrival": "2026-04-08",
    "reason": "升贴水偏低，建议积极采购",
    "expected_margins": {                   # 预期利润估算
        "processing_margin": 85.0,
        "hedge_contribution": 12.0,
        "total_margin": 97.0
    },
    "agent_id": "processing_agent",
    "decided_at": "2026-03-28T08:30:00Z"
}
```

**数据量预估**：
- FCC运行记录：每日 288 条（5分钟采集）
- 原油报价：每日 20~50 条（多贸易商多品种）
- 采购决策：约 3~10 条/周

---

### 1.5 销售数据模型（SalesAgent）

**数据特性**：地理分布数据，报价时效性高，合同与执行需关联

```python
# 核心表: product_prices
{
    "price_id": "UUID",
    "product": "汽油|柴油|航煤|LPG",
    "region": "华东|华南|华北|西南|西北|山东",
    "base_price": 8200,                    # 基准价
    "region_premium": 50,                   # 区域升水
    "final_price": 8250,                   # 最终报价
    "price_change": -30,                    # 较前次变动
    "price_source": "internal|third_party",
    "agent_id": "sales_agent",
    "quoted_at": "2026-03-28T09:00:00Z",
    "valid_until": "2026-03-28T18:00:00Z"
}

# 核心表: sales_contracts
{
    "contract_id": "UUID",
    "contract_no": "SA-2026-001234",
    "product": "汽油",
    "volume": 3000,                         # 合同量（吨）
    "executed_volume": 2850,               # 已执行量
    "remaining_volume": 150,
    "unit_price": 8220,                     # 成交价
    "region": "华东",
    "buyer": "中化石油",
    "contract_type": "月度|现货|点价",
    "delivery_term": "FOB|CIF|送到",
    "delivery_date": "2026-04-05",
    "payment_term": "T/T 30天",
    "contract_status": "executed|partial|pending|cancelled",
    "sales_agent_id": "sales_agent",
    "created_at": "2026-03-15T10:00:00Z",
    "updated_at": "2026-03-28T08:00:00Z"
}

# 核心表: product_inventories
{
    "inventory_id": "UUID",
    "product": "汽油|柴油|航煤|LPG",
    "current_stock": 48500,               # 当前库存（吨）
    "capacity": 80000,                     # 库容
    "safe_level": 20000,                   # 安全库存
    "usage_rate": 0.606,                    # 库存使用率
    "turnover_days": 8.5,                   # 周转天数
    "alert_level": "normal|warning|danger",
    "alert_message": "库存充足",
    "last_restock_at": "2026-03-25T10:00:00Z",
    "agent_id": "sales_agent",
    "recorded_at": "2026-03-28T08:00:00Z"
}

# 核心表: flow_distributions
{
    "flow_id": "UUID",
    "product": "汽油",
    "region": "华东",
    "flow_ratio": 22.5,                     # 流向比例%
    "volume": 11250,                        # 流向数量（吨/期）
    "estimated_profit_per_ton": 95.0,
    "transport_cost": 165.0,
    "net_profit": 682500.0,                # 净利
    "arbitrage_direction": "山东→华东",    # 套利流向
    "agent_id": "sales_agent",
    "period_start": "2026-03-01T00:00:00Z",
    "recorded_at": "2026-03-28T08:00:00Z"
}
```

**数据量预估**：
- 报价记录：每日 50~200 条（多区域多品种）
- 合同表：低频，新增约 20 条/周
- 库存快照：每日 288 条（5分钟采集）
- 流向分布：每日 20 条

---

## 二、数据存储方案

### 2.1 存储架构总览

```
┌─────────────────────────────────────────────────────────────┐
│                      数据服务层 (Data Service API)           │
├─────────────┬─────────────┬─────────────┬──────────────────┤
│ 时序存储     │ 关系存储     │ 文档存储     │ 缓存层           │
│ (TimescaleDB│  (PostgreSQL│  (MongoDB)  │  (Redis)         │
│  /InfluxDB) │   /Hive)   │             │                  │
├─────────────┼─────────────┼─────────────┼──────────────────┤
│ 价格/信号   │ 持仓/合同    │ 分析报告     │ 价格实时缓存      │
│ 敞口快照    │ 报价/决策    │ Agent日志   │ Session/Token    │
│ 套利窗口    │ 人员/权限    │ 配置文件     │ 热数据预加载      │
└─────────────┴─────────────┴─────────────┴──────────────────┘
```

### 2.2 存储引擎选型

| 数据类别 | 推荐引擎 | 原因 |
|---------|---------|------|
| **期货价格流** | TimescaleDB / InfluxDB | 高频时序写入，压缩比高，支持降采样查询 |
| **交易信号** | TimescaleDB | 有效期短，需时序回溯分析信号效果 |
| **持仓主数据** | PostgreSQL | ACID事务，关系完整性，风险计算需精确 |
| **敞口快照** | TimescaleDB | 时序归档，容量大，压缩率高 |
| **风险预警** | PostgreSQL + Redis Pub/Sub | 需关联持仓，实时推送 |
| **期现匹配** | PostgreSQL | 多表JOIN匹配，持仓关联 |
| **套利窗口** | TimescaleDB | 高频状态变更（5分钟），时序分析 |
| **加工参数** | TimescaleDB | FCC参数时序，工艺优化回溯 |
| **原油报价** | PostgreSQL | 关系查询，质量评估计算 |
| **销售报价** | PostgreSQL + Redis | 报价有效期短，Redis缓存热点 |
| **合同数据** | PostgreSQL | 结构化关系，合同状态流转 |
| **库存快照** | TimescaleDB | 高频库存时序，支持库存预警分析 |
| **Agent日志** | MongoDB / ELK | 半结构化，日志聚合分析 |
| **分析报告** | MongoDB | 非结构化/富文本，支持全文检索 |

### 2.3 分库分表策略

**时序数据**（价格、信号、快照）：
```
futures_prices:     PARTITION BY time_bucket('1 day') → 每日一张子表
exposure_snapshots: PARTITION BY time_bucket('1 hour') → 每时一张子表
fcc_operations:     PARTITION BY time_bucket('1 day')
inventory_snapshots: PARTITION BY time_bucket('1 hour')
arbitrage_windows:   PARTITION BY time_bucket('1 hour')
```

**关系数据**（持仓、合同、报价）：
```
positions:         主键UUID + created_at复合索引
crude_offers:      (crude_type, trader, offered_at) 复合索引
sales_contracts:   contract_no唯一，buyer索引
```

**数据保留策略**：
- 实时价格数据：保留 7 天（高频），汇总后保留 2 年
- 交易信号：保留 30 天（活跃）+ 归档 1 年
- 持仓快照：保留 90 天 + 归档 5 年（合规要求）
- FCC工艺参数：保留 2 年 + 归档 10 年
- 合同/报价：永久保留

---

## 三、数据服务 API 设计

### 3.1 API 分层架构

```
┌──────────────────────────────────────────────┐
│           GraphQL / REST API Gateway         │
│      (统一入口，鉴权，限流，路由)              │
├──────────────────────────────────────────────┤
│              Agent Service Layer              │
│  futures_service | position_service | ...    │
├──────────────────────────────────────────────┤
│              Data Access Layer (DAL)          │
│  timeseries_dal | relational_dal | cache_dal  │
├──────────┬───────────┬───────────┬────────────┤
│ Timescale │ PostgreSQL│   Redis   │  MongoDB    │
└──────────┴───────────┴───────────┴────────────┘
```

### 3.2 核心 API 清单

#### 3.2.1 期货信号服务 `FuturesSignalService`

```python
# 获取最新交易信号
GET /api/v1/futures/signals/latest
Query: contract (WTI|BRENT|SC|FU), limit (default 10)
Response: { signals: [FuturesSignal], count: int }

# 获取信号历史
GET /api/v1/futures/signals/history
Query: contract, start_time, end_time, signal_type, page, page_size
Response: { signals: [FuturesSignal], total: int, page: int }

# 获取实时价格
GET /api/v1/futures/prices/realtime
Query: contract (支持批量逗号分隔)
Response: { prices: [FuturesPriceCache], timestamp: str }

# 订阅价格推送 (WebSocket)
WS /api/v1/futures/prices/stream
Payload: { contracts: ["WTI", "BRENT"], interval_ms: 2000 }

# 广播信号给其他Agent
POST /api/v1/futures/signals/broadcast
Body: { signal: FuturesSignal, target_agents: ["position_agent"] }
```

#### 3.2.2 头寸服务 `PositionService`

```python
# 扫描敞口
POST /api/v1/position/scan
Body: { scan_type: "full|incremental", as_of: datetime }
Response: { exposure: ExposureSnapshot, greeks: GreeksSummary }

# 获取实时持仓
GET /api/v1/position/holdings
Query: contract (可选), position_type, direction
Response: { positions: [Position], total_exposure: float }

# 计算VaR
GET /api/v1/position/var
Query: confidence (95|99), horizon_days (1|10)
Response: { var: float, var_formatted: str, method: "historical|parametric" }

# 获取风险预警
GET /api/v1/position/alerts
Query: alert_level (warning|danger|all), acknowledged (bool), since
Response: { alerts: [RiskAlert], unacknowledged_count: int }

# 确认预警
PUT /api/v1/position/alerts/{alert_id}/acknowledge
Body: { acknowledged_by: str, notes: str }

# 计算对冲建议
POST /api/v1/position/hedge/recommend
Body: { target_exposure: float }
Response: { hedge_recommendations: [{contract, action, quantity, estimated_cost}] }
```

#### 3.2.3 期现匹配服务 `IntegrationService`

```python
# 执行期现匹配
POST /api/v1/integration/match
Body: { crude_type, spot_price, futures_price, exchange_rate, volume }
Response: { match: SpotFuturesMatch, locked_profit: float }

# 查询匹配记录
GET /api/v1/integration/matches
Query: crude_type, status (active|matched|released), since, until
Response: { matches: [SpotFuturesMatch], total_locked_profit: float }

# 监控套利窗口
GET /api/v1/integration/arbitrage/windows
Query: region_from, region_to, product, since, until
Response: { windows: [ArbitrageWindow], open_count: int }

# 订阅套利窗口变更 (WebSocket)
WS /api/v1/integration/arbitrage/stream
Payload: { regions: [...], products: [...], alert_threshold: float }

# 同步期货价格信号
POST /api/v1/integration/sync/futures
Body: { futures_price: float, contract: str, timestamp: str }
Response: { updated_match_ratio: float, new_locked_profit: float }
```

#### 3.2.4 加工采购服务 `ProcessingService`

```python
# 优化FCC装置
POST /api/v1/processing/fcc/optimize
Body: { unit: str, target_load: float, temp_delta: float }
Response: { fcc_operation: FCCOperation, recommendation: str }

# 评估原油报价
POST /api/v1/processing/crude/evaluate
Body: { crude_type, date_price, offers: [{trader, premium}] }
Response: { evaluated_offers: [CrudeOffer], best_offer: CrudeOffer }

# 获取历史加工参数
GET /api/v1/processing/fcc/history
Query: unit, start_time, end_time, aggregation (raw|hourly|daily)
Response: { records: [FCCOperation], yield_trend: YieldTrend }

# 采购决策
POST /api/v1/processing/procurement/decide
Body: { offer_id, decision (accept|reject|wait), accepted_volume }
Response: { decision: ProcurementDecision, expected_margins: Margins }

# 监控船期
GET /api/v1/processing/vessels/upcoming
Query: eta_within_days (default 30)
Response: { vessels: [{name, crude_type, eta, eta_days, offer_id}] }
```

#### 3.2.5 销售服务 `SalesService`

```python
# 生成区域报价
POST /api/v1/sales/quote
Body: { region, product, base_price, valid_hours: 8 }
Response: { quote: ProductPrice, arbitrage_window: ArbitrageWindow }

# 获取报价历史
GET /api/v1/sales/quotes/history
Query: product, region, since, until, page, page_size
Response: { quotes: [ProductPrice], price_trend: PriceTrend }

# 优化销售流向
POST /api/v1/sales/flow/optimize
Body: { product, inventory: float }
Response: { optimal_flow: {region: FlowAllocation}, total_profit: float }

# 管理库存
POST /api/v1/sales/inventory/manage
Body: { product, action (status|restock|deplete), amount }
Response: { inventory: ProductInventory, alert: Alert }

# 创建销售合同
POST /api/v1/sales/contracts
Body: SalesContract
Response: { contract: SalesContract }

# 更新合同执行
PUT /api/v1/sales/contracts/{contract_id}/execute
Body: { executed_volume: float }
Response: { contract: SalesContract }
```

### 3.3 API 通用规范

```
认证: Bearer Token (JWT)，Agent间调用使用Service Account
限流: 100 req/min (查询), 20 req/min (写操作)
版本: URL路径 /api/v1/
错误码:
  400 - 参数错误
  401 - 未认证
  403 - 无权限
  404 - 资源不存在
  429 - 请求过于频繁
  500 - 服务端错误
响应格式:
  { "code": 0, "message": "success", "data": {...}, "request_id": "UUID" }
```

---

## 四、数据质量保障机制

### 4.1 数据质量维度与指标

| 维度 | 指标 | 目标值 | 告警阈值 |
|------|------|--------|---------|
| **完整性** | 必填字段空值率 | ≤ 0.1% | > 1% |
| **及时性** | 数据延迟（价格/快照） | ≤ 5秒 | > 30秒 |
| **准确性** | 价格偏差（对比第三方） | ≤ 0.1% | > 0.5% |
| **一致性** | 跨表关联键匹配率 | 100% | < 99% |
| **唯一性** | 主键重复率 | 0% | > 0 |
| **有效性** | 枚举值合法率 | 100% | < 99.5% |

### 4.2 数据校验规则（写入层）

```python
# 信号数据校验
class FuturesSignalValidator:
    price_range: contract in {"WTI": (50, 200), "BRENT": (50, 200), "SC": (300, 800)}
    confidence_range: 0.0 ~ 1.0
    stop_loss_logic: stop_loss > 0 AND abs(stop_loss - entry_price) / entry_price < 0.10
    required_fields: [signal_id, contract, entry_price, signal_type, generated_at]

# 持仓数据校验
class PositionValidator:
    notional_positive: notional > 0
    quantity_positive: quantity != 0
    greeks_range: delta ∈ [-1,1], gamma ∈ [-1,1], theta ∈ [-1,0], vega ∈ [0,1]
    cross_validation: sum(direction*notional) vs exposure_snapshots.total_exposure (偏差<1%)

# 加工参数校验
class FCCValidator:
    load_range: 80% ~ 105% (物理限制)
    yields_sum: gasoline + diesel + lpg + coke + feedstock ≈ 100% (误差<0.1%)
    energy_consumption: > 0 AND < 100 (kg标油/吨进料)

# 报价数据校验
class PriceValidator:
    price_positive: price > 0
    region_premium_exists: region in premium_table
    price_freshness: quoted_at within 24 hours
    premium_reasonable: premium ∈ [-5, 10] (美元/桶范围)
```

### 4.3 实时数据监控告警

```python
# 数据质量看板（实时）
DATA_QUALITY_CHECKS = {
    # 价格数据
    "price_null_rate": {
        "query": "SELECT contract, count(*) FILTER(WHERE price IS NULL) / count(*) as null_rate FROM futures_prices WHERE recorded_at > now() - interval '5 min' GROUP BY contract",
        "threshold": 0.01,
        "severity": "critical",
        "channels": ["slack", "sms"]
    },
    # 敞口数据
    "exposure_consistency": {
        "check": "sum(positions.notional) vs exposure_snapshots.total_exposure",
        "threshold": 0.01,  # 1%偏差告警
        "severity": "warning"
    },
    # 信号延迟
    "signal_generation_latency": {
        "check": "current_time - signal.generated_at",
        "threshold": "30s",
        "severity": "warning"
    },
    # 库存数据
    "inventory_anomaly": {
        "check": "库存变化率超过历史均值3σ",
        "method": "z-score",
        "window": "7d",
        "severity": "warning"
    }
}
```

### 4.4 数据治理机制

```
┌─────────────────────────────────────────────────┐
│              数据治理委员会（季度审视）            │
│   成员：户部数据官 + 工部架构师 + 吏部培训官      │
├─────────────────────────────────────────────────┤
│  ① 数据标准制定    ② 字段级血缘追踪               │
│  ③ 异常根因分析    ④ 数据资产目录维护             │
│  ⑤ 保留策略审批    ⑥ 新数据源接入评审             │
└─────────────────────────────────────────────────┘
```

**数据资产目录**（每数据表登记）：
- 所有者（Owner）：户部数据官
- 消费者（Consumer）：各Agent
- 数据源：内部生成 / 外部接入
- 敏感级别：公开 / 内部 / 机密
- 更新频率：实时 / 日更 / 月更
- SLA：可用性目标 > 99.9%

### 4.5 容错与恢复

| 故障场景 | 应对机制 |
|---------|---------|
| **TimescaleDB 写入失败** | 写入本地WAL文件，Buffer后重放；30分钟内恢复 |
| **价格数据断流** | 自动切换备用数据源（彭博/路透），恢复后补齐 |
| **PostgreSQL 主库故障** | 自动切换到热备库，读请求降级为最终一致性 |
| **Redis 缓存失效** | 穿透回源，降级为直接查库（限流保护） |
| **单条数据异常** | 写入拒绝，数据进入异常队列，人工审核 |

---

## 五、附录：模型关联总图

```
┌──────────────────────────────────────────────────────────────────┐
│                    五大板块数据模型关联图                          │
│                                                                  │
│  ┌─────────────┐     signals      ┌─────────────┐              │
│  │ FuturesAgent│ ──────────────→ │PositionAgent │              │
│  │  期货信号    │  trading_signal  │  头寸敞口    │              │
│  └──────┬──────┘                   └──────┬──────┘              │
│         │ 期货价格同步                      │                    │
│         ↓                                  ↓                    │
│  ┌─────────────┐   price_sync    ┌─────────────┐              │
│  │Integration  │ ←────────────── │ exposure_    │              │
│  │  期现匹配    │                 │  snapshots   │              │
│  └──────┬──────┘                 └──────────────┘              │
│         │  match_ratio / locked_profit                          │
│         ↓                                                        │
│  ┌─────────────┐  yield_data    ┌─────────────┐                 │
│  │Processing   │ ←───────────── │  生产参数    │                 │
│  │  加工采购    │                 └──────────────┘                │
│  └──────┬──────┘                                                 │
│         │  crude_offers / procurement_decisions                  │
│         ↓                                                        │
│  ┌─────────────┐  inventory_flow    ┌─────────────┐             │
│  │ SalesAgent  │ ←───────────────→ │  库存流向    │             │
│  │  销售       │  sales_contracts  └──────────────┘             │
│  └─────────────┘                                                 │
└──────────────────────────────────────────────────────────────────┘

核心关联键：
  contract ↔ positions.contract
  match_id ↔ spot_position_id + futures_hedge_id
  crude_type ↔ crude_offers.crude_type
  offer_id ↔ procurement_decisions.offer_id
  product ↔ product_inventories.product + flow_distributions.product
```

---

*本方案由户部拟定，待尚书省审批后执行。*  
*版本：v1.0 | 制定日期：2026-03-28*

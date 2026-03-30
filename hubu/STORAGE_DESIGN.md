# 数字炼厂五大板块数据存储方案
**版本**: v1.0
**日期**: 2026-03-28
**任务ID**: JJC-20260328-002
**部门**: 户部

---

## 1. 存储架构总览

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Storage Layer                                │
├──────────────┬──────────────┬──────────────┬──────────────┬────────┤
│  TimescaleDB │  PostgreSQL  │   MongoDB    │    Redis     │ MinIO  │
│   (时序数据)  │  (关系数据)   │  (文档数据)   │  (缓存/队列)  │ (文件) │
└──────────────┴──────────────┴──────────────┴──────────────┴────────┘
```

### 存储选型

| 数据类型 | 存储引擎 | 原因 |
|----------|----------|------|
| 价格K线/指标 | TimescaleDB | 时序优化，高压缩率 |
| 持仓/敞口 | PostgreSQL | ACID事务，强一致性 |
| 预警/日志 | MongoDB | 灵活文档，高写入 |
| 实时状态 | Redis | 低延迟内存缓存 |
| 合同/报告 | MinIO | 对象存储，支持大文件 |

---

## 2. 五大板块专属存储设计

### 2.1 期货研究Agent存储

#### 时序数据表 (TimescaleDB)

```sql
-- 价格K线数据
CREATE TABLE futures_price (
    time TIMESTAMPTZ NOT NULL,
    contract VARCHAR(20) NOT NULL,  -- WTI, BRENT, SC, FU
    timeframe VARCHAR(10) NOT NULL, -- 1m, 5m, 1h, 1d
    open NUMERIC(10,2),
    high NUMERIC(10,2),
    low NUMERIC(10,2),
    close NUMERIC(10,2),
    volume BIGINT,
    PRIMARY KEY (time, contract, timeframe)
);
SELECT create_hypertable('futures_price', 'time');

-- 技术指标
CREATE TABLE futures_indicator (
    time TIMESTAMPTZ NOT NULL,
    contract VARCHAR(20) NOT NULL,
    indicator_name VARCHAR(30) NOT NULL, -- MACD, RSI, Bollinger
    value NUMERIC(10,4),
    signal VARCHAR(10), -- 金叉, 死叉, 中性
    PRIMARY KEY (time, contract, indicator_name)
);
SELECT create_hypertable('futures_indicator', 'time');

-- 信号记录
CREATE TABLE trading_signal (
    time TIMESTAMPTZ NOT NULL,
    signal_id UUID PRIMARY KEY,
    contract VARCHAR(20) NOT NULL,
    action VARCHAR(10), -- 做多, 做空, 观望
    entry_price NUMERIC(10,2),
    stop_loss NUMERIC(10,2),
    target_price NUMERIC(10,2),
    confidence NUMERIC(3,2),
    status VARCHAR(20), -- pending, triggered, completed, cancelled
    executed_at TIMESTAMPTZ
);
SELECT create_hypertable('trading_signal', 'time');
```

#### 关系数据表 (PostgreSQL)

```sql
-- 持仓记录
CREATE TABLE position_holdings (
    holding_id UUID PRIMARY KEY,
    contract VARCHAR(20) NOT NULL,
    direction VARCHAR(5), -- long, short
    quantity INTEGER NOT NULL,
    avg_price NUMERIC(10,2),
    current_price NUMERIC(10,2),
    unrealized_pnl NUMERIC(15,2),
    opened_at TIMESTAMPTZ DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    status VARCHAR(20) DEFAULT 'open'
);

-- 交易记录
CREATE TABLE trade_records (
    trade_id UUID PRIMARY KEY,
    signal_id UUID REFERENCES trading_signal(signal_id),
    contract VARCHAR(20) NOT NULL,
    action VARCHAR(10) NOT NULL,
    quantity INTEGER NOT NULL,
    price NUMERIC(10,2) NOT NULL,
    commission NUMERIC(10,2),
    traded_at TIMESTAMPTZ DEFAULT NOW(),
    broker VARCHAR(50),
    counterparty VARCHAR(50)
);

-- 交易对手
CREATE TABLE broker_counterparty (
    broker_id UUID PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    broker_type VARCHAR(20), -- 国内期货, 国际期货, 贸易商
    credit_limit NUMERIC(15,2),
    contacts JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 2.2 头寸管理Agent存储

#### 时序数据表

```sql
-- 敞口时序
CREATE TABLE exposure_history (
    time TIMESTAMPTZ NOT NULL,
    exposure NUMERIC(15,2) NOT NULL,  -- 元
    var_95 NUMERIC(15,2),
    var_99 NUMERIC(15,2),
    risk_level VARCHAR(10), -- normal, warning, danger
    PRIMARY KEY (time)
);
SELECT create_hypertable('exposure_history', 'time');

-- 希腊值时序
CREATE TABLE greeks_history (
    time TIMESTAMPTZ NOT NULL,
    total_delta NUMERIC(10,4),
    total_gamma NUMERIC(10,4),
    total_theta NUMERIC(10,4),
    total_vega NUMERIC(10,4),
    portfolio_value NUMERIC(15,2),
    PRIMARY KEY (time)
);
SELECT create_hypertable('greeks_history', 'time');

-- 预警记录
CREATE TABLE risk_alerts (
    time TIMESTAMPTZ NOT NULL,
    alert_id UUID PRIMARY KEY,
    alert_type VARCHAR(30), -- exposure_exceeded, var_exceeded, hedge_failed
    alert_level VARCHAR(10), -- info, warning, danger
    message TEXT,
    exposure_at_alert NUMERIC(15,2),
    action_taken TEXT,
    resolved_at TIMESTAMPTZ,
    PRIMARY KEY (time, alert_id)
);
SELECT create_hypertable('risk_alerts', 'time');
```

#### 关系数据表

```sql
-- 对冲记录
CREATE TABLE hedge_records (
    hedge_id UUID PRIMARY KEY,
    signal_id UUID,
    contract VARCHAR(20) NOT NULL,
    hedge_type VARCHAR(20), -- full, partial, layered
    quantity INTEGER NOT NULL,
    price NUMERIC(10,2),
    cost NUMERIC(15,2),
    executed_at TIMESTAMPTZ DEFAULT NOW(),
    status VARCHAR(20)
);

-- 敞口快照
CREATE TABLE exposure_snapshots (
    snapshot_id UUID PRIMARY KEY,
    snapshot_time TIMESTAMPTZ NOT NULL,
    total_exposure NUMERIC(15,2),
    var_95 NUMERIC(15,2),
    net_delta NUMERIC(10,4),
    positions JSONB, -- 持仓明细JSON
    hedges JSONB,    -- 对冲明细JSON
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 2.3 期现结合Agent存储

#### 时序数据表

```sql
-- 现货价格时序
CREATE TABLE spot_price_history (
    time TIMESTAMPTZ NOT NULL,
    crude_type VARCHAR(30) NOT NULL, -- 沙重, 沙轻, 巴士拉, 伊朗
    price NUMERIC(10,2), -- 美元/桶
    premium NUMERIC(10,2), -- 升贴水
    supplier VARCHAR(50),
    PRIMARY KEY (time, crude_type)
);
SELECT create_hypertable('spot_price_history', 'time');

-- 期限匹配度时序
CREATE TABLE match_ratio_history (
    time TIMESTAMPTZ NOT NULL,
    crude_type VARCHAR(30) NOT NULL,
    match_ratio NUMERIC(5,4), -- 0-1
    matched_volume NUMERIC(15,2),
    unmatched_volume NUMERIC(15,2),
    locked_profit NUMERIC(15,2),
    PRIMARY KEY (time, crude_type)
);
SELECT create_hypertable('match_ratio_history', 'time');

-- 套利机会记录
CREATE TABLE arbitrage_opportunities (
    time TIMESTAMPTZ NOT NULL,
    opp_id UUID PRIMARY KEY,
    region_from VARCHAR(20),
    region_to VARCHAR(20),
    product VARCHAR(20),
    spread NUMERIC(10,2),
    transport_cost NUMERIC(10,2),
    profit NUMERIC(10,2),
    window_status VARCHAR(10), -- 打开, 关闭
    action_taken TEXT,
    PRIMARY KEY (time, opp_id)
);
SELECT create_hypertable('arbitrage_opportunities', 'time');
```

#### 关系数据表

```sql
-- 采购合同
CREATE TABLE purchase_contracts (
    contract_id UUID PRIMARY KEY,
    contract_no VARCHAR(50) UNIQUE NOT NULL,
    crude_type VARCHAR(30) NOT NULL,
    supplier VARCHAR(100) NOT NULL,
    volume NUMERIC(15,2), -- 桶
    base_price NUMERIC(10,2), -- 美元/桶
    premium NUMERIC(10,2),
    pricing_mechanism VARCHAR(20), -- 点价, 均价, 固定价
    delivery_date DATE,
    status VARCHAR(20), -- pending, executed, completed, cancelled
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 点价记录
CREATE TABLE pricing_records (
    record_id UUID PRIMARY KEY,
    contract_id UUID REFERENCES purchase_contracts(contract_id),
    pricing_date TIMESTAMPTZ NOT NULL,
    futures_contract VARCHAR(20),
    pricing_price NUMERIC(10,2),
    hedge_price NUMERIC(10,2),
    final_cost NUMERIC(15,2),
    operator VARCHAR(50)
);
```

### 2.4 加工+采购Agent存储

#### 时序数据表

```sql
-- FCC装置负荷时序
CREATE TABLE fcc_load_history (
    time TIMESTAMPTZ NOT NULL,
    load_percentage NUMERIC(5,2),
    reaction_temp NUMERIC(8,2), -- 摄氏度
    catalyst_circulation NUMERIC(10,2),
    PRIMARY KEY (time)
);
SELECT create_hypertable('fcc_load_history', 'time');

-- 产品收率时序
CREATE TABLE yield_history (
    time TIMESTAMPTZ NOT NULL,
    gasoline_yield NUMERIC(6,3), -- 百分比
    diesel_yield NUMERIC(6,3),
    feedstock_yield NUMERIC(6,3),
    total_output NUMERIC(15,2), -- 吨/天
    PRIMARY KEY (time)
);
SELECT create_hypertable('yield_history', 'time');

-- 能耗时序
CREATE TABLE energy_consumption_history (
    time TIMESTAMPTZ NOT NULL,
    total_energy NUMERIC(15,2), -- kg标准煤
    energy_per_ton NUMERIC(10,4), -- kg标准煤/吨
    electricity_kwh NUMERIC(15,2),
    steam_tons NUMERIC(10,2),
    PRIMARY KEY (time)
);
SELECT create_hypertable('energy_consumption_history', 'time');

-- 原油船期
CREATE TABLE vessel_schedule_history (
    time TIMESTAMPTZ NOT NULL,
    vessel_name VARCHAR(100),
    crude_type VARCHAR(30),
    volume NUMERIC(15,2),
    eta TIMESTAMPTZ,
    status VARCHAR(20), -- scheduled, arrived, discharged, cancelled
    supplier VARCHAR(100),
    premium NUMERIC(10,2),
    PRIMARY KEY (time, vessel_name)
);
SELECT create_hypertable('vessel_schedule_history', 'time');
```

#### 关系数据表

```sql
-- 原油库存
CREATE TABLE crude_inventory (
    inventory_id UUID PRIMARY KEY,
    crude_type VARCHAR(30) NOT NULL,
    storage_tank VARCHAR(20),
    volume NUMERIC(15,2), -- 桶
    quality_params JSONB, -- API,硫含量,水分等
    entry_date DATE,
    entry_price NUMERIC(15,2),
    current_value NUMERIC(15,2),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 贸易商报价
CREATE TABLE trader_quotes (
    quote_id UUID PRIMARY KEY,
    trader VARCHAR(100) NOT NULL,
    crude_type VARCHAR(30) NOT NULL,
    premium NUMERIC(10,2),
    volume_min NUMERIC(15,2),
    volume_max NUMERIC(15,2),
    valid_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    evaluation_score NUMERIC(5,2)
);

-- 加工指令
CREATE TABLE processing_orders (
    order_id UUID PRIMARY KEY,
    order_no VARCHAR(50) UNIQUE,
    crude_type VARCHAR(30),
    volume NUMERIC(15,2),
    target_load NUMERIC(5,2),
    target_yields JSONB,
    start_time TIMESTAMPTZ,
    end_time TIMESTAMPTZ,
    actual_yields JSONB,
    status VARCHAR(20),
    operator VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

### 2.5 销售Agent存储

#### 时序数据表

```sql
-- 报价历史
CREATE TABLE quote_history (
    time TIMESTAMPTZ NOT NULL,
    product VARCHAR(20) NOT NULL, -- 汽油, 柴油, 航煤
    region VARCHAR(20) NOT NULL,
    price NUMERIC(10,2), -- 元/吨
    price_change NUMERIC(10,2),
    benchmark VARCHAR(20),
    PRIMARY KEY (time, product, region)
);
SELECT create_hypertable('quote_history', 'time');

-- 库存时序
CREATE TABLE inventory_history (
    time TIMESTAMPTZ NOT NULL,
    product VARCHAR(20) NOT NULL,
    inventory NUMERIC(15,2), -- 吨
    capacity NUMERIC(15,2),
    usage_rate NUMERIC(5,4),
    turnover_days NUMERIC(5,2),
    PRIMARY KEY (time, product)
);
SELECT create_hypertable('inventory_history', 'time');

-- 流向分布时序
CREATE TABLE flow_distribution_history (
    time TIMESTAMPTZ NOT NULL,
    product VARCHAR(20) NOT NULL,
    region VARCHAR(20) NOT NULL,
    percentage NUMERIC(5,2),
    volume NUMERIC(15,2),
    PRIMARY KEY (time, product, region)
);
SELECT create_hypertable('flow_distribution_history', 'time');
```

#### 关系数据表

```sql
-- 销售合同
CREATE TABLE sales_contracts (
    contract_id UUID PRIMARY KEY,
    contract_no VARCHAR(50) UNIQUE NOT NULL,
    product VARCHAR(20) NOT NULL,
    customer VARCHAR(100) NOT NULL,
    volume NUMERIC(15,2),
    price NUMERIC(10,2),
    region VARCHAR(20),
    delivery_date DATE,
    payment_terms VARCHAR(50),
    status VARCHAR(20), -- pending, confirmed, shipped, delivered, cancelled
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 客户信息
CREATE TABLE customers (
    customer_id UUID PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    customer_type VARCHAR(20), -- 批发, 终端, 贸易商
    credit_level VARCHAR(10), -- A, B, C
    credit_limit NUMERIC(15,2),
    region VARCHAR(20),
    contacts JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 区域价格配置
CREATE TABLE regional_price_config (
    config_id UUID PRIMARY KEY,
    region VARCHAR(20) NOT NULL,
    product VARCHAR(20) NOT NULL,
    base_premium NUMERIC(10,2),
    transport_cost NUMERIC(10,2),
    min_price NUMERIC(10,2),
    max_price NUMERIC(10,2),
    effective_from DATE,
    effective_to DATE,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 3. 数据生命周期管理

### 3.1 保留策略

| 数据类型 | 热数据 | 温数据 | 冷数据 |
|----------|--------|--------|--------|
| 价格K线 | 7天 | 90天 | 1年(分钟级聚合) |
| 技术指标 | 30天 | 90天 | 1年 |
| 交易信号 | 90天 | 1年 | 3年 |
| 敞口VaR | 90天 | 1年 | 5年 |
| 预警记录 | 180天 | 1年 | 5年 |
| 合同记录 | 永久 | - | - |
| 库存快照 | 90天 | 1年 | 5年 |

### 3.2 降采样规则

```sql
-- 1小时聚合视图
CREATE MATERIALIZED VIEW price_1h
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 hour', time) AS bucket,
       contract, timeframe,
       first(open, time) as open,
       max(high) as high,
       min(low) as low,
       last(close, time) as close,
       sum(volume) as volume
FROM futures_price
GROUP BY bucket, contract, timeframe;

-- 1天聚合视图
CREATE MATERIALIZED VIEW price_1d
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 day', time) AS bucket,
       contract, timeframe,
       first(open, time) as open,
       max(high) as high,
       min(low) as low,
       last(close, time) as close,
       sum(volume) as volume
FROM futures_price
GROUP BY bucket, contract, timeframe;
```

---

## 4. 索引策略

### 4.1 TimescaleDB索引
```sql
-- 价格数据按合约+时间范围
CREATE INDEX idx_price_contract_time ON futures_price(contract, time DESC);

-- 信号按状态+时间
CREATE INDEX idx_signal_status_time ON trading_signal(status, time DESC);
```

### 4.2 PostgreSQL索引
```sql
-- 持仓按合约+状态
CREATE INDEX idx_holding_contract_status ON position_holdings(contract, status);

-- 合同按状态+日期
CREATE INDEX idx_contract_status_date ON sales_contracts(status, delivery_date);

-- 客户按区域+等级
CREATE INDEX idx_customer_region_level ON customers(region, credit_level);
```

---

## 5. 备份与恢复

### 5.1 备份策略
- **实时复制**: PostgreSQL流复制到备库
- **增量备份**: 每天凌晨2点
- **全量备份**: 每周日凌晨3点
- **异地容灾**: 跨可用区复制

### 5.2 恢复目标
- RPO < 5分钟（关键数据）
- RTO < 30分钟
- 恢复验证: 每月演练

---

## 6. 附录

### 6.1 表清单

| Agent | 时序表数 | 关系表数 |
|-------|----------|----------|
| 期货研究 | 3 | 3 |
| 头寸管理 | 3 | 2 |
| 期现结合 | 3 | 2 |
| 加工采购 | 4 | 3 |
| 销售 | 3 | 3 |
| **合计** | **16** | **13** |

### 6.2 存储容量估算

| 数据类型 | 单条大小 | 日增量 | 90天总量 |
|----------|----------|--------|----------|
| 价格K线 | 100B | 100万条 | 90GB |
| 技术指标 | 50B | 50万条 | 4.5GB |
| 持仓快照 | 1KB | 1万条 | 900MB |
| 预警记录 | 500B | 100条 | 4.5MB |

# 数字炼厂五大板块Agent系统用户手册
**版本**: v1.0
**日期**: 2026-03-28
**任务ID**: JJC-20260328-002
**部门**: 礼部

---

## 目录

1. [系统概述](#1-系统概述)
2. [快速开始](#2-快速开始)
3. [期货研究Agent](#3-期货研究agent)
4. [头寸管理Agent](#4-头寸管理agent)
5. [期现结合Agent](#5-期现结合agent)
6. [加工采购Agent](#6-加工采购agent)
7. [销售Agent](#7-销售agent)
8. [风险告警](#8-风险告警)
9. [故障处理](#9-故障处理)

---

## 1. 系统概述

### 1.1 系统架构

数字炼厂五大板块Agent系统包含5个业务Agent和一个协调层：

```
┌─────────────────────────────────────────────────────────────────┐
│                        用户界面层                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
┌─────────────────────────────────────────────────────────────────┐
│                      API Gateway (Kong)                          │
│                   http://localhost:8000                         │
└─────────────────────────────────────────────────────────────────┘
                              │
    ┌───────────┬───────────┬───────────┬───────────┬───────────┐
    │ 期货Agent │ 头寸Agent │ 期现Agent │ 加工Agent │ 销售Agent │
    │  :8001    │  :8002    │  :8003    │  :8004    │  :8005    │
    └───────────┴───────────┴───────────┴───────────┴───────────┘
                              │
┌─────────────────────────────────────────────────────────────────┐
│                    Message Queue (RabbitMQ)                      │
│                    http://localhost:15672                        │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 Agent职责

| Agent | 职责 | 端口 |
|-------|------|------|
| 期货研究Agent | 外盘期货分析，交易信号生成 | 8001 |
| 头寸管理Agent | 敞口扫描，风险预警，对冲建议 | 8002 |
| 期现结合Agent | 现货-期货匹配，套利监控 | 8003 |
| 加工采购Agent | FCC装置优化，原油报价评估 | 8004 |
| 销售Agent | 成品报价策略，库存管理 | 8005 |

---

## 2. 快速开始

### 2.1 登录系统

```bash
# API Gateway地址
http://localhost:8000

# 默认端口访问各Agent
http://localhost:8001  # 期货Agent
http://localhost:8002  # 头寸Agent
http://localhost:8003  # 期现Agent
http://localhost:8004  # 加工Agent
http://localhost:8005  # 销售Agent
```

### 2.2 健康检查

```bash
# 检查所有Agent状态
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health
curl http://localhost:8005/health

# 期望返回
{"status": "healthy", "agent_id": "xxx", "agent_type": "xxx"}
```

---

## 3. 期货研究Agent

### 3.1 功能说明

期货研究Agent负责分析外盘期货市场，生成交易信号。

**核心能力**：
- WTI/Brent原油技术分析
- MACD/RSI指标计算
- 跨区套利分析
- 自动信号生成

### 3.2 API调用

```bash
# 分析期货行情
curl -X POST http://localhost:8001/api/v1/futures/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "analyze",
    "payload": {
      "contract": "WTI",
      "action": "analyze"
    }
  }'

# 获取最新信号
curl http://localhost:8001/api/v1/futures/signals

# 查看Agent状态
curl http://localhost:8001/api/v1/futures/status
```

### 3.3 返回示例

```json
{
  "agent": "FuturesResearchAgent",
  "status": "completed",
  "result": {
    "contract": "WTI",
    "price": 76.85,
    "trend": {
      "direction": "震荡",
      "strength": 0.72,
      "macd": "收敛",
      "rsi": 45.2
    },
    "signal": {
      "action": "观望",
      "entry_price": 76.85,
      "confidence": 0.75,
      "reason": "MACD绿柱收缩，偏空信号减弱"
    }
  }
}
```

### 3.4 信号类型说明

| action | 说明 | 建议 |
|--------|------|------|
| 做多 | 建议买入开仓 | 低仓位试探 |
| 做空 | 建议卖出开仓 | 低仓位试探 |
| 观望 | 等待明确方向 | 不开新仓 |

---

## 4. 头寸管理Agent

### 4.1 功能说明

头寸管理Agent负责监控敞口风险，计算VaR，生成对冲建议。

**核心能力**：
- 实时敞口扫描
- VaR风险计算
- 希腊值管理
- 自动对冲建议

### 4.2 风险阈值

| 阈值类型 | 数值 | 说明 |
|----------|------|------|
| 预警线 | 1.5亿 | 超过触发警告 |
| 危险线 | 2.0亿 | 超过自动对冲 |
| 硬止损线 | 2.5亿 | 自动全部平仓 |

### 4.3 API调用

```bash
# 扫描敞口
curl -X POST http://localhost:8002/api/v1/position/scan \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "scan",
    "payload": {}
  }'

# 计算对冲方案
curl -X POST http://localhost:8002/api/v1/position/hedge \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "hedge",
    "payload": {
      "target_exposure": 150000000
    }
  }'

# 获取活跃预警
curl http://localhost:8002/api/v1/position/alerts

# 查看希腊值
curl http://localhost:8002/api/v1/position/greeks
```

### 4.4 返回示例

```json
{
  "agent": "PositionManagementAgent",
  "status": "warning",
  "result": {
    "exposure": 185000000,
    "exposure_formatted": "1.85亿",
    "var": 8500000,
    "var_formatted": "0.85亿",
    "alert_level": "warning",
    "alert_message": "敞口 1.85亿 > 预警线 1.5亿",
    "greeks": {
      "total_delta": 0.35,
      "total_gamma": 0.08,
      "total_theta": -0.25,
      "total_vega": 0.15
    }
  }
}
```

---

## 5. 期现结合Agent

### 5.1 功能说明

期现结合Agent负责匹配采购点价与期货对冲，监控套利机会。

**核心能力**：
- 现货-期货匹配
- 升贴水监控
- 套利窗口检测
- 利润锁定

### 5.2 API调用

```bash
# 期现匹配
curl -X POST http://localhost:8003/api/v1/integration/match \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "match",
    "payload": {
      "crude_type": "沙重",
      "spot_price": 77.2,
      "futures_price": 76.8,
      "exchange_rate": 7.25
    }
  }'

# 监控套利机会
curl -X POST http://localhost:8003/api/v1/integration/arbitrage \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "arbitrage",
    "payload": {
      "region_from": "山东",
      "region_to": "华东",
      "product": "汽油"
    }
  }'

# 查看锁定利润
curl http://localhost:8003/api/v1/integration/profit
```

### 5.3 返回示例

```json
{
  "agent": "SpotFuturesIntegrationAgent",
  "status": "completed",
  "result": {
    "crude_type": "沙重",
    "spot_price": 77.2,
    "futures_price": 76.8,
    "hedged_cost": 556.8,
    "locked_profit": 1450000,
    "locked_profit_formatted": "¥145万",
    "match_ratio": 0.947,
    "match_ratio_formatted": "94.7%"
  }
}
```

---

## 6. 加工采购Agent

### 6.1 功能说明

加工采购Agent负责优化FCC装置负荷，评估原油报价。

**核心能力**：
- FCC装置优化
- 产品收率优化
- 原油报价评估
- 船期监控

### 6.2 API调用

```bash
# FCC优化
curl -X POST http://localhost:8004/api/v1/processing/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "optimize_fcc",
    "payload": {
      "target_load": 97,
      "temp_delta": 5
    }
  }'

# 评估原油报价
curl -X POST http://localhost:8004/api/v1/processing/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "evaluate_crude",
    "payload": {
      "crude_type": "沙重",
      "date_price": 77.5,
      "offers": [
        {"trader": "维多", "premium": 1.8},
        {"trader": "嘉能可", "premium": 1.5},
        {"trader": "道达尔", "premium": 1.6}
      ]
    }
  }'

# 查看当前收率
curl http://localhost:8004/api/v1/processing/yields
```

### 6.3 返回示例

```json
{
  "agent": "ProcessingProcurementAgent",
  "status": "completed",
  "result": {
    "current_load": 95.0,
    "target_load": 97.0,
    "yields": {
      "gasoline": 47.8,
      "diesel": 38.0,
      "feedstock": 14.2
    },
    "yields_formatted": "汽油47.8% · 柴油38.0%",
    "daily_increase": {
      "gasoline": 120,
      "diesel": 35
    },
    "recommendation": "建议上调FCC负荷至97%，预计日增产汽油 120吨"
  }
}
```

---

## 7. 销售Agent

### 7.1 功能说明

销售Agent负责制定报价策略，优化流向，管理库存。

**核心能力**：
- 区域报价
- 流向优化
- 合同管理
- 库存预警

### 7.2 API调用

```bash
# 生成报价
curl -X POST http://localhost:8005/api/v1/sales/quote \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "quote",
    "payload": {
      "region": "华东",
      "product": "汽油",
      "base_price": 8200
    }
  }'

# 优化流向
curl -X POST http://localhost:8005/api/v1/sales/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "optimize_flow",
    "payload": {
      "product": "汽油",
      "inventory": 50000
    }
  }'

# 库存管理
curl -X POST http://localhost:8005/api/v1/sales/inventory \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "manage_inventory",
    "payload": {
      "product": "汽油",
      "action": "status"
    }
  }'

# 查看流向分布
curl http://localhost:8005/api/v1/sales/flow
```

### 7.3 返回示例

```json
{
  "agent": "SalesAgent",
  "status": "completed",
  "result": {
    "region": "华东",
    "product": "汽油",
    "final_price": 8275,
    "price_change": 50,
    "arbitrage_window": {
      "window": "打开",
      "profit": 125,
      "direction": "山东→华东"
    },
    "recommendation": "华东汽油报价¥8275/吨，上调50"
  }
}
```

---

## 8. 风险告警

### 8.1 告警等级

| 等级 | 标识 | 说明 | 响应时限 |
|------|------|------|----------|
| R1 | 🔴 | 紧急，自动执行 | <5分钟 |
| R2 | 🟠 | 严重，需确认 | <15分钟 |
| R3 | 🟡 | 警告，需关注 | <1小时 |
| R4 | 🔵 | 注意，监控 | <4小时 |

### 8.2 告警通知

告警会通过以下渠道通知：

- **监控面板**: 实时闪烁告警
- **短信**: R1/R2级别
- **邮件**: 所有级别

### 8.3 常见告警处理

#### 敞口超预警 (R3)
```
告警信息: 敞口 1.85亿 > 预警线 1.5亿
处理步骤:
1. 查看头寸明细
2. 评估敞口来源
3. 决定是否对冲
4. 如需对冲，调用 /api/v1/position/hedge
```

#### 匹配度下降 (R3)
```
告警信息: 期限匹配度 87% < 预警线 90%
处理步骤:
1. 查看期现匹配详情
2. 评估采购计划
3. 决定是否补购
4. 调整后续点价节奏
```

---

## 9. 故障处理

### 9.1 Agent无响应

```bash
# 检查Agent进程
docker-compose ps

# 查看Agent日志
docker-compose logs -f futures-agent

# 重启Agent
docker-compose restart futures-agent

# 如仍无法恢复，检查端口占用
netstat -an | grep 8001
```

### 9.2 RabbitMQ连接失败

```bash
# 检查RabbitMQ状态
docker-compose ps rabbitmq

# 访问管理界面
http://localhost:15672

# 重启RabbitMQ
docker-compose restart rabbitmq

# 等待30秒后重试
```

### 9.3 数据库连接异常

```bash
# 检查数据库状态
docker-compose ps timescaledb postgres

# 查看数据库日志
docker-compose logs -f timescaledb

# 重启数据库
docker-compose restart timescaledb postgres
```

### 9.4 紧急回滚

如需紧急回滚到之前版本：

```bash
# 停止当前服务
docker-compose down

# 切换到之前版本
git checkout v1.0.0

# 重新启动
docker-compose up -d
```

---

## 附录

### A. 联系支持

| 部门 | 联系人 | 联系方式 |
|------|--------|----------|
| 技术支持 | 工部 | tech@refinery.com |
| 风控咨询 | 刑部 | risk@refinery.com |
| 业务咨询 | 各业务部门 | - |

### B. 版本历史

| 版本 | 日期 | 更新内容 |
|------|------|----------|
| v1.0 | 2026-03-28 | 初版发布 |

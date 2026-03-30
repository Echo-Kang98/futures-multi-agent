# 数字炼厂五大板块Agent系统部署方案
**版本**: v1.0
**日期**: 2026-03-28
**任务ID**: JJC-20260328-002
**部门**: 兵部

---

## 1. 系统架构

```
┌──────────────────────────────────────────────────────────────────────┐
│                          External Network                             │
│                    (Load Balancer / Nginx)                           │
└──────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌──────────────────────────────────────────────────────────────────────┐
│                           API Gateway                                 │
│                    (Kong / Traefik)  :8000                          │
└──────────────────────────────────────────────────────────────────────┘
                                    │
         ┌────────────┬─────────────┬─────────────┬─────────────┐
         │            │             │             │             │
         ▼            ▼             ▼             ▼             ▼
┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐
│  Futures   │ │ Position   │ │Integration │ │Processing  │ │  Sales     │
│   Agent    │ │   Agent    │ │   Agent    │ │   Agent    │ │   Agent    │
│   :8001    │ │   :8002    │ │   :8003    │ │   :8004    │ │   :8005    │
└────────────┘ └────────────┘ └────────────┘ └────────────┘ └────────────┘
         │            │             │             │             │
         └────────────┴─────────────┴─────────────┴─────────────┘
                                    │
                                    ▼
                         ┌─────────────────────┐
                         │  Message Queue Bus  │
                         │    (RabbitMQ)       │
                         │    :5672/:15672    │
                         └─────────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │                          │                          │
         ▼                          ▼                          ▼
┌────────────┐            ┌────────────┐            ┌────────────┐
│TimescaleDB │            │ PostgreSQL │            │   Redis    │
│  :5432     │            │  :5433     │            │  :6379     │
└────────────┘            └────────────┘            └────────────┘
```

---

## 2. Docker Compose配置

### 2.1 主配置文件

```yaml
version: '3.8'

services:
  # === API Gateway ===
  api-gateway:
    image: kong:3.4
    container_name: refinery-api-gateway
    ports:
      - "8000:8000"    # HTTP
      - "8443:8443"    # HTTPS
      - "8001:8001"    # Admin HTTP
      - "8444:8444"    # Admin HTTPS
    environment:
      KONG_DATABASE: "off"
      KONG_DECLARATIVE_CONFIG: /usr/local/kong/kong.yml
      KONG_PROXY_ACCESS_LOG: /dev/stdout
      KONG_ADMIN_ACCESS_LOG: /dev/stdout
      KONG_LOG_LEVEL: info
    volumes:
      - ./kong.yml:/usr/local/kong/kong.yml
    restart: unless-stopped
    networks:
      - refinery-network

  # === Agent Containers ===
  futures-agent:
    build:
      context: ../gongbu/agents
      dockerfile: Dockerfile
    image: refinery/futures-agent:latest
    container_name: refinery-futures-agent
    ports:
      - "8001:8000"
    environment:
      - AGENT_ID=futures_agent
      - AGENT_TYPE=FuturesAgent
      - RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672
      - REDIS_URL=redis://redis:6379
      - LOG_LEVEL=INFO
    depends_on:
      - rabbitmq
      - redis
    restart: unless-stopped
    networks:
      - refinery-network

  position-agent:
    build:
      context: ../gongbu/agents
      dockerfile: Dockerfile
    image: refinery/position-agent:latest
    container_name: refinery-position-agent
    ports:
      - "8002:8000"
    environment:
      - AGENT_ID=position_agent
      - AGENT_TYPE=PositionAgent
      - RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672
      - POSTGRES_URL=postgresql://postgres:postgres@postgres:5432/refinery
      - LOG_LEVEL=INFO
    depends_on:
      - rabbitmq
      - postgres
    restart: unless-stopped
    networks:
      - refinery-network

  integration-agent:
    build:
      context: ../gongbu/agents
      dockerfile: Dockerfile
    image: refinery/integration-agent:latest
    container_name: refinery-integration-agent
    ports:
      - "8003:8000"
    environment:
      - AGENT_ID=integration_agent
      - AGENT_TYPE=IntegrationAgent
      - RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672
      - REDIS_URL=redis://redis:6379
      - LOG_LEVEL=INFO
    depends_on:
      - rabbitmq
      - redis
    restart: unless-stopped
    networks:
      - refinery-network

  processing-agent:
    build:
      context: ../gongbu/agents
      dockerfile: Dockerfile
    image: refinery/processing-agent:latest
    container_name: refinery-processing-agent
    ports:
      - "8004:8000"
    environment:
      - AGENT_ID=processing_agent
      - AGENT_TYPE=ProcessingAgent
      - RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672
      - POSTGRES_URL=postgresql://postgres:postgres@postgres:5432/refinery
      - REDIS_URL=redis://redis:6379
      - LOG_LEVEL=INFO
    depends_on:
      - rabbitmq
      - postgres
      - redis
    restart: unless-stopped
    networks:
      - refinery-network

  sales-agent:
    build:
      context: ../gongbu/agents
      dockerfile: Dockerfile
    image: refinery/sales-agent:latest
    container_name: refinery-sales-agent
    ports:
      - "8005:8000"
    environment:
      - AGENT_ID=sales_agent
      - AGENT_TYPE=SalesAgent
      - RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672
      - POSTGRES_URL=postgresql://postgres:postgres@postgres:5432/refinery
      - REDIS_URL=redis://redis:6379
      - LOG_LEVEL=INFO
    depends_on:
      - rabbitmq
      - postgres
      - redis
    restart: unless-stopped
    networks:
      - refinery-network

  # === Message Queue ===
  rabbitmq:
    image: rabbitmq:3.12-management
    container_name: refinery-rabbitmq
    ports:
      - "5672:5672"     # AMQP
      - "15672:15672"   # Management UI
      - "15692:15692"   # Metrics
    environment:
      - RABBITMQ_DEFAULT_USER=guest
      - RABBITMQ_DEFAULT_PASS=guest
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq
      - ./rabbitmq.conf:/etc/rabbitmq/rabbitmq.conf
    restart: unless-stopped
    networks:
      - refinery-network

  # === Databases ===
  timescaledb:
    image: timescale/timescaledb:latest-pg15
    container_name: refinery-timescaledb
    ports:
      - "5432:5432"
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
      - POSTGRES_DB=refinery
    volumes:
      - timescaledb_data:/var/lib/postgresql/data
      - ./init-timescaledb.sql:/docker-entrypoint-initdb.d/init.sql
    restart: unless-stopped
    networks:
      - refinery-network

  postgres:
    image: postgres:15
    container_name: refinery-postgres
    ports:
      - "5433:5432"
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
      - POSTGRES_DB=refinery
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-postgres.sql:/docker-entrypoint-initdb.d/init.sql
    restart: unless-stopped
    networks:
      - refinery-network

  redis:
    image: redis:7-alpine
    container_name: refinery-redis
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
      - ./redis.conf:/usr/local/etc/redis/redis.conf
    command: redis-server /usr/local/etc/redis/redis.conf
    restart: unless-stopped
    networks:
      - refinery-network

  # === Monitoring ===
  prometheus:
    image: prom/prometheus:latest
    container_name: refinery-prometheus
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
    restart: unless-stopped
    networks:
      - refinery-network

  grafana:
    image: grafana/grafana:latest
    container_name: refinery-grafana
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - grafana_data:/var/lib/grafana
    depends_on:
      - prometheus
    restart: unless-stopped
    networks:
      - refinery-network

networks:
  refinery-network:
    driver: bridge

volumes:
  rabbitmq_data:
  timescaledb_data:
  postgres_data:
  redis_data:
  prometheus_data:
  grafana_data:
```

### 2.2 Agent Dockerfile

```dockerfile
# agents/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 环境变量
ENV PYTHONUNBUFFERED=1
ENV AGENT_ID=${AGENT_ID:-default_agent}
ENV LOG_LEVEL=INFO

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8000/health').raise_for_status()"

# 启动命令
CMD ["python", "-m", "agent_service"]
```

### 2.3 requirements.txt

```
# agents/requirements.txt
fastapi==0.109.0
uvicorn==0.27.0
pydantic==2.5.0
aio-pika==9.3.0
redis==5.0.0
psycopg2-binary==2.9.9
sqlalchemy==2.0.25
python-json-logger==2.0.7
```

---

## 3. API接口设计

### 3.1 API网关路由配置 (kong.yml)

```yaml
# kong.yml
apiVersion: kong/3.0
services:
  - name: futures-agent
    url: http://futures-agent:8000
    routes:
      - name: futures-route
        paths:
          - /api/v1/futures
        methods:
          - GET
          - POST

  - name: position-agent
    url: http://position-agent:8000
    routes:
      - name: position-route
        paths:
          - /api/v1/position
        methods:
          - GET
          - POST

  - name: integration-agent
    url: http://integration-agent:8000
    routes:
      - name: integration-route
        paths:
          - /api/v1/integration
        methods:
          - GET
          - POST

  - name: processing-agent
    url: http://processing-agent:8000
    routes:
      - name: processing-route
        paths:
          - /api/v1/processing
        methods:
          - GET
          - POST

  - name: sales-agent
    url: http://sales-agent:8000
    routes:
      - name: sales-route
        paths:
          - /api/v1/sales
        methods:
          - GET
          - POST

plugins:
  - name: rate-limiting
    config:
      minute: 100
      policy: local
  - name: cors
  - name: request-transformer
```

### 3.2 Agent API服务框架

```python
# agents/agent_service.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import uvicorn
import os

app = FastAPI(title="Agent Service", version="1.0.0")

# Agent实例（根据环境变量加载）
AGENT_TYPE = os.getenv("AGENT_TYPE", "BaseAgent")
AGENT_ID = os.getenv("AGENT_ID", "default")

# 动态加载Agent
from agents import get_agent
agent_instance = get_agent(AGENT_ID) if AGENT_TYPE != "BaseAgent" else None

class TaskRequest(BaseModel):
    task_type: str
    payload: Dict[str, Any]

class TaskResponse(BaseModel):
    agent: str
    status: str
    result: Dict[str, Any]

@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent_id": AGENT_ID, "agent_type": AGENT_TYPE}

@app.post("/api/v1/tasks", response_model=TaskResponse)
async def submit_task(request: TaskRequest):
    if not agent_instance:
        raise HTTPException(status_code=500, detail="Agent not initialized")
    
    try:
        result = agent_instance.handle_task(request.payload)
        return TaskResponse(
            agent=AGENT_ID,
            status="completed",
            result=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v1/status")
async def get_status():
    if not agent_instance:
        raise HTTPException(status_code=500, detail="Agent not initialized")
    return {
        "agent_id": AGENT_ID,
        "status": agent_instance.status.value,
        "capabilities": agent_instance.get_capabilities()
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### 3.3 各Agent API端点

#### 期货Agent API

| 方法 | 端点 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /api/v1/futures/analyze | 分析期货 | `{contract, action}` |
| GET | /api/v1/futures/signals | 获取信号 | - |
| POST | /api/v1/futures/subscribe | 订阅信号 | `{callback_url}` |

#### 头寸Agent API

| 方法 | 端点 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /api/v1/position/scan | 扫描敞口 | `{}` |
| POST | /api/v1/position/hedge | 对冲建议 | `{target_exposure}` |
| GET | /api/v1/position/alerts | 活跃预警 | - |
| GET | /api/v1/position/greeks | 希腊值 | - |

#### 期现结合Agent API

| 方法 | 端点 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /api/v1/integration/match | 期现匹配 | `{crude_type, spot_price, futures_price}` |
| POST | /api/v1/integration/arbitrage | 套利监控 | `{region_from, region_to, product}` |
| GET | /api/v1/integration/profit | 锁定利润 | - |

#### 加工采购Agent API

| 方法 | 端点 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /api/v1/processing/optimize | FCC优化 | `{target_load, temp_delta}` |
| POST | /api/v1/processing/evaluate | 原油评估 | `{crude_type, offers}` |
| GET | /api/v1/processing/yields | 当前收率 | - |

#### 销售Agent API

| 方法 | 端点 | 说明 | 请求体 |
|------|------|------|--------|
| POST | /api/v1/sales/quote | 报价 | `{region, product, base_price}` |
| POST | /api/v1/sales/optimize | 流向优化 | `{product, inventory}` |
| POST | /api/v1/sales/inventory | 库存管理 | `{product, action}` |
| GET | /api/v1/sales/flow | 流向分布 | - |

---

## 4. 部署操作指南

### 4.1 快速启动

```bash
# 1. 克隆代码
git clone <repo>
cd refinery-multi-agent

# 2. 启动所有服务
docker-compose up -d

# 3. 检查服务状态
docker-compose ps

# 4. 查看日志
docker-compose logs -f futures-agent

# 5. 验证API
curl http://localhost:8000/api/v1/futures/status
```

### 4.2 扩缩容

```bash
# 扩缩容Agent
docker-compose up -d --scale futures-agent=3

# 滚动更新
docker-compose up -d --build futures-agent
```

### 4.3 监控

- API Gateway: http://localhost:8000
- RabbitMQ: http://localhost:15672 (guest/guest)
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000 (admin/admin)

---

## 5. 环境变量配置

```bash
# .env 文件
COMPOSE_PROJECT_NAME=refinery

# 数据库
POSTGRES_PASSWORD=postgres
TIMESCALEDB_PASSWORD=postgres

# RabbitMQ
RABBITMQ_DEFAULT_USER=guest
RABBITMQ_DEFAULT_PASS=guest

# Redis
REDIS_PASSWORD=

# 日志级别
LOG_LEVEL=INFO
```

---

## 6. 健康检查与告警

### 6.1 健康检查端点

```bash
# 检查所有Agent
for port in 8001 8002 8003 8004 8005; do
  curl -s http://localhost:$port/health || echo "Agent on $port FAILED"
done
```

### 6.2 告警规则(Prometheus)

```yaml
# prometheus.yml - alerting rules
groups:
  - name: agent_alerts
    rules:
      - alert: AgentDown
        expr: up{job="refinery-agents"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Agent {{ $labels.instance }} is down"
```

# 数字炼厂五大板块Agent系统部署与运维方案

> **任务ID**: JJC-20260328-002  
> **版本**: v1.0  
> **日期**: 2026-03-28  
> **编制**: 兵部

---

## 一、五大板块Agent部署架构

### 1.1 Agent板块划分

| 板块 | Agent名称 | 职责 | 副本策略 | 资源预留 |
|------|-----------|------|----------|----------|
| **规划板块** | Planner Agent | 任务分解与调度 | 2主备 | 2CPU/4GB |
| **执行板块** | Executor Agent | 指令执行与反馈 | 3主动 | 1CPU/2GB |
| **审查板块** | Reviewer Agent | 结果验证与质量评估 | 2主备 | 1.5CPU/3GB |
| **风险板块** | Risk Agent | 风险识别与量化 | 1主 | 1CPU/2GB |
| **存储板块** | Storage Agent | 数据持久化与检索 | 1主+1从 | 2CPU/4GB |
| **协调板块** | Coordinator Agent | 全局状态与路由 | 3主备(选主) | 1CPU/2GB |

### 1.2 进程隔离方案

#### 容器化部署架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                     Kubernetes Cluster (K3s)                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Namespace: refinery-production                               │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │                                                               │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │  │
│  │  │ Planner     │  │ Executor    │  │ Reviewer    │          │  │
│  │  │ ┌─────────┐ │  │ ┌─────────┐ │  │ ┌─────────┐ │          │  │
│  │  │ │ Agent   │ │  │ │ Agent   │ │  │ │ Agent   │ │          │  │
│  │  │ │ Container│ │  │ │ Container│ │  │ │ Container│ │          │  │
│  │  │ └─────────┘ │  │ └─────────┘ │  │ └─────────┘ │          │  │
│  │  │   [副本×2]  │  │   [副本×3]  │  │   [副本×2]  │          │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘          │  │
│  │        │                │                 │                   │  │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │  │
│  │  │ Planner     │  │ Executor    │  │ Reviewer    │          │  │
│  │  │ ConfigMap   │  │ ConfigMap   │  │ ConfigMap   │          │  │
│  │  │ Secret      │  │ Secret      │  │ Secret      │          │  │
│  │  └─────────────┘  └─────────────┘  └─────────────┘          │  │
│  │                                                               │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Namespace: refinery-infra (基础设施)                         │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐    │  │
│  │  │RabbitMQ│ │Redis   │ │Timescale│ │Postgres│ │MongoDB │    │  │
│  │  │ Cluster│ │Cluster │ │DB      │ │       │ │        │    │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Namespace: monitoring                                         │  │
│  ├──────────────────────────────────────────────────────────────┤  │
│  │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐              │  │
│  │  │Prometh.│ │Grafana │ │AlertMgr│ │Loki    │              │  │
│  │  └────────┘ └────────┘ └────────┘ └────────┘              │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

#### 进程隔离策略

| 隔离层级 | 实现方式 | 配置要点 |
|----------|----------|----------|
| **容器级隔离** | 每个Agent独占容器 | 设置`securityContext.runAsNonRoot=true`，禁用 privileged 容器 |
| **网络隔离** | Kubernetes NetworkPolicy | 默认 deny-all，按需放行指定流向 |
| **资源隔离** | Resource Quota/Limit | CPU limit 设为 request 的 2-3 倍 |
| **存储隔离** | PVC 独立卷 | 每个Agent使用独立 PVC，避免互相争抢 |
| **环境隔离** | ConfigMap/Secret | 按 namespace 和 Agent 类型分离配置 |

### 1.3 容器镜像设计

#### 多阶段构建 Dockerfile 模板

```dockerfile
# Stage 1: Builder
FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# Stage 2: Runtime
FROM python:3.11-slim AS runtime
WORKDIR /app

# 安全加固：非 root 运行
RUN groupadd --gid 1000 agent && \
    useradd --uid 1000 --gid agent --shell /bin/bash agent

# 复制依赖
COPY --from=builder /root/.local /app/.local
COPY ./src /app/src
COPY ./config /app/config

# 环境变量（不包含敏感信息）
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV AGENT_MODE=production

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

# 切换非 root 用户
USER agent
EXPOSE 8080
ENTRYPOINT ["python", "-m", "src.agent.main"]
```

### 1.4 Kubernetes Deployment 配置

```yaml
# planner-agent-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: planner-agent
  namespace: refinery-production
  labels:
    app: planner-agent
    plateau: planning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: planner-agent
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: planner-agent
        plateau: planning
    spec:
      serviceAccountName: agent-sa
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
      containers:
        - name: agent
          image: registry.shangshu.io/refinery/planner-agent:v1.0
          ports:
            - containerPort: 8080
              name: http
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2000m"
              memory: "4Gi"
          env:
            - name: AGENT_TYPE
              value: "planner"
            - name: RABBITMQ_HOST
              valueFrom:
                configMapKeyRef:
                  name: mq-config
                  key: host
            - name: RABBITMQ_PORT
              value: "5672"
          envFrom:
            - secretRef:
                name: agent-secrets
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
            failureThreshold: 3
          volumeMounts:
            - name: config
              mountPath: /app/config
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: planner-config
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: planner-agent
                topologyKey: kubernetes.io/hostname
---
apiVersion: v1
kind: Service
metadata:
  name: planner-agent-svc
  namespace: refinery-production
spec:
  selector:
    app: planner-agent
  ports:
    - port: 8080
      targetPort: 8080
  type: ClusterIP
```

---

## 二、服务发现与负载均衡

### 2.1 服务发现架构

#### 核心服务注册中心

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Service Discovery Layer                         │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                   Consul / etcd Cluster                       │  │
│   │  ┌────────┐  ┌────────┐  ┌────────┐                          │  │
│   │  │Consul │  │Consul │  │Consul │                           │  │
│   │  │Node-1 │  │Node-2 │  │Node-3 │                           │  │
│   │  └────────┘  └────────┘  └────────┘                          │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│                              │ 注册/注销/心跳                         │
│                              ▼                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                    Agent Pods                                │  │
│   │  ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐            │  │
│   │  │Planner │  │Executor│  │Reviewer│  │Storage │            │  │
│   │  │Agent   │  │Agent   │  │Agent   │  │Agent   │            │  │
│   │  └────────┘  └────────┘  └────────┘  └────────┘            │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

#### 服务注册/发现流程

```python
# Agent 启动时注册
class ServiceRegistry:
    def __init__(self, consul_host: str, agent_info: dict):
        self.consul = consul
        self.agent_info = agent_info
        
    def register(self):
        """向 Consul 注册服务"""
        service_id = f"{self.agent_info['name']}-{uuid4()}"
        self.consul.agent.service.register(
            name=self.agent_info['type'],
            service_id=service_id,
            address=self.agent_info['ip'],
            port=self.agent_info['port'],
            tags=[self.agent_info['plateau'], 'production'],
            check={
                'ttl': '30s',
                'status': 'passing'
            }
        )
        # 启动心跳续约协程
        asyncio.create_task(self._heartbeat_loop())
        
    async def _heartbeat_loop(self):
        """每 10 秒续约一次"""
        while True:
            await asyncio.sleep(10)
            try:
                self.consul.agent.check.ttl_pass(
                    service_id=self.service_id,
                    notes="心跳正常"
                )
            except Exception as e:
                logger.error(f"心跳失败: {e}")
                
    async def deregister(self):
        """优雅下线时注销"""
        self.consul.agent.service.deregister(self.service_id)
```

### 2.2 负载均衡策略

#### 各板块负载均衡配置

| 板块 | 负载均衡策略 | 算法 | 健康检查 |
|------|--------------|------|----------|
| Planner | 请求分发 | 加权轮询(权重=健康度) | /health/ready |
| Executor | 任务分发 | 最小连接数 | /health/ready |
| Reviewer | 请求分发 | 轮询 | /health/ready |
| Risk | 单主访问 | Leader选举 | /health/ready |
| Storage | 读写分离 | 读:轮询, 写:主节点 | /health/ready |
| Coordinator | 请求分发 | 加权轮询 | /health/ready |

#### Kubernetes Service 配置示例

```yaml
# executor-agent-service.yaml
apiVersion: v1
kind: Service
metadata:
  name: executor-agent-svc
  namespace: refinery-production
  annotations:
    # 负载均衡注释
    load-balancer.ingress.kubernetes.io/load-balancer-ip: "10.96.0.100"
spec:
  selector:
    app: executor-agent
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
  type: ClusterIP
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
---
# Headless Service（用于有状态服务选举）
apiVersion: v1
kind: Service
metadata:
  name: coordinator-agent-headless
  namespace: refinery-production
spec:
  selector:
    app: coordinator-agent
  clusterIP: None  # Headless
  ports:
    - port: 8080
---
# 外部流量策略
apiVersion: v1
kind: Endpoints
metadata:
  name: executor-agent-svc
  namespace: refinery-production
subsets:
  - addresses:
      - ip: 10.244.1.10
        targetRef:
          kind: Pod
          name: executor-agent-abc123
    ports:
      - port: 8080
```

### 2.3 服务网格集成 (Istio)

```yaml
# istio-gateway.yaml
apiVersion: networking.istio.io/v1beta1
kind: Gateway
metadata:
  name: refinery-gateway
spec:
  selector:
    istio: ingressgateway
  servers:
    - port:
        number: 80
        name: http
        protocol: HTTP
      hosts:
        - "*.refinery.shangshu.io"
      tls:
        httpsRedirect: true
    - port:
        number: 443
        name: https
        protocol: HTTPS
      hosts:
        - "*.refinery.shangshu.io"
      tls:
        mode: SIMPLE
        credentialName: refinery-tls-cert
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: executor-agent-vs
spec:
  hosts:
    - executor.refinery.shangshu.io
  http:
    - match:
        - uri:
            prefix: /api/v1/tasks
      route:
        - destination:
            host: executor-agent-svc
            port:
              number: 8080
          weight: 100
      retries:
        attempts: 3
        perTryTimeout: 10s
        retryOn: 5xx,reset,connect-failure
      timeout: 60s
```

---

## 三、监控指标体系（各板块KPI）

### 3.1 指标采集架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                      Metrics Collection                             │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                    Prometheus Server                          │  │
│   │   ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐            │  │
│   │   │ scrape │  │ scrape │  │ scrape │  │ scrape │            │  │
│   │   │ Planner│  │Executor│  │Reviewer│  │Storage │            │  │
│   │   └────────┘  └────────┘  └────────┘  └────────┘            │  │
│   │                                                              │  │
│   │   ┌──────────────────────────────────────────────────────┐   │  │
│   │   │              PromQL / Alert Rules                    │   │  │
│   │   └──────────────────────────────────────────────────────┘   │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│                              ▼                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                    Grafana Dashboard                          │  │
│   │   ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐            │  │
│   │   │ 全局   │  │ 规划   │  │ 执行   │  │ 审查   │            │  │
│   │   │ 视图   │  │ 板块   │  │ 板块   │  │ 板块   │            │  │
│   │   └────────┘  └────────┘  └────────┘  └────────┘            │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 各板块KPI指标

#### 3.2.1 规划板块 (Planner) KPI

| 指标名称 | 类型 | 定义 | 目标值 | 告警阈值 |
|----------|------|------|--------|----------|
| `planner_plan_generation_duration_seconds` | Histogram | 计划生成耗时 | P95<3s | P95>5s |
| `planner_plan_generation_total` | Counter | 计划生成总数 | - | - |
| `planner_plan_success_total` | Counter | 成功计划数 | 成功率>98% | <95% |
| `planner_plan_failed_total` | Counter | 失败计划数 | 失败率<2% | >5% |
| `planner_task_decomposition_count` | Gauge | 单计划任务分解数 | - | >1000 |
| `planner_dag_depth` | Gauge | DAG深度 | <20层 | >30层 |
| `planner_queue_size` | Gauge | 待规划任务队列 | <50 | >100 |
| `planner_resource_conflicts_total` | Counter | 资源冲突次数 | <5/日 | >20/日 |

#### 3.2.2 执行板块 (Executor) KPI

| 指标名称 | 类型 | 定义 | 目标值 | 告警阈值 |
|----------|------|------|--------|----------|
| `executor_task_execution_duration_seconds` | Histogram | 任务执行耗时 | P95<10s | P95>30s |
| `executor_tasks_total` | Counter | 执行任务总数 | - | - |
| `executor_tasks_success_total` | Counter | 成功任务数 | 成功率>99% | <97% |
| `executor_tasks_failed_total` | Counter | 失败任务数 | 失败率<1% | >3% |
| `executor_tasks_retry_total` | Counter | 重试任务数 | 重试率<5% | >15% |
| `executor_task_timeout_total` | Counter | 超时任务数 | 超时率<1% | >3% |
| `executor_active_tasks` | Gauge | 正在执行任务数 | - | >500 |
| `executor_worker_utilization` | Gauge | Worker利用率 | 60-80% | >90% |
| `executor_heartbeat_missed_total` | Counter | 心跳丢失次数 | <1/小时 | >5/小时 |

#### 3.2.3 审查板块 (Reviewer) KPI

| 指标名称 | 类型 | 定义 | 目标值 | 告警阈值 |
|----------|------|------|--------|----------|
| `reviewer_review_duration_seconds` | Histogram | 审查耗时 | P95<5s | P95>15s |
| `reviewer_reviews_total` | Counter | 审查总数 | - | - |
| `reviewer_approved_total` | Counter | 审查通过数 | 通过率>90% | <80% |
| `reviewer_rejected_total` | Counter | 审查拒绝数 | 拒绝率<10% | >20% |
| `reviewer_corrections_total` | Counter | 修正建议数 | 人均<3/任务 | >5/任务 |
| `reviewer_rule_violations_detected` | Counter | 规则违规检出 | - | 突增>200% |
| `reviewer_false_positive_rate` | Gauge | 误报率 | <5% | >10% |
| `reviewer_queue_size` | Gauge | 待审查队列 | <100 | >300 |

#### 3.2.4 风险板块 (Risk) KPI

| 指标名称 | 类型 | 定义 | 目标值 | 告警阈值 |
|----------|------|------|--------|----------|
| `risk_assessment_duration_seconds` | Histogram | 风险评估耗时 | P95<2s | P5>5s |
| `risk_assessments_total` | Counter | 评估总数 | - | - |
| `risk_high_severity_count` | Counter | 高风险检出数 | <5/日 | >15/日 |
| `risk_medium_severity_count` | Counter | 中风险检出数 | <20/日 | >50/日 |
| `risk_low_severity_count` | Counter | 低风险检出数 | - | 突增>300% |
| `risk_mitigation_success_total` | Counter | 缓解成功数 | 成功率>95% | <90% |
| `risk_model_drift_score` | Gauge | 模型漂移分数 | <0.1 | >0.3 |
| `risk_assessment_accuracy` | Gauge | 评估准确率 | >85% | <75% |

#### 3.2.5 存储板块 (Storage) KPI

| 指标名称 | 类型 | 定义 | 目标值 | 告警阈值 |
|----------|------|------|--------|----------|
| `storage_write_duration_seconds` | Histogram | 写入耗时 | P99<100ms | P99>500ms |
| `storage_read_duration_seconds` | Histogram | 读取耗时 | P99<50ms | P99>200ms |
| `storage_write_total` | Counter | 写入总数 | - | - |
| `storage_read_total` | Counter | 读取总数 | - | - |
| `storage_write_errors_total` | Counter | 写入错误数 | <0.01% | >0.1% |
| `storage_read_errors_total` | Counter | 读取错误数 | <0.01% | >0.1% |
| `storage_disk_usage_percent` | Gauge | 磁盘使用率 | <70% | >85% |
| `storage_replication_lag_seconds` | Gauge | 复制延迟 | <5s | >30s |
| `storage_connection_pool_usage` | Gauge | 连接池使用率 | <80% | >95% |

### 3.3 Prometheus 采集配置

```yaml
# prometheus/agent-scrape-config.yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
scrape_configs:
  - job_name: 'planner-agent'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['refinery-production']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: planner-agent
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_number]
        regex: "8080"
        action: keep
      - target_label: __address__
        replacement: $1:$2

  - job_name: 'executor-agent'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['refinery-production']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: executor-agent
        action: keep

  - job_name: 'reviewer-agent'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['refinery-production']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: reviewer-agent
        action: keep

  - job_name: 'risk-agent'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['refinery-production']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: risk-agent
        action: keep

  - job_name: 'storage-agent'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['refinery-production']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: storage-agent
        action: keep
```

### 3.4 Grafana 仪表板配置

```json
{
  "dashboard": {
    "title": "数字炼厂Agent系统 - 全局视图",
    "panels": [
      {
        "title": "各板块请求量分布",
        "type": "piechart",
        "targets": [
          {
            "expr": "sum by (plateau) (agent_requests_total)",
            "legendFormat": "{{plateau}}"
          }
        ]
      },
      {
        "title": "各板块响应时间 P95",
        "type": "timeseries",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, sum by (plateau, le) (rate(agent_request_duration_bucket[5m])))",
            "legendFormat": "{{plateau}}"
          }
        ]
      },
      {
        "title": "各板块错误率",
        "type": "timeseries",
        "targets": [
          {
            "expr": "sum by (plateau) (rate(agent_errors_total[5m])) / sum by (plateau) (rate(agent_requests_total[5m])) * 100",
            "legendFormat": "{{plateau}}"
          }
        ]
      },
      {
        "title": "系统健康状态",
        "type": "stat",
        "targets": [
          {
            "expr": "count(up{job=~\"agent-.*\"} == 1) / count(up{job=~\"agent-.*\"}) * 100",
            "legendFormat": "健康率"
          }
        ]
      }
    ]
  }
}
```

---

## 四、故障应急响应流程

### 4.1 故障分级定义

| 等级 | 标识 | 定义 | 响应时间 | 处理时限 |
|------|------|------|----------|----------|
| **P0 灾难级** | 🔴 红色 | 整个系统不可用或核心板块全部故障 | 5分钟内 | 30分钟恢复 |
| **P1 严重级** | 🟠 橙色 | 单个核心板块不可用，影响主流程 | 15分钟内 | 1小时恢复 |
| **P2 警告级** | 🟡 黄色 | 单个Agent故障，有冗余不影响业务 | 30分钟内 | 4小时恢复 |
| **P3 提示级** | 🟢 绿色 | 性能下降、偶发错误 | 2小时内 | 下一个班次 |

### 4.2 故障响应流程图

```
┌─────────────────────────────────────────────────────────────────────┐
│                      故障应急响应流程                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   故障发生 ──┬──> 自动告警触发 ──> 值班人员确认                      │
│              │                          │                           │
│              │                          ▼                           │
│              │                   ┌─────────────┐                     │
│              │                   │ 判定故障等级 │                     │
│              │                   └─────────────┘                     │
│              │                    │         │                       │
│              │               P0/P1       P2/P3                      │
│              │                  │           │                       │
│              │                  ▼           ▼                       │
│              │           ┌───────────┐ ┌───────────┐               │
│              │           │ 启动应急  │ │ 常规处理  │               │
│              │           │  预案     │ │  流程     │               │
│              │           └───────────┘ └───────────┘               │
│              │                  │           │                       │
│              │                  ▼           ▼                       │
│              │           ┌─────────────────────────┐                │
│              │           │   故障定位与分析        │                │
│              │           └─────────────────────────┘                │
│              │                      │                               │
│              │                      ▼                               │
│              │           ┌─────────────────────────┐                │
│              │           │   执行恢复操作          │                │
│              │           │ - 重启服务              │                │
│              │           │ - 切换备机              │                │
│              │           │ - 回滚版本              │                │
│              │           └─────────────────────────┘                │
│              │                      │                               │
│              │                      ▼                               │
│              │           ┌─────────────────────────┐                │
│              │           │   验证服务正常          │                │
│              │           └─────────────────────────┘                │
│              │                      │                               │
│              │                  验证通过                             │
│              │                      │                               │
│              │                      ▼                               │
│              │           ┌─────────────────────────┐                │
│              └──────────►│   故障复盘与报告        │                │
│                          └─────────────────────────┘                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 4.3 各板块故障处置手册

#### 4.3.1 规划板块故障处置

| 故障场景 | 症状 | 应急操作 | 修复步骤 |
|----------|------|----------|----------|
| Planner无响应 | 新任务排队>50 | 1. 检查Pod状态<br>2. 重启Pod<br>3. 切换备用节点 | 1. kubectl delete pod<br>2. 检查内存/CPU<br>3. 查看日志定位原因 |
| 计划生成超时 | P95>10s | 1. 临时增加副本<br>2. 关闭非关键功能 | 1. kubectl scale<br>2. 检查外部依赖 |
| DAG生成错误 | 任务分配失败 | 1. 降级到简单调度模式<br>2. 通知上游 | 1. 切换配置<br>2. 触发重规划 |

```bash
# Planner 故障应急脚本
#!/bin/bash
AGENT_NAME="planner-agent"
NAMESPACE="refinery-production"

echo "=== Planner Agent 故障应急 ==="

# 1. 检查Pod状态
echo "[1/5] 检查Pod状态..."
kubectl get pods -n $NAMESPACE -l app=$AGENT_NAME

# 2. 查看最近日志
echo "[2/5] 查看最近日志..."
kubectl logs -n $NAMESPACE -l app=$AGENT_NAME --tail=100

# 3. 重启故障Pod
echo "[3/5] 重启故障Pod..."
for pod in $(kubectl get pods -n $NAMESPACE -l app=$AGENT_NAME -o jsonpath='{.items[*].metadata.name}'); do
    status=$(kubectl get pod $pod -n $NAMESPACE -o jsonpath='{.status.phase}')
    if [ "$status" != "Running" ]; then
        echo "重启 Pod: $pod"
        kubectl delete pod $pod -n $NAMESPACE
    fi
done

# 4. 扩容应急
echo "[4/5] 扩容至3副本应急..."
kubectl scale deployment $AGENT_NAME -n $NAMESPACE --replicas=3

# 5. 等待服务恢复
echo "[5/5] 等待服务恢复..."
kubectl rollout status deployment/$AGENT_NAME -n $NAMESPACE --timeout=120s

echo "=== 应急完成，请检查服务状态 ==="
```

#### 4.3.2 执行板块故障处置

| 故障场景 | 症状 | 应急操作 | 修复步骤 |
|----------|------|----------|----------|
| Executor全部宕机 | 任务超时率高>20% | 1. 紧急扩容<br>2. 切换备用池 | 1. kubectl scale<br>2. 检查MQ连接 |
| 单Pod故障 | Worker离线 | 自动重调度 | 检查健康检查配置 |
| 任务堆积 | 队列深度>1000 | 1. 降速处理<br>2. 扩容 | 1. 调整消费速率<br>2. 扩容Executor |

```bash
# Executor 故障应急脚本
#!/bin/bash
NAMESPACE="refinery-production"
TARGET_RATIO=3

echo "=== Executor Agent 紧急扩容 ==="
CURRENT=$(kubectl get deployment executor-agent -n $NAMESPACE -o jsonpath='{.spec.replicas}')
echo "当前副本数: $CURRENT"

NEW_RATIO=$((TARGET_RATIO > CURRENT ? TARGET_RATIO : CURRENT))
echo "扩容至: $NEW_RATIO"

kubectl scale deployment executor-agent -n $NAMESPACE --replicas=$NEW_RATIO

echo "等待新Pod就绪..."
kubectl rollout status deployment/executor-agent -n $NAMESPACE --timeout=180s

echo "检查Pod状态..."
kubectl get pods -n $NAMESPACE -l app=executor-agent -o wide
```

#### 4.3.3 存储板块故障处置

| 故障场景 | 症状 | 应急操作 | 修复步骤 |
|----------|------|----------|----------|
| 写入失败 | 错误率>1% | 1. 切换写入备节点<br>2. 停止非关键写入 | 1. 触发故障转移<br>2. 降级写入策略 |
| 从节点延迟 | lag>30s | 1. 监控延迟增长<br>2. 扩容同步 | 1. 检查网络<br>2. 增加从节点 |
| 磁盘满 | 使用率>90% | 1. 紧急清理旧数据<br>2. 扩容存储 | 1. 清理30天前日志<br>2. PVC扩容 |

```bash
# Storage 故障检查脚本
#!/bin/bash
NAMESPACE="refinery-production"

echo "=== 存储健康检查 ==="

# 检查各存储组件状态
echo "[1/4] PostgreSQL状态..."
kubectl exec -n $NAMESPACE deploy/storage-postgres -- pg_isready

echo "[2/4] Redis状态..."
kubectl exec -n $NAMESPACE deploy/storage-redis -- redis-cli ping

echo "[3/4] MongoDB状态..."
kubectl exec -n $NAMESPACE deploy/storage-mongo -- mongosh --eval "db.adminCommand('ping')"

echo "[4/4] MinIO状态..."
kubectl exec -n $NAMESPACE deploy/storage-minio -- mc ready local

echo "=== 检查完成 ==="
```

### 4.4 告警规则配置

```yaml
# alertmanager/agent-alerts.yaml
groups:
  - name: agent_critical_alerts
    rules:
      # P0: 系统级故障
      - alert: AgentSystemDown
        expr: count(up{job="agent-.*"} == 0) / count(up{job="agent-.*"}) > 0.5
        for: 1m
        labels:
          severity: critical
          level: P0
        annotations:
          summary: "超过50%的Agent不可用"
          description: "当前可用Agent: {{ $value }}"

      # P1: 单板块故障
      - alert: PlannerPlateauDown
        expr: up{job="planner-agent"} == 0
        for: 2m
        labels:
          severity: high
          level:          level: P1
        annotations:
          summary: "规划板块Planner不可用"
          description: "Planner Agent {{ $labels.instance }} 已离线超过2分钟"

      # P1: 执行板块过载
      - alert: ExecutorOverloaded
        expr: executor_active_tasks / executor_worker_capacity > 0.9
        for: 5m
        labels:
          severity: high
          level: P1
        annotations:
          summary: "执行板块负载过高"
          description: "Executor {{ $labels.instance }} 利用率: {{ $value | humanizePercentage }}"

      # P2: 性能降级
      - alert: AgentHighLatency
        expr: histogram_quantile(0.95, rate(agent_request_duration_bucket[5m])) > 5
        for: 10m
        labels:
          severity: warning
          level: P2
        annotations:
          summary: "Agent响应延迟过高"
          description: "{{ $labels.agent_name }} P95延迟: {{ $value }}s"

      # P2: 错误率上升
      - alert: AgentHighErrorRate
        expr: rate(agent_errors_total[5m]) / rate(agent_requests_total[5m]) > 0.05
        for: 5m
        labels:
          severity: warning
          level: P2
        annotations:
          summary: "Agent错误率超过5%"
          description: "{{ $labels.agent_name }} 错误率: {{ $value | humanizePercentage }}"

      # P3: 队列堆积
      - alert: TaskQueueBacklog
        expr: agent_queue_size > 100
        for: 15m
        labels:
          severity: info
          level: P3
        annotations:
          summary: "任务队列堆积"
          description: "{{ $labels.agent_name }} 队列深度: {{ $value }}"
```

### 4.5 告警通知路由

| 告警级别 | P0 | P1 | P2 | P3 |
|----------|----|----|----|----|
| **电话call** | ✅ | ❌ | ❌ | ❌ |
| **短信** | ✅ | ✅ | ❌ | ❌ |
| **飞书** | ✅ | ✅ | ✅ | ❌ |
| **邮件** | ✅ | ✅ | ✅ | ✅ |

```yaml
# alertmanager/config.yaml
route:
  group_by: ['alertname', 'severity']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  receiver: 'default'
  routes:
    - match:
        level: P0
      receiver: 'critical-receiver'
      group_wait: 10s
    - match:
        level: P1
      receiver: 'high-receiver'
    - match:
        level: P2
      receiver: 'warning-receiver'

receivers:
  - name: 'critical-receiver'
    webhook_configs:
      - url: 'http://feishu-webhook:8080/alerts/critical'
        send_resolved: true
    pagerduty_configs:
      - service_key: '${PAGERDUTY_KEY}'
        severity: critical

  - name: 'high-receiver'
    webhook_configs:
      - url: 'http://feishu-webhook:8080/alerts/high'
        send_resolved: true

  - name: 'warning-receiver'
    webhook_configs:
      - url: 'http://feishu-webhook:8080/alerts/warning'
        send_resolved: true

  - name: 'default'
    email_configs:
      - to: 'ops-team@refinery.shangshu.io'
```

---

## 五、备份与灾难恢复

### 5.1 备份策略总览

```
┌─────────────────────────────────────────────────────────────────────┐
│                       备份架构分层                                   │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                     应用层备份                                 │  │
│   │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐              │  │
│   │  │Planner │ │Executor│ │Reviewer│ │ Risk   │              │  │
│   │  │State   │ │State   │ │State   │ │State   │              │  │
│   │  │Backup  │ │Backup  │ │Backup  │ │Backup  │              │  │
│   │  └────────┘ └────────┘ └────────┘ └────────┘              │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                     数据层备份                                 │  │
│   │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐              │  │
│   │  │Postgres│ │ Redis  │ │MongoDB │ │Timescale│              │  │
│   │  │ WAL+    │ │RDB/AOF │ │Replica │ │Backup   │              │  │
│   │  │ Full   │ │        │ │+Oplog  │ │         │              │  │
│   │  └────────┘ └────────┘ └────────┘ └────────┘              │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                     配置文件备份                               │  │
│   │  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐              │  │
│   │  │K8s     │ │TLS/    │ │Secrets │ │Config  │              │  │
│   │  │ manifests│ │Certs  │ │        │ │Maps    │              │  │
│   │  └────────┘ └────────┘ └────────┘ └────────┘              │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                              │                                       │
│   ┌──────────────────────────────────────────────────────────────┐  │
│   │                     镜像层备份                                 │  │
│   │  ┌────────────────────────────────────────────────────┐     │  │
│   │  │ Registry Mirror (阿里云/华为云) + 本地离线镜像仓库   │     │  │
│   │  └────────────────────────────────────────────────────┘     │  │
│   └──────────────────────────────────────────────────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 5.2 各板块备份方案

#### 5.2.1 规划板块 (Planner) 备份

| 备份类型 | 频率 | 保留周期 | 存储位置 | RPO |
|----------|------|----------|----------|-----|
| 执行计划快照 | 每小时 | 7天 | PostgreSQL | 1小时 |
| DAG状态 | 实时 | 与任务共存 | PostgreSQL | 实时 |
| 配置备份 | 每日 | 30天 | MinIO | 24小时 |
| 全量备份 | 每周 | 12周 | 异地对象存储 | 1周 |

```bash
# Planner 状态备份脚本
#!/bin/bash
BACKUP_DIR="/backups/planner"
DATE=$(date +%Y%m%d_%H%M%S)
PG_CONN="postgresql://planner:xxx@postgres:5432/refinery"

echo "=== Planner 状态备份开始 ==="

# 备份执行计划
echo "[1/3] 备份执行计划..."
pg_dump -h postgres -U planner -d refinery --table=plans \
    --format=custom -f $BACKUP_DIR/plans_$DATE.dump

# 备份DAG定义
echo "[2/3] 备份DAG定义..."
pg_dump -h postgres -U planner -d refinery --table=dag_nodes \
    --format=custom -f $BACKUP_DIR/dag_$DATE.dump

# 备份配置
echo "[3/3] 备份配置..."
kubectl get configmap planner-config -n refinery-production -o yaml \
    > $BACKUP_DIR/planner-config_$DATE.yaml

# 上传至MinIO
mc cp $BACKUP_DIR/plans_$DATE.dump minio/refinery-backups/planner/
mc cp $BACKUP_DIR/dag_$DATE.dump minio/refinery-backups/planner/
mc cp $BACKUP_DIR/planner-config_$DATE.yaml minio/refinery-backups/planner/

echo "备份完成: $DATE"
```

#### 5.2.2 执行板块 (Executor) 备份

| 备份类型 | 频率 | 保留周期 | 存储位置 | RPO |
|----------|------|----------|----------|-----|
| 任务执行日志 | 实时 | 7天 | MongoDB | 实时 |
| 任务状态快照 | 每5分钟 | 3天 | Redis | 5分钟 |
| Worker状态 | 每分钟 | 1天 | Redis | 1分钟 |
| 补偿事务日志 | 实时 | 30天 | PostgreSQL | 实时 |

```bash
# Executor 任务日志备份
#!/bin/bash
DATE=$(date +%Y%m%d)
MONGODB="mongodb://mongo:27017"

echo "=== Executor 日志备份 ==="

# 导出近7天任务日志
mongodump --uri="$MONGODB" --collection=task_logs \
    --query="{timestamp: {\$gte: new Date((Date.now() - 7*24*60*60*1000))}}" \
    --out=/backups/executor/logs_$DATE

# 压缩并上传
tar -czf /backups/executor/logs_$DATE.tar.gz -C /backups/executor logs_$DATE
mc cp /backups/executor/logs_$DATE.tar.gz minio/refinery-backups/executor/

# 清理本地临时文件
rm -rf /backups/executor/logs_$DATE
```

#### 5.2.3 存储板块 (Storage) 备份

| 备份类型 | 频率 | 保留周期 | 存储位置 | RPO |
|----------|------|----------|----------|-----|
| PostgreSQL全量 | 每日 | 30天 | MinIO | 24小时 |
| PostgreSQL WAL | 持续归档 | 7天 | 本地+MinIO | 实时 |
| Redis RDB | 每小时 | 7天 | MinIO | 1小时 |
| Redis AOF | 实时 | 与WAL同周期 | MinIO | 实时 |
| TimescaleDB | 每小时 | 7天 | MinIO | 1小时 |
| MongoDB Oplog | 实时 | 24小时 | MinIO | 实时 |
| MinIO元数据 | 每小时 | 7天 | MinIO跨区 | 1小时 |

```bash
# PostgreSQL 备份脚本
#!/bin/bash
BACKUP_HOST="postgres"
BACKUP_DB="refinery"
RETENTION_DAYS=30

echo "=== PostgreSQL 全量备份 ==="

# 创建备份目录
mkdir -p /backups/postgres/$(date +%Y%m%d)

# 执行全量备份
pg_dump -h $BACKUP_HOST -U postgres -d $BACKUP_DB \
    --format=custom \
    --file=/backups/postgres/$(date +%Y%m%d)/full_backup.dump

# 计算checksum
sha256sum /backups/postgres/$(date +%Y%m%d)/full_backup.dump \
    > /backups/postgres/$(date +%Y%m%d)/full_backup.sha256

# 上传到MinIO
mc cp /backups/postgres/$(date +%Y%m%d)/ minio/refinery-backups/postgres/ --recursive

# 清理过期备份
mc rm --recursive --force minio/refinery-backups/postgres/ \
    --older-than ${RETENTION_DAYS}d

echo "备份完成: $(date)"
```

### 5.3 灾难恢复方案

#### 5.3.1 灾难恢复等级 (RTO/RPO目标)

| 恢复等级 | RTO | RPO | 适用场景 | 数据丢失容忍 |
|----------|-----|-----|----------|--------------|
| **DR-AA** (Active-Active) | 0秒 | 0秒 | 核心系统 | 零丢失 |
| **DR-AS** (Active-Standby) | <5分钟 | <1分钟 | 重要系统 | 分钟级丢失 |
| **DR-WR** (Warm-Restore) | <1小时 | <4小时 | 一般系统 | 小时级丢失 |
| **DR-CL** (Cold-Start) | <24小时 | <24小时 | 降级运行 | 天级丢失 |

#### 5.3.2 灾难恢复流程

```
┌─────────────────────────────────────────────────────────────────────┐
│                     灾难恢复流程 (DR Playbook)                        │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  阶段一: 灾备切换决策                                                 │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │ 1. 确认灾难等级（P0/P1）                                     │    │
│  │ 2. 评估主站点状态                                            │    │
│  │ 3. 决策是否启动灾备切换                                      │    │
│  │ 4. 通知相关干系人                                            │    │
│  └────────────────────────────────────────────────────────────┘    │
│                              │                                       │
│  阶段二: 基础设施就绪                                                 │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │ 1. 确认灾备网络连通性                                        │    │
│  │ 2. 启动灾备数据库                                            │    │
│  │ 3. 验证存储卷挂载                                            │    │
│  │ 4. 确认消息队列可用                                          │    │
│  └────────────────────────────────────────────────────────────┘    │
│                              │                                       │
│  阶段三: 数据恢复                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │ 1. 从最新备份恢复PostgreSQL                                  │    │
│  │ 2. 恢复Redis数据                                             │    │
│  │ 3. 恢复MongoDB（Point-in-time recovery）                    │    │
│  │ 4. 恢复TimescaleDB                                           │    │
│  │ 5. 验证数据完整性                                             │    │
│  └────────────────────────────────────────────────────────────┘    │
│                              │                                       │
│  阶段四: 应用启动                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │ 1. 部署Agent镜像                                            │    │
│  │ 2. 挂载配置和密钥                                            │    │
│  │ 3. 启动Coordinator                                          │    │
│  │ 4. 按依赖顺序启动各板块Agent                                  │    │
│  │ 5. 验证健康检查                                              │    │
│  └────────────────────────────────────────────────────────────┘    │
│                              │                                       │
│  阶段五: 业务验证                                                    │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │ 1. 发送测试任务                                              │    │
│  │ 2. 验证端到端流程                                            │    │
│  │ 3. 检查监控指标                                              │    │
│  │ 4. 通知业务方验收                                            │    │
│  └────────────────────────────────────────────────────────────┘    │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

#### 5.3.3 数据库灾难恢复脚本

```bash
#!/bin/bash
# PostgreSQL PITR 恢复脚本
# 使用方法: ./pitr_recovery.sh <target_time>

set -e

TARGET_TIME=${1:-"now"}
BACKUP_BUCKET="s3://refinery-backups/postgres"
PG_CONTAINER="postgres-recovery"

echo "=== PostgreSQL 灾难恢复开始 ==="
echo "目标恢复时间: $TARGET_TIME"

# 1. 停止PostgreSQL服务
echo "[1/6] 停止PostgreSQL服务..."
kubectl scale deployment storage-postgres -n refinery-infra --replicas=0

# 2. 清理旧数据目录
echo "[2/6] 清理旧数据..."
rm -rf /data/postgres/*

# 3. 下载基础备份
echo "[3/6] 下载基础备份..."
LATEST_BACKUP=$(mc ls $BACKUP_BUCKET --json | jq -r '.[-1].key')
mc cp $BACKUP_BUCKET/$LATEST_BACKUP /tmp/base_backup.tar.gz
tar -xzf /tmp/base_backup.tar.gz -C /data/postgres/

# 4. 配置恢复模式
echo "[4/6] 配置恢复参数..."
cat > /data/postgres/postgresql.conf << EOF
restore_command = 'mc cp $BACKUP_BUCKET/wal/%f %p'
recovery_target_time = '$TARGET_TIME'
recovery_target_action = 'promote'
EOF

# 5. 启动PostgreSQL恢复
echo "[5/6] 启动PostgreSQL恢复..."
kubectl scale deployment storage-postgres -n refinery-infra --replicas=1
kubectl exec -n refinery-infra deploy/storage-postgres -- \
    pg_ctl start -D /var/lib/postgresql/data

# 6. 验证恢复状态
echo "[6/6] 验证恢复状态..."
kubectl exec -n refinery-infra deploy/storage-postgres -- \
    psql -U postgres -c "SELECT pg_is_in_recovery();"

echo "=== 恢复完成，请检查数据完整性 ==="
```

#### 5.3.4 Agent状态恢复

```bash
#!/bin/bash
# Agent 状态恢复脚本
NAMESPACE="refinery-production"

echo "=== Agent 状态恢复开始 ==="

# 1. 恢复Planner状态
echo "[1/4] 恢复Planner状态..."
PLANNER_SNAPSHOT=$(mc ls minio/refinery-backups/planner/ --json | jq -r '.[-1].key')
mc cp minio/refinery-backups/planner/$PLANNER_SNAPSHOT /tmp/planner_state.dump
kubectl exec -n $NAMESPACE deploy/planner-agent -- \
    python -c "import恢复快照('/tmp/planner_state.dump')"

# 2. 恢复Executor任务队列
echo "[2/4] 恢复Executor任务队列..."
EXECUTOR_QUEUE=$(mc ls minio/refinery-backups/executor/ --json | jq -r '.[-1].key')
mc cp minio/refinery-backups/executor/$EXECUTOR_QUEUE /tmp/executor_queue.json
kubectl exec -n $NAMESPACE deploy/executor-agent -- \
    redis-cli -x RPUSH executor:pending:recovery < /tmp/executor_queue.json

# 3. 重新注册服务发现
echo "[3/4] 重新注册服务发现..."
for agent in planner executor reviewer risk storage coordinator; do
    kubectl exec -n $NAMESPACE deploy/${agent}-agent -- \
        python -c "from registry import ServiceRegistry; ServiceRegistry().register()"
done

# 4. 验证恢复状态
echo "[4/4] 验证恢复状态..."
kubectl get pods -n $NAMESPACE -l tier=agent -o wide

echo "=== Agent 状态恢复完成 ==="
```

### 5.4 演练计划

| 演练类型 | 频率 | 时长 | 参与人员 | 验证指标 |
|----------|------|------|----------|----------|
| 备份恢复演练 | 每月 | 2小时 | 运维团队 | 数据完整性 |
| 故障转移演练 | 每季度 | 4小时 | 运维+开发 | RTO |
| 灾备切换演练 | 每半年 | 8小时 | 全员 | RPO |
| 压力测试 | 每季度 | 4小时 | 运维+测试 | 性能基线 |

```yaml
# 演练Checklist模板
disaster_recovery_drill:
  - name: "备份恢复演练"
    steps:
      - "验证最新备份存在且可下载"
      - "执行恢复到测试环境"
      - "验证数据完整性 (checksum比对)"
      - "验证应用启动正常"
      - "记录恢复耗时"
      - "生成演练报告"
    pass_criteria:
      - "备份大小 > 0"
      - "恢复耗时 < 2小时"
      - "数据完整性检查通过"
```

---

## 六、附录

### 6.1 关键技术栈

| 类别 | 技术 | 版本 | 用途 |
|------|------|------|------|
| 容器运行时 | Docker | 24.x | Agent容器化 |
| 容器编排 | K3s | 1.28+ | 集群管理 |
| 服务网格 | Istio | 1.19+ | 流量管理 |
| 消息中间件 | RabbitMQ | 3.12+ | Agent通信 |
| 缓存 | Redis Cluster | 7.2+ | 状态缓存 |
| 时序数据库 | TimescaleDB | 2.12+ | 工况存储 |
| 关系数据库 | PostgreSQL | 15+ | 任务存储 |
| 文档数据库 | MongoDB | 6+ | 日志存储 |
| 对象存储 | MinIO | RELEASE.2024+ | 备份存储 |
| 监控 | Prometheus + Grafana | 2.x / 10.x | 可观测性 |
| 告警 | AlertManager | 0.26+ | 告警通知 |
| 日志 | Loki + Promtail | 2.9+ | 日志收集 |
| 服务发现 | Consul | 1.17+ | 服务注册 |

### 6.2 联系方式

| 角色 | 职责 | 联系方式 |
|------|------|----------|
| 运维值班 | 7x24轮值 | oncall@refinery.shangshu.io |
| 架构负责人 | 系统架构 | architect@refinery.shangshu.io |
| 开发负责人 | Agent开发 | dev-lead@refinery.shangshu.io |
| 安全负责人 | 安全事件 | security@refinery.shangshu.io |

### 6.3 文档版本

| 版本 | 日期 | 作者 | 变更说明 |
|------|------|------|----------|
| v1.0 | 2026-03-28 | 兵部 | 初始版本 |

---

*文档版本: v1.0 | 最后更新: 2026-03-28 | 编制: 兵部*

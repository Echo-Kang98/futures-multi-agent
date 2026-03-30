# 工部任务令 · 阶段1&2
任务ID: JJC-20260328-002
部门: 工部
执行阶段: 阶段1 + 阶段2

## 任务概要
基于 refinery_demo 架构开发数字炼厂五大板块业务Agent Python模块，并完成与三省六部工作流集成。

## 五大板块Agent
1. **期货研究Agent**（外盘期货分析，交易信号生成）
2. **头寸管理Agent**（敞口扫描，风险预警）
3. **期现结合Agent**（现货-期货匹配，套利监控）
4. **加工+采购Agent**（FCC装置优化、原油报价评估）
5. **销售Agent**（成品报价策略，库存管理）

## 执行要求

### 阶段1：开发5个业务Agent Python模块
基于 /root/edict/examples/refinery_demo/index.html 的架构，开发5个独立的Agent模块：
- 每个Agent为独立Python类/模块
- 统一消息协议（JSON格式）
- 支持Task/RESULT/EVENT/ERROR/HEARTBEAT消息类型
- 纳入多Agent协作协议（期货信号→头寸管理→加工优化联动机制）

### 阶段2：Agent与三省六部工作流集成
- 与现有ARCHITECTURE.md中的协调Agent(Coordinator)对接
- 实现消息队列通信（RabbitMQ/Redis Streams）
- 支持状态机流转：INIT→PLANNING→EXECUTING→REVIEWING→COMPLETED

### 纳入改进建议
1. 补充多Agent协作协议（期货信号→头寸管理→加工优化联动机制）
2. 每阶段设置检查点，明确失败回退策略

## 参考资源
- Demo: /root/edict/examples/refinery_demo/index.html
- 架构: /root/.openclaw/workspace-shangshu/output/gongbu/ARCHITECTURE.md

## 输出
- 代码文件：/root/.openclaw/workspace-shangshu/output/six_departments/gongbu/agents/
- 协作协议文档：/root/.openclaw/workspace-shangshu/output/six_departments/gongbu/COLLABORATION_PROTOCOL.md

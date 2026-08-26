# Legacy Reuse Map

旧采购代码暂时保留为实现参考。ConstructionPolice 新主链路不导入这些模块；后续只有在相应阶段开始时，才按新领域模型迁移通用模式。

| 旧实现 | 具体路径 | 当前价值 | 后续用途 |
| --- | --- | --- | --- |
| Model Runner | `agent_app/models/runner.py`, `agent_app/models/runtime.py`, `agent_app/models/registry.py` | 结构化输出、重试、模型注册与运行状态 | 模型基础设施 |
| RAG Retriever | `agent_app/rag/retriever.py`, `agent_app/rag/reranker.py`, `agent_app/rag/query_policy.py` | Dense、Sparse、RRF、重排及检索策略 | Rule Retriever |
| Qdrant Provider | `agent_app/rag/qdrant.py`, `agent_app/rag/providers.py` | 向量库连接和 provider 抽象 | 规范检索 |
| LangGraph Graph | `agent_app/graph/service.py`, `agent_app/graph/router.py`, `agent_app/graph/schemas.py` | 状态图、路由和节点组织模式 | CAD Audit Graph |
| Planner / Executor | `agent_app/analysis/planner.py`, `agent_app/analysis/executor.py`, `agent_app/analysis/schemas.py` | 结构化计划、受控执行和工具调用循环 | CAD Agent |
| Review Policy / Reviewer | `agent_app/review_policy.py`, `agent_app/investigation/reviewer.py` | 确定性约束与证据复核思路 | CAD Reviewer |
| Evaluation Runner | `agent_app/evaluation/runner.py`, `agent_app/evaluation/aggregate.py`, `agent_app/evaluation/schemas.py` | 数据集执行、结果聚合和评测结构 | CAD Evaluation |
| Trace / Observability | `agent_app/observability/execution.py`, `agent_app/observability/schemas.py` | 执行事件与耗时记录模式 | CAD Trace |
| 通用 Web 基础设施 | `app/core/config.py`, `app/core/logging.py`, `app/core/middleware.py`, `app/core/exceptions.py` | 配置、日志、请求 ID 和异常处理模式 | 已在本阶段改写到 `construction_police/core/` |

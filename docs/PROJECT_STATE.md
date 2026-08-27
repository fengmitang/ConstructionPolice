# ConstructionPolice Current State

## 1. 当前目标

ConstructionPolice MVP 面向施工平面图：从图纸识别得到标准 `SceneContext`，按 `DrawingStage` 确定 Required Rule Bundle，由统一 AuditAgent 针对每条实际需要审查的自然语言 Rule 动态规划并调用确定性 Tool 取证，再由 Deterministic Judge、Scorer、Audit Trace 和 Report 形成可追溯审查结果。

正式目标主链路：

```text
Image
→ CV
→ SceneContext
→ Semantic Alignment
→ RuleScopeSelector
→ Required Rule Bundle
→ Applicability / Dependency Check
→ AuditAgent
→ Deterministic Tools
→ Evidence
→ Deterministic Judge
→ Scorer
→ Audit Trace
→ Report
```

## 2. 已完成阶段

- **Task 0：独立应用基线。** 建立 `construction_police/` 正式主包、FastAPI 入口、配置、结构化日志、Trace ID、统一异常处理和 `/health`。
- **Task 1：核心领域契约。** 建立 Drawing、Scene、规范文档、Rule/RuleSet、DomainTerm/SemanticMapping、审查任务与运行、AuditPlan、Evidence、RuleResult、AuditState 等 MVP Schema。
- **Task 2：CV Client。** 支持配置化 CAD Parser URL/timeout、multipart 图片上传、响应解析及连接、超时、响应异常边界。
- **Task 3：Scene Adapter。** 将 CV detection 转为稳定 `SceneContext`，生成图元 ID，保留原始标签与必要属性，并校验 bbox 和响应。
- **Task 3.1：CV 契约与施工阶段。** `class_counts` 按真实 category → `{count, items}` 解析；加入五种 `DrawingStage`，由调用方显式提供。
- **Task 4：DomainTerm 与 Semantic Alignment。** 建立 20 个首批术语及 exact、CV label、alias、embedding、LLM、unresolved 对齐链路，并将稳定 `canonical_id` 写入场景图元。
- **Task 5：真实 Rule 数据。** 从真实规范整理 12 条原子 Rule，建立可校验、可加载的 MVP RuleSet。
- **Task 6：Rule Scope 与 Hybrid Rule Retrieval。** 建立确定性 `RuleScopeSelector`，以及 Qdrant Dense、中文 BM25、RRF、可替换 Reranker 与 Mandatory Rule Injection；必审范围不由语义检索 top-k 决定。
- **Task 7：当前确定性审查能力。** 建立按 canonical class 查找元素、统计数量和判断存在性的确定性能力。
- **Task 8：Audit Workflow。** 使用 LangGraph 串联确定性 Rule Scope、逐规则遍历和 AuditState 聚合。
- **Task 8.1：Audit Architecture Realignment。** Rule 正式契约移除执行预分类和人工执行规格；12 条 Rule 数据同步迁移；AuditWorkflow 统一为 `select_scope → select_rule → advance`，所有 Required Rules 按顺序经过同一路径；exists/count 能力保留为与 Rule 无关的确定性辅助函数。
- **Task 9：Unified Audit Tools。** 建立统一 `ToolResult`、Tool 协议和 `ToolRegistry`，支持注册、查找、可序列化 Tool specs、Pydantic 参数校验和统一调用；默认注册 `find_elements`、`count_elements`、`element_exists` 三个 Scene Tool，并复用 Task 8.1 的底层确定性函数。Scene Tool 参数使用现有 DomainTermCatalog 校验 canonical ID；find 默认只返回命中数量和图元 ID，不展开完整 SceneElement。

## 3. 当前代码状态

当前分支 `feature/task-9-unified-audit-tools` 已完成 Task 9。现有最小工作流保持为：

```text
SceneContext
→ RuleScopeSelector
→ Required Rule Bundle
→ select Rule
→ advance
→ next Rule / end
→ AuditState
```

工作流当前只完成 Required Rules 的统一遍历，不执行规则审查，也不生成 Evidence 或 RuleResult。统一 Tool 层已独立可用，尚未接入 AuditWorkflow；Task 10 将在该路径上实现 AuditAgent 与动态 Tool Calling 循环。

## 4. 已确认的正式架构决策

- Rule 保留自然语言规范语义作为主要审查契约。
- Rule 不预先划分不同审查执行路径；领域元数据用于检索、校验、调试和上下文裁剪，不替代自然语言理解。
- `DrawingStage` 固定支持 `FOUNDATION`、`MAIN_STRUCTURE`、`DECORATION`、`TEMP_WATER`、`TEMP_ELECTRIC`；MVP 不自动识别阶段。
- `SceneContext.stage` 必填；`Rule.applicable_stages` 确定当前阶段范围。
- `raw_label` 始终保留；`SceneElement.canonical_class` 使用 DomainTerm 的稳定 `canonical_id`，不能可靠对齐时保持 unresolved。
- Semantic Alignment 只处理概念对应，不承担 Rule 判断、空间关系判断或审查范围选择。
- `RuleScopeSelector` 根据确定性范围逻辑产生当前阶段完整 Required Rule Bundle，不读取场景图元、不做 top-k，也不依赖 embedding、BM25 或 LLM。
- Required Rule Bundle 内执行 Applicability / Dependency Check，区分当前规则是否适用、前置对象或条件是否成立，避免派生规则重复扣分。
- AuditAgent 针对每条实际需要审查的 Rule，根据 Rule 自然语言、相关 `SceneContext`、Semantic Alignment、Scene capabilities 和可用 Tool schema 动态生成 AuditPlan 并调用 Tool。
- 每条 Rule 使用隔离的短期 Agent 上下文；不建立长期对话 Memory，不把完整历史 Trace 反复输入模型。
- Tool 只负责确定性事实计算和数据查询，包括元素查找、数量、距离、区域、覆盖、连接等，不产生最终状态或扣分。
- `ToolResult` 只表达客观工具结果，包含 success、value、命中图元、原始值、缺失能力和错误，不包含 Rule 判定或扣分。
- Tool 通过稳定 name、description、Pydantic input schema 和 invoke 契约提供能力；`ToolRegistry` 统一管理注册、发现、参数校验和调用。
- Registry 的重复注册、未知 Tool 和非法参数使用同一 Tool Registry 异常族；Tool 实际执行失败返回结构化失败 `ToolResult`。
- Scene Tool 的合法 canonical ID 无匹配是正常的 0/false 事实；未知 canonical ID 在参数校验阶段拒绝，不伪装成场景无匹配。
- Evidence 是结构化、可复核的 Tool Observation，不能由 LLM 自由编造。
- 缺少 scale、polygon、topology、作业半径或其他必要能力时不推测，进入 `NEED_REVIEW` 或相应不可审状态。
- Deterministic Judge 根据 Rule、Applicability / Dependency、AuditPlan、Evidence、能力缺失和执行错误产生最终结果。
- 对外明确区分 `PASS / FAIL / NEED_REVIEW / ERROR`；设计内部保留 `NOT_APPLICABLE / BLOCKED` 等语义，具体对外映射在实现阶段确定。
- Scorer 只根据 Judge 结果与 `Rule.score` 确定性计分；仅确认的 `FAIL` 扣分，`NEED_REVIEW` 和 `ERROR` 不自动作为违规扣分。
- Audit Trace 是正式核心数据，结构化记录 Rule、Applicability / Dependency、AuditPlan、Tool Calls、Evidence、Judge Result、Score Result 和错误信息。
- Raw Audit Trace 持久保存或结构化保留；报告从结构化结果和 Trace 后处理生成，LLM Summary 不是判定依据。
- Hybrid Retrieval 不决定 Required Rule Bundle；其主要职责是后续大规模规范的 supplemental rule discovery 和 AuditAgent 所需规范上下文检索。
- supplemental retrieval 先按 `DrawingStage` 等确定性元数据过滤；`mandatory` 不定义基础 audit scope。
- 所有下游审查能力只依赖标准化 `SceneContext`，不重新耦合原始 CV 返回格式。
- 外部 CV、Embedding、Reranker 或 LLM 离线不阻塞可由 fixture、Oracle Scene 或测试替身完成的开发和验证。

## 5. 继续保留的现有能力

- CV Client 与异常边界。
- Scene Adapter 和稳定 `SceneContext`。
- `DrawingStage`。
- DomainTerm、Semantic Alignment 和 unresolved 语义。
- RuleSet、12 条真实规范 Rule 的文本、score、source、version、stage、entities 等有效数据。
- `RuleScopeSelector` 和完整 Required Rule Bundle 语义。
- Hybrid Retrieval 基础设施：Qdrant、BM25、RRF、Reranker、Mandatory Rule Injection 及 provider 降级边界。
- Docker、Docker Compose、FastAPI 基线和 Qdrant 服务。
- AuditPlan、Evidence、RuleResult、AuditState 等领域模型中仍适合目标架构的部分。
- 统一 Tool 层，以及当前 find / count / exists 的确定性元素查找、计数和存在性判断能力。
- 现有测试、fixture 与可注入 provider/client double 中仍符合新职责边界的部分。

以上能力在后续任务中按目标契约迁移或复用，不作为独立快速路径保留。

## 6. 当前数据资产

- 真实规范原文：`knowledge/source/rules.txt`。
- 首批 20 个 DomainTerm：`data/terms/domain_terms.yaml`，覆盖塔吊、大门/出入口、施工道路、钢筋加工场、办公用房、卫生间、用地红线、装配式堆场、主楼、洗车池、垂直运输设备等概念。
- MVP RuleSet：`data/rules/mvp_rules.yaml`，包含 12 条来源可追踪的原子 Rule；规范原文未提供正式版本号，规则使用源文件 SHA-256 标识当前快照。
- RuleSet 加载入口：`construction_police.rules.load_rule_set`，当前同时校验 Rule Schema、rule_id 唯一性和实体 canonical_id 存在性。
- 必审范围入口：`construction_police.rules.RuleScopeSelector`，输出当前阶段完整 Required Rule Bundle。
- 当前确定性辅助入口：`construction_police.audit.find_elements`、`count_elements`、`element_exists`；只读取 `SceneContext`，不依赖 Rule 执行契约。
- 统一 Tool 入口：`construction_police.tools.ToolRegistry` 与 `build_default_tool_registry`；默认 Tool 为 `find_elements`、`count_elements`、`element_exists`。
- 当前工作流入口：`construction_police.workflow.AuditWorkflow`，按 RuleSet 顺序遍历当前阶段全部 Required Rules，只记录 scope selection 和 rule selection 事件。
- Rule Retrieval 入口：`construction_police.retrieval.HybridRuleRetriever`，结果保留 dense/sparse rank 与 score、RRF score、可选 rerank score 和 mandatory 注入标记。
- Docker Compose 提供独立 Qdrant 服务和持久化 volume；Python Dense provider 与 Qdrant backend 解耦，测试可注入确定性 provider/client double。
- CV fixture：`tests/fixtures/cv/yyh_yolo_detection_response.json`；符合已确认字段层级及 `class_counts` 契约，但目前是构造的 cache-compatible fixture，并非上游缓存原始样本。
- Oracle Scene 数据和 Eval/RAG benchmark 尚未建立；仓库中的采购业务旧数据不属于当前项目资产。
- 当前 12 条 MVP Rule 都是明确阶段评分项，不能用于证明 supplemental Hybrid Retrieval 的召回效果；后续 Retrieval Evaluation 需要独立候选集与相关性标注。

## 7. 当前开发位置

Task 0–Task 9 已完成。下一阶段是 **Task 10：AuditAgent + Dynamic Audit Loop**。尚未实现 AuditAgent 动态审查循环、Applicability / Dependency、Deterministic Judge、Scorer、正式 Audit Trace 或 Report。

## 8. 后续开发顺序

```text
Task 10   AuditAgent + Dynamic Audit Loop
Task 11   Applicability / Dependency + Deterministic Judge
Task 12   Audit Trace
Task 13   Scorer + Report
Task 14   E2E Evaluation
```

阶段边界：

- Task 10 建立单一 AuditAgent 的计划—调用—观察循环和 Rule 级上下文隔离。
- Task 11 加入适用性、依赖阻断、确定性判定及重复扣分防护。
- Task 12 将 Raw Audit Trace 作为正式数据结构化保留。
- Task 13 完成确定性计分与结构化报告后处理。
- Task 14 接通全链路并建立 Oracle Scene、状态、错误、Trace 和 supplemental retrieval 评测。

## 9. 外部依赖状态

- 实验室 CAD Parser `http://10.201.140.243:8080/api/detection/detect` 当前不可稳定访问，最近容器内验证为连接被拒绝。
- `yyh_yolo` GitHub 源码及 `backend/cache` 曾因网络问题无法取得；恢复可访问后，应以代表性真实缓存核验或替换现有 CV fixture，重点确认 bbox 与 color 编码。
- Embedding、Reranker 与 LLM 均为可选外部能力；不可用时可运行确定性路径和测试替身，但完整 AuditAgent E2E 需要后续确定正式模型服务。

## 10. 相关文档

- 开发基线：`docs/CAD-Police_MVP_V0.1_开发实施基线_精简版.md`
- 未决事项：`docs/OPEN_QUESTIONS.md`
- 旧实现参考：`docs/LEGACY_REUSE_MAP.md`
- 长期开发规则：`AGENTS.md`

# ConstructionPolice Current State

## 1. 当前目标

ConstructionPolice MVP 面向施工平面图：从图纸识别得到标准场景，检索并执行真实规范规则，以确定性证据、判定和计分输出可追溯的 `PASS / FAIL / NEED_REVIEW / ERROR` 审查报告。

## 2. 已完成阶段

- **Task 0：独立应用基线。** 建立 `construction_police/` 正式主包、FastAPI 入口、配置、结构化日志、Trace ID、统一异常处理和 `/health`。
- **Task 1：核心领域契约。** 建立 Drawing、Scene、规范文档、Rule/RuleSet、DomainTerm/SemanticMapping、审查任务与运行、AuditPlan、Evidence、RuleResult、AuditState 等 MVP Schema。
- **Task 2：CV Client。** 支持配置化 CAD Parser URL/timeout、multipart 图片上传、响应解析及连接、超时、响应异常边界。
- **Task 3：Scene Adapter。** 将 CV detection 转为稳定 `SceneContext`，生成图元 ID，保留原始标签与必要属性，并校验 bbox 和响应。
- **Task 3.1：CV 契约与施工阶段。** `class_counts` 按真实 category → `{count, items}` 解析；加入五种 `DrawingStage`，由调用方显式提供。
- **Task 4：DomainTerm 与 Semantic Alignment。** 建立 20 个首批术语及 exact、CV label、alias、embedding、LLM、unresolved 对齐链路，并将稳定 `canonical_id` 写入场景图元。
- **Task 5：真实 Rule 数据。** 从真实规范整理 12 条原子 Rule，建立可校验、可加载的 MVP RuleSet；SIMPLE Rule 当前仅使用最小 `exists`、`count` verification spec，能力不足的空间关系保持 COMPLEX。
- **Task 6：Rule Scope 与 Hybrid Rule Retrieval。** 建立确定性 RuleScopeSelector，以及 Qdrant Dense、中文 BM25、RRF、可替换 Reranker 与 Mandatory Rule Injection；必审范围不由语义检索 top-k 决定。
- **Task 7：Deterministic Audit Tools。** 建立由 verification spec 驱动的统一确定性执行器，支持按 canonical class 执行 `exists` 与 `count + minimum`，输出包含观察数量、验证条件、命中图元和可验证性的 Evidence。
- **Task 8：Audit Workflow / Router。** 使用 LangGraph 串联确定性 Rule Scope、逐规则 mode 路由和 AuditState 聚合；SIMPLE Rule 进入确定性执行器，COMPLEX Rule 进入 pending 路径等待后续 Planner 接入。

## 3. 当前稳定架构

```text
Image
→ CV
→ SceneContext
→ Semantic Alignment
→ RuleScopeSelector
→ Required Rule Bundle
→ Audit Workflow / Rule Mode Router
  ├─ SIMPLE → Deterministic Audit Tools → Evidence
  └─ COMPLEX → Pending Complex Audit
→ AuditState
```

Hybrid Retrieval 作为扩展检索基础设施保留，不参与当前 Required Rule Bundle 的完整性判定；后续主要用于大规模规范中的 supplemental rule discovery，以及 Complex Rule 的规范知识补充与 RAG context retrieval。

FastAPI 独立主链路当前提供 `/health`；上传审查 API、Rule 检索和审查执行尚未接入。原始 CV 契约止于 CV 接入/适配边界，下游只使用 `SceneContext`。

## 4. 已确认的重要领域决策

- `DrawingStage` 固定支持 `FOUNDATION`、`MAIN_STRUCTURE`、`DECORATION`、`TEMP_WATER`、`TEMP_ELECTRIC`；MVP 不自动识别阶段。
- `SceneContext.stage` 必填；`Rule.applicable_stages` 至少包含一个阶段且不得重复。
- `raw_label` 始终保留；`SceneElement.canonical_class` 使用 DomainTerm 的稳定 `canonical_id`，不能可靠对齐时保持 unresolved，不扩造 taxonomy。
- Semantic Alignment 只判断不同表达是否属于同一标准概念，不承担规则判断、空间关系判断或审查逻辑。
- Rule 数据必须通过 Pydantic Schema 和 DomainTerm 目录交叉校验；SIMPLE Rule 必须提供受支持的 `verification_spec`，COMPLEX Rule 不强行编译为 DSL。
- `RuleScopeSelector` 只根据 `SceneContext.stage` 与 `Rule.applicable_stages` 返回当前阶段全部适用 Rule，不读取场景图元、不做 top-k，也不依赖 embedding、BM25 或 LLM。
- Rule Retrieval 先按 `DrawingStage` 确定性过滤 supplemental 候选，再执行 Dense/BM25；RRF 默认 `k=60`，外部 Dense 或 Reranker 失败时保留可用检索路径。
- `mandatory` 不定义基础 audit scope；其职责是在 Rule 已进入当前 scope 并参与 supplemental semantic retrieval 时，保证该 Rule 不因未召回而被淘汰，且注入不重复。
- Audit Workflow 按 RuleSet 原顺序逐条处理当前阶段全部 Rule；SIMPLE 证据通过 `rule_id` 关联来源规则，COMPLEX 只进入 `pending_complex_rules`，不提前产生最终判定。
- Dense 正式 backend 使用独立 Qdrant collection `construction_police_rules`；Rule point 使用确定性 ID，payload 保留 `rule_id` 与 `applicable_stages`，索引和 upsert 可重复执行。
- 所有下游审查能力只依赖标准化 `SceneContext`；缺少 scale、polygon、topology 或作业半径等能力时显式记录，不推测。
- 最终状态由确定性 Judge 产生；仅 `FAIL` 扣分，`NEED_REVIEW` 不自动扣分，系统或 Tool 错误进入 `ERROR`。
- 外部 CV 或模型服务离线不阻塞可用 fixture、Oracle Scene 或测试替身完成的下游开发。

## 5. 当前数据资产

- 真实规范原文：`knowledge/source/rules.txt`。
- 首批 20 个 DomainTerm：`data/terms/domain_terms.yaml`，覆盖塔吊、大门/出入口、施工道路、钢筋加工场、办公用房、卫生间、用地红线、装配式堆场、主楼、洗车池、垂直运输设备等概念。
- MVP RuleSet：`data/rules/mvp_rules.yaml`，包含 12 条来源可追踪的原子 Rule，其中 7 条 SIMPLE、5 条 COMPLEX；规范原文未提供正式版本号，规则使用源文件 SHA-256 标识当前快照。
- RuleSet 加载入口：`construction_police.rules.load_rule_set`，同时校验 Rule Schema、rule_id 唯一性和实体 canonical_id 存在性。
- 必审范围入口：`construction_police.rules.RuleScopeSelector`，输出当前阶段完整 Required Rule Bundle。
- SIMPLE Rule 执行入口：`construction_police.audit.DeterministicRuleExecutor`；当前支持 `exists`、`count + minimum`，只产出事实与验证结果，不负责判定扣分或汇总计分。
- 审查编排入口：`construction_police.workflow.AuditWorkflow`；输出保留 scene、required rules、Evidence、路由 trace 与 pending complex rules 的 `AuditState`。
- Rule Retrieval 入口：`construction_police.retrieval.HybridRuleRetriever`；结果保留 dense/sparse rank 与 score、RRF score、可选 rerank score 和 mandatory 注入标记。
- Docker Compose 提供独立 Qdrant 服务和持久化 volume；Python Dense provider 与 Qdrant backend 解耦，测试可注入确定性 provider/client double。
- CV fixture：`tests/fixtures/cv/yyh_yolo_detection_response.json`；符合已确认字段层级及 `class_counts` 契约，但目前是构造的 cache-compatible fixture，并非已从上游缓存下载的原始样本。
- Oracle Scene 数据和 Eval/RAG benchmark 尚未建立；仓库中的采购业务旧数据不属于当前项目资产。
- 当前 12 条 MVP Rule 都是明确阶段评分项，不能用于证明 Hybrid Retrieval 的召回效果；后续 Retrieval Evaluation 需要包含 supplemental candidates 与相关性标注的独立 benchmark。

## 6. 当前开发位置

Task 0–Task 8 已完成。下一开发阶段是 **Task 9：Complex Audit 路径接入**；尚未实现 Planner、LLM、Judge、Scorer 或 Report。

## 7. 后续开发顺序

```text
Task 9 Complex Audit Path / Planner
```
## 8. 外部依赖状态

- 实验室 CAD Parser `http://10.201.140.243:8080/api/detection/detect` 当前不可稳定访问，最近容器内验证为连接被拒绝。
- `yyh_yolo` GitHub 源码及 `backend/cache` 曾因网络问题无法取得；恢复可访问后，应以代表性真实缓存核验或替换现有 CV fixture，重点确认 bbox 与 color 编码。
- Embedding 与 LLM 均为可选外部能力；不可用时 exact/CV label/alias 仍可运行，测试可注入替身。

## 9. 相关文档

- 开发基线：`docs/CAD-Police_MVP_V0.1_开发实施基线_精简版.md`
- 未决事项：`docs/OPEN_QUESTIONS.md`
- 旧实现参考：`docs/LEGACY_REUSE_MAP.md`
- 长期开发规则：`AGENTS.md`

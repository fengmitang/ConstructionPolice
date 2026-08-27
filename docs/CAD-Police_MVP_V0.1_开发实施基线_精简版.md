# ConstructionPolice MVP（V0.1）开发实施基线

> 用途：指导 ConstructionPolice MVP 后续开发与验收。
> 原则：横向缩规模，纵向保骨架。围绕当前真实规则和现有场景数据完成统一审查链路，不扩建通用 Agent 平台或通用工程几何平台。

---

# 1. MVP 目标

ConstructionPolice 面向施工平面图，将上游 CV 结果标准化为领域场景，按图纸阶段确定必审规则，由统一 AuditAgent 为每条实际需要审查的 Rule 动态规划并调用确定性 Tool 取证，再由确定性 Judge 和 Scorer 产生可追溯的结果与报告。

正式主链路为：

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

最终报告明确：

- 每条适用规范的审查状态；
- 违规项及确定性扣分；
- 无法可靠判断、需要人工复审的条款；
- 执行错误；
- 规范原文、证据、相关图元和判定理由；
- 内部不可适用或被前置条件阻断的审查语义及其对外映射结果。

---

# 2. MVP 范围

## 2.1 正式范围

- 图纸上传与 CV API 调用。
- Raw CV JSON 到标准 `SceneContext` 的适配。
- `DrawingStage`、DomainTerm 与 Semantic Alignment。
- 真实规范的原子 Rule、RuleSet 与确定性 RuleScopeSelector。
- Required Rule Bundle 的适用性和依赖检查。
- 统一 AuditAgent 及按 Rule 隔离的动态审查循环。
- 面向当前真实规则的最小确定性 Tool 集合。
- 结构化 AuditPlan、Tool Call、Evidence、Judge Result 和 Audit Trace。
- `PASS / FAIL / NEED_REVIEW / ERROR` 对外审查状态。
- `NOT_APPLICABLE / BLOCKED` 等内部审查语义。
- 基于 Judge 结果与 `Rule.score` 的确定性计分。
- 从结构化结果和 Trace 后处理生成 JSON 与 Markdown 报告。
- Oracle Scene、端到端审查和必要的 Retrieval Evaluation。
- Docker、Docker Compose、Qdrant 和最小 FastAPI 服务。

## 2.2 当前不做

- 前端页面、用户、权限、RBAC 和多项目管理。
- 多套 RuleSet 管理、完整规范版本系统和复杂规范冲突处理。
- PostgreSQL 持久化体系，除非后续明确需要。
- Kubernetes、生产级高并发和分布式 Agent 平台。
- 完整领域 Ontology。
- OCR、比例尺识别、CAD 原生拓扑解析本身。
- 脱离当前规则需求的通用工程几何平台。
- Supervisor、Agent Debate、多个固定角色 Agent 或长期对话 Memory。
- 大规模真实工程 benchmark。

---

# 3. 技术与运行基线

```text
Python
FastAPI
LangGraph
Pydantic
Qdrant
BM25
RRF
Reranker
LLM API
Shapely
pytest
Docker
Docker Compose
```

- FastAPI 提供图纸审查入口。
- LangGraph 编排确定性范围选择、逐 Rule 审查循环、Judge、Scorer 和 Trace 状态。
- LLM 只承担 AuditAgent 对自然语言 Rule 的计划生成与受约束 Tool Calling，不计算确定性事实、最终状态或分数。
- Qdrant、BM25、RRF 和 Reranker 支撑 Hybrid Retrieval。
- Shapely 等确定性库只在实际 Tool 需要且场景数据支持时使用。
- Docker Compose project 固定为 `construction-police`，Python 开发、运行和测试在 `backend` 服务内完成。

默认运行方式：

```bash
docker compose -p construction-police up --build
```

要求：

- API、Qdrant 和外部服务地址通过配置注入。
- 密钥不写入代码、文档、日志或版本控制。
- 容器之间通过 service name 访问。
- E2E 和 Eval 可在容器环境中运行。
- 不要求 Kubernetes 或生产级部署。

---

# 4. 核心职责边界

## 4.1 SceneContext

所有下游审查只依赖标准化 `SceneContext`，不读取原始 CV 返回格式。

```text
SceneElement
- element_id
- raw_label
- canonical_class
- confidence
- bbox
- polygon
- attributes

SceneContext
- scene_id
- drawing_id
- stage
- image_width
- image_height
- scale
- elements
- capabilities
```

`capabilities` 描述场景实际具备的数据能力，例如：

```text
has_bbox
has_polygon
has_scale
has_topology
has_working_radius
```

缺少比例尺、polygon、topology、作业半径或其他必要数据时显式记录。系统不根据图像尺寸、常识或模型猜测缺失数据。

## 4.2 Semantic Alignment

Semantic Alignment 解决 CV label、规范术语和 Tool 参数之间的概念对应问题。

```text
canonical exact / CV label / alias
→ embedding candidate
→ constrained LLM fallback
→ canonical_id / unresolved
```

- 保留 `raw_label`。
- 成功映射时写入稳定 `canonical_id`。
- 无法可靠对齐时保持 unresolved。
- LLM fallback 只能在候选标准词中选择，不自由扩造 taxonomy。
- Semantic Alignment 不决定 Rule 是否通过，也不代替 Applicability / Dependency Check。

## 4.3 Rule 与 RuleSet

Rule 的自然语言规范语义是主要审查契约。

目标 Rule 至少表达：

```text
rule_id
text
score
entities
mandatory
source
version
document_id
applicable_stages
```

- `text` 保留可追溯的自然语言规范语义，是 AuditAgent 制定审查计划和 Judge 解释判定条件的核心输入。
- Rule 不按审查难度预先拆成两条执行路径。
- Rule 的执行方式不由人工维护的操作符规格预先决定。
- `entities` 等领域元数据继续用于检索、RuleSet 校验、调试和审查上下文裁剪，但不决定执行路径，也不替代 AuditAgent 对 Rule 自然语言的理解。
- 不按 `rule_id` 编写专用审查分支。
- `score` 只供 Scorer 在 Judge 已输出最终结果后使用。

当前数据中的执行路由字段属于待迁移实现，不构成目标 Rule 契约。迁移期间必须保持现有 RuleSet 可追溯和可验证，不在文档层维护并行的两套正式架构。

## 4.4 RuleScopeSelector 与 Required Rule Bundle

`RuleScopeSelector` 使用 `DrawingStage` 等确定性范围信息，从 RuleSet 产生当前图纸的完整 Required Rule Bundle。

- 必审范围不由 semantic top-k、embedding、BM25、Reranker 或 LLM 决定。
- Scope Selector 不读取场景图元来删减阶段必审规则。
- Required Rule Bundle 保持来源顺序或稳定顺序，保证结果和 Trace 可复现。

## 4.5 Applicability / Dependency Check

Required Rule Bundle 中的每条 Rule 在进入 AuditAgent 前执行结构化检查：

- Applicability：该 Rule 在当前阶段和当前审查对象上是否适用。
- Dependency：审查该 Rule 所需的前置对象、父项或前置条件是否成立。

检查结果作为 Judge 输入和 Audit Trace 的正式组成部分。前置条件不成立时，派生规则不重复制造同源违规和重复扣分。例如，前置对象缺失已经由独立存在性 Rule 处理时，依赖该对象的覆盖、连接或距离 Rule 可进入内部 `BLOCKED`，而不是再次判为 `FAIL`。

Applicability / Dependency Check 不用场景能力缺失推断业务事实。依赖不成立、依赖数据未知和系统执行失败需要保留不同原因。

## 4.6 AuditAgent

每条确实需要执行审查的 Rule 使用同一个 AuditAgent 契约。AuditAgent 根据以下输入动态生成 AuditPlan 并调用 Tool：

- Rule 自然语言及必要的规范上下文；
- 当前 `SceneContext` 的相关切片；
- Semantic Alignment 结果；
- Scene capabilities；
- 可用 Tool schema；
- 当前 Rule 的 Applicability / Dependency 结果。

AuditAgent 的职责是：

- 将自然语言要求转为当前场景下可执行的结构化 AuditPlan；
- 选择已注册 Tool 并生成符合 schema 的参数；
- 根据 Tool Observation 判断是否仍缺少证据；
- 在有限步数内收集结构化 Evidence；
- 明确记录无法满足的能力、证据缺口和执行错误。

AuditAgent 不直接决定最终 `PASS / FAIL`，不负责数值扣分，不伪造 Tool Observation，也不在模型内部计算距离、数量、覆盖或连接关系。

## 4.7 Deterministic Tools

Tool 只负责确定性事实计算和数据查询。最小集合由当前真实 Rule 反推，例如：

```text
find_elements
count_elements
distance
check_region
check_coverage
check_connectivity
```

- Tool 从标准 `SceneContext` 读取数据。
- Tool 输入和输出使用可验证 schema。
- Tool 返回事实、命中图元、原始值、缺失能力和错误，不返回最终 Rule 状态或扣分。
- 距离需要比例尺、覆盖需要可用几何、连接需要 topology、作业范围需要可信半径；条件不足时返回缺失能力，不推测结果。
- 当前已有 `exists / count` 能力迁移或复用于统一 Tool 层，与其他 Tool 使用同一调用和 Evidence 契约。
- 只实现当前 Rule 和评测所需能力，不提前建设通用几何平台。

## 4.8 Evidence

Evidence 是 Tool Observation 的结构化、可复核表达，不是 LLM 自由生成的说明文字。

```text
Evidence
- rule_id
- tool
- args
- value
- element_ids
- raw_values
- verifiability
- missing_capabilities
- error
```

Evidence 必须能够追溯到具体 Rule、Tool Call 和相关 `element_id`。同一 Rule 的多次 Tool Call 分别保留，不用最终摘要覆盖原始事实。

## 4.9 Deterministic Judge

Judge 根据 Rule、Applicability / Dependency 结果、AuditPlan、Evidence、能力缺失和执行错误，统一产生结构化 Judge Result。

Judge 使用确定性、可测试的优先级与比较逻辑：

```text
不适用于当前对象或阶段
→ NOT_APPLICABLE（内部语义）

前置对象或前置条件不成立
→ BLOCKED（内部语义）

系统或 Tool 执行错误
→ ERROR

必要能力或关键证据缺失
→ NEED_REVIEW 或对应不可审内部语义

证据完整且满足 Rule
→ PASS

证据完整且不满足 Rule
→ FAIL
```

- `PASS / FAIL / NEED_REVIEW / ERROR` 保持明确区分。
- `NOT_APPLICABLE / BLOCKED` 等内部语义不与 `PASS` 混同。
- 内部状态到对外报告状态的具体映射在实现阶段通过显式契约确定。
- 只有证据充分时才能输出 `PASS` 或 `FAIL`。
- Judge 不依赖 LLM 自由裁决，不从 AuditAgent 的自然语言结论直接生成状态。

## 4.10 Scorer

Scorer 只读取 Judge 的最终结果和 `Rule.score`：

- `FAIL` 按 Rule.score 确定性扣分。
- `PASS` 不扣分。
- `NEED_REVIEW` 和 `ERROR` 不自动当作违规扣分。
- `NOT_APPLICABLE / BLOCKED` 的计分行为随其确定的对外映射显式处理，默认不制造重复扣分。
- LLM 不参与数值计算。

## 4.11 Audit Trace

Audit Trace 是正式核心数据，不是可选调试日志。至少记录：

```text
run / scene identity
Required Rule Bundle
Semantic Alignment
Rule
Applicability / Dependency Result
AuditPlan
Tool Calls
Tool Observations
Evidence
Judge Result
Score Result
latency / errors
```

- Raw Audit Trace 持久保存或以可持久化的结构化形式完整保留。
- 每条 Rule 使用隔离的短期 Agent 上下文，不建立跨 Rule 或跨审查运行的长期对话 Memory。
- AuditAgent 只获取当前 Rule 所需的 Rule、规范片段、场景切片、对齐信息、能力信息、Tool schema 和本规则已有 Observation。
- 完整历史 Trace 不反复塞回模型；Trace 由工作流和存储层累积。
- Trace 中的原始 Tool Call 与 Evidence 不被报告摘要替代。

## 4.12 Report

报告从结构化 Rule Result、Judge Result、Score Result 和 Audit Trace 后处理生成。

```text
report.json
report.md
```

至少包含：

- 图纸、审查运行和 RuleSet 标识；
- 总分及计分说明；
- 每条规则的原文、状态、原因、扣分、Evidence 和相关图元；
- 违规项、人工复审项、错误项和内部不可审项汇总；
- 可定位到 Audit Trace 的引用。

LLM Summary 可以作为面向用户的辅助表达，但不是判定、计分或事实证据的来源。

---

# 5. Hybrid Retrieval 的正式职责

Hybrid Retrieval 包含 Qdrant Dense、中文 BM25、RRF、可替换 Reranker 和必要的 mandatory injection 能力。

```text
stage-filtered supplemental candidates
        ↓
Dense Retrieval ─┐
                 ├─ RRF
BM25 Retrieval ──┘
        ↓
Reranker
        ↓
Supplemental Rule Discovery / Rule Context
```

职责边界：

- `RuleScopeSelector` 产生当前阶段的 Required Rule Bundle。
- Hybrid Retrieval 不决定当前图纸必须审哪些 Rule，也不允许 top-k 截断必审范围。
- Retrieval 主要用于规范规模扩大后的 supplemental rule discovery，以及 AuditAgent 审查当前 Rule 时检索必要规范上下文。
- Supplemental candidate 必须先经过适用阶段等确定性元数据过滤，再进行语义检索。
- supplemental rule 进入正式审查前仍需显式纳入审查范围，并执行 Applicability / Dependency Check。
- `mandatory` 不能替代基础 audit scope；它只在相应检索流程中防止已在候选范围内的关键 Rule 被召回排序淘汰。
- 外部 Dense 或 Reranker 不可用时保留可用路径，并记录降级状态。

---

# 6. 统一审查工作流

MVP 可串行处理 Rule，保证状态与 Trace 简单、稳定、可测试。

```text
START
  ↓
prepare_scene
  ↓
semantic_alignment
  ↓
select_required_rule_bundle
  ↓
for each Rule
  ↓
applicability_dependency_check
  ├─ 无需执行 → Judge internal status
  └─ 需要执行
         ↓
      AuditAgent plan / act loop
         ↓
      Deterministic Tool
         ↓
      Evidence
         ↓
      Deterministic Judge
  ↓
Scorer
  ↓
append Audit Trace
  ↓
Report
  ↓
END
```

AuditAgent 的动态循环：

```text
Rule + scoped context + capabilities + Tool schemas
  ↓
AuditPlan
  ↓
schema-valid Tool Call
  ↓
Tool Observation / Evidence
  ↓
证据是否完整？
  ├─ 否且仍可执行 → 下一 Tool Call
  └─ 是、缺能力、出错或达到步数上限 → 交给 Judge
```

要求：

- 每条 Rule 有有限的最大 Tool steps 和超时。
- Tool 参数必须通过 schema 校验。
- 未注册 Tool、非法参数、Tool error 和模型输出错误分别记录。
- 达到步数上限但关键证据仍不足时，不猜测结论，交给 Judge 产生 `NEED_REVIEW` 或相应不可审状态。
- 后续如按 Rule 并行，只改变调度方式，不改变 Rule、Tool、Evidence、Judge 或 Trace 契约。

---

# 7. 核心数据结构目标

现有领域模型中可继续使用的字段应渐进迁移，不为文档目标一次性重建所有 Schema。

## 7.1 AuditPlan

```text
AuditPlan
- rule_id
- predicate
- involved_entities
- required_evidence
- tool_steps
- verifiability
- missing_capabilities
- reason
```

AuditPlan 是 AuditAgent 的结构化计划，不是最终判定。

## 7.2 Applicability / Dependency Result

```text
ApplicabilityResult
- rule_id
- applicable
- reason

DependencyResult
- rule_id
- satisfied / blocked / unknown
- dependencies
- related_rule_ids
- reason
```

具体字段可在 Task 11 结合真实规则最小化设计，但必须区分“不适用”“前置失败”“未知”和“执行错误”。

## 7.3 Judge Result 与 RuleResult

```text
JudgeResult
- rule_id
- internal_status
- public_status
- reason
- evidence_refs
- missing_capabilities
- error

RuleResult
- rule_id
- status
- deduction
- evidence
- reason
```

Judge Result 先于 Scorer；`deduction` 由 Scorer 写入或汇总，不由 AuditAgent 生成。

## 7.4 AuditState

```text
AuditState
- scene
- alignments
- required_rules
- current_rule
- applicability_dependency_result
- audit_plan
- evidence
- judge_results
- rule_results
- score
- trace
```

状态模型保存工作流事实，不承担长期 Agent Memory。

---

# 8. 配置基线

以下能力配置化，具体名称以当前 Settings 风格为准：

```text
CV API URL / timeout / optional key
LLM base URL / model / key
Embedding model
Qdrant URL / collection / vector size
Dense / sparse / rerank limits
Alignment threshold
AuditAgent maximum tool steps / timeout
Trace enabled / persistence target
```

不为固定角色 Agent 分别维护模型配置。密钥、模型名和服务地址不写死在业务代码中。

---

# 9. Evaluation

## 9.1 Oracle Scene Benchmark

使用人工构造并明确标注能力边界的 `SceneContext`，隔离 CV 识别误差。覆盖：

- exists / count 的 PASS 与 FAIL；
- coverage、distance、region 或 connectivity 中当前真实规则需要的能力；
- 缺 scale、polygon、topology、作业半径或关键图元；
- semantic alias 与 unresolved；
- Applicability 的适用和不适用；
- Dependency satisfied、blocked 和 unknown；
- Tool error、非法 Tool Call 和步数耗尽；
- 重复扣分防护；
- Trace 完整性和 Agent 上下文隔离。

Gold 至少区分：

```text
PASS
FAIL
NEED_REVIEW
ERROR
NOT_APPLICABLE（内部）
BLOCKED（内部）
```

## 9.2 Retrieval Evaluation

Required Rule Bundle 的完整性通过确定性 scope 测试验证，不使用 Recall@K 证明。

Retrieval benchmark 面向 supplemental rule discovery 和 Rule context retrieval，使用独立的候选集与相关性标注，评估：

```text
Recall@K
MRR
mandatory preservation
provider degradation behavior
```

## 9.3 核心指标

```text
Overall Decision Accuracy
Automation Coverage
Selective Accuracy
Review Recall
False Pass Rate
System Error Rate
Duplicate Deduction Rate
Trace Completeness
```

---

# 10. FastAPI 与端到端输出

最终至少提供：

```http
POST /api/v1/audit
```

输入包含工程图纸、`DrawingStage` 和必要的 drawing identity。正式流程：

```text
upload
→ CV
→ SceneAdapter
→ Semantic Alignment
→ Required Rule Bundle
→ Unified Audit Workflow
→ Report
```

测试允许通过内部入口直接输入 Oracle `SceneContext`。

返回至少包含：

```json
{
  "audit_id": "...",
  "score": 0,
  "results": [],
  "manual_review": [],
  "errors": [],
  "trace_ref": "..."
}
```

---

# 11. 后续开发顺序

## Task 8.1：Audit Architecture Realignment

- 将目标领域契约和工作流边界落实为统一审查架构。
- 移除执行路径对 Rule 预分类和人工执行规格的依赖。
- 保留 Rule 自然语言、score、stage、source、entities 等有效数据。
- 为 Tool、Judge、Trace 的后续实现稳定接口，不提前实现后续阶段能力。

## Task 9：Unified Audit Tools

- 建立统一 Tool schema、registry、invoke 和 Tool Result 契约。
- 将现有 exists / count 能力迁移或复用于统一 Tool 层。
- 根据当前真实 Rule 逐步加入所需的确定性查询或计算。
- 对缺失能力和执行错误结构化返回。

## Task 10：AuditAgent + Dynamic Audit Loop

- 用单一 AuditAgent 契约生成 AuditPlan 并执行受约束 Tool Calling。
- 按 Rule 隔离短期上下文。
- 实现最大步数、schema 校验、Observation 回填和证据收集。
- AuditAgent 不输出最终状态或扣分。

## Task 11：Applicability / Dependency + Deterministic Judge

- 基于真实 Rule 建立最小适用性和前置依赖表达。
- 区分不适用、依赖阻断、能力未知和执行错误。
- 由确定性 Judge 统一产生内部与对外审查状态。
- 防止派生规则对同一前置缺失重复扣分。

## Task 12：Audit Trace

- 定义并保留 Rule、AuditPlan、Tool Calls、Evidence、Judge Result 等结构化 Trace。
- 明确 Raw Trace 保留方式、引用方式和敏感信息边界。
- 验证完整历史不进入每条 Rule 的 Agent 上下文。

## Task 13：Scorer + Report

- 根据 Judge Result 和 Rule.score 确定性计分。
- 从结构化结果与 Trace 生成 JSON、Markdown 报告。
- 处理人工复审、错误及内部状态的对外展示。
- LLM Summary 仅作为可选后处理。

## Task 14：E2E Evaluation

- 接通上传、CV、Scene、Alignment、Scope、Audit、Judge、Scorer、Trace 和 Report。
- 建立 Oracle Scene、审查状态、依赖阻断、错误和 Trace 完整性评测。
- 为 supplemental retrieval 建立独立 benchmark。
- 在 Docker Compose 环境完成端到端验证。

---

# 12. 开发约束

- 正式实现落在 `construction_police/`，不重新依赖采购业务旧模块。
- 先读取真实 Rule、领域 Schema 和 `SceneContext` 能力，再实现 Tool 或依赖关系。
- 不把整份规范和完整历史 Trace 一次性放入模型。
- 不把系统做成聊天 QA。
- 不由 Retrieval top-k 决定 Required Rule Bundle。
- 不由 Rule 元数据决定执行路径。
- 不把自然语言 Rule 全部预编译成需要人工长期维护的执行 DSL。
- 不根据 `rule_id` 写死判断。
- 不让 LLM 计算数量、距离、覆盖、连接或分数。
- 不让 AuditAgent 自由决定最终状态。
- 不把缺失证据判成 `FAIL`。
- 不把前置对象缺失导致的派生规则重复判罚。
- 不建立长期对话 Memory。
- 不为未来可能需求提前实现复杂 Agent、数据库后台或几何能力。
- 外部 CV、Embedding、Reranker 或 LLM 不可用时，使用明确标注的 fixture 或替身继续完成可独立验证的开发。

---

# 13. MVP 验收标准

- [ ] Docker Compose 可启动正式服务与 Qdrant。
- [ ] 图纸经过 CVClient 和 SceneAdapter 生成标准 SceneContext。
- [ ] Semantic Alignment 保留 raw label 并输出 canonical 或 unresolved。
- [ ] RuleScopeSelector 为每种 DrawingStage 确定性产生完整 Required Rule Bundle。
- [ ] Hybrid Retrieval 不截断必审范围，并可服务 supplemental discovery 或 Rule context retrieval。
- [ ] 所有实际审查 Rule 使用统一 AuditAgent 契约。
- [ ] AuditAgent 根据 Rule 自然语言、场景、对齐、能力和 Tool schema 动态生成 AuditPlan。
- [ ] exists / count 等能力通过统一 Tool 层产生结构化 Evidence。
- [ ] 至少一条空间或关系 Rule 使用确定性 Tool，或因能力不足正确进入人工复审状态。
- [ ] Applicability / Dependency Check 可避免派生规则重复扣分。
- [ ] Deterministic Judge 区分 PASS、FAIL、NEED_REVIEW、ERROR 及内部 NOT_APPLICABLE、BLOCKED。
- [ ] 只有 FAIL 按 Rule.score 确定性扣分。
- [ ] 每条 Rule 使用隔离短期 Agent 上下文。
- [ ] Raw Audit Trace 结构化保留 Rule、AuditPlan、Tool Calls、Evidence 和 Judge Result。
- [ ] 报告由结构化结果和 Trace 后处理生成，LLM Summary 不参与判定。
- [ ] Oracle Scene 与核心 E2E 测试在 Docker 环境通过。

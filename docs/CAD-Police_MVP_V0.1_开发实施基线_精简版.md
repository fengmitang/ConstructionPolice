# ConstructionPolice MVP（V0.1）开发实施基线

> 用途：本文件用于指导 Codex 直接开发 ConstructionPolice MVP。  
> 目标：在 2–3 天内完成一个**架构完整、端到端可运行、可测试、可继续扩展**的研究原型。  
> 原则：**横向缩规模，纵向保骨架。** 可以少做规则、少做数据、少做 UI，但不能把核心链路简化成一次性 Demo。

---

# 1. MVP 目标

系统完成以下完整流程：

```text
用户上传工程图纸
    ↓
调用上游 CV API
    ↓
获得图元识别 JSON
    ↓
Scene Adapter 标准化
    ↓
根据规范检索相关 Rule
    ↓
Semantic Alignment
    ↓
LangGraph 审查流程
    ├─ SIMPLE → 确定性 Tool / Executor
    └─ COMPLEX → Planner → Executor → Reviewer
    ↓
Deterministic Judge
    ↓
PASS / FAIL / NEED_REVIEW / ERROR
    ↓
Scorer
    ↓
审查报告
```

最终报告需要明确：

- 哪些条款通过；
- 哪些条款违规；
- 哪些地方扣分；
- 扣了多少分；
- 哪些条款系统无法可靠判断，需要人工复审；
- 每条结果对应的规范条文和证据。

---

# 2. 当前范围

## 2.1 本轮必须完成

- 图纸上传接口。
- CV API 调用。
- Raw CV JSON → Canonical SceneContext。
- 当前真实规范整理成约 5–10 条原子 Rule。
- Dense + BM25 + RRF + Reranker 的 Hybrid RAG。
- Semantic Alignment。
- LangGraph 主审查流程。
- SIMPLE Fast Path。
- Planner / Executor / Reviewer 三个 Agent。
- 通用 Tool Calling。
- Evidence。
- PASS / FAIL / NEED_REVIEW / ERROR。
- 确定性扣分。
- JSON + Markdown 审查报告。
- 20–30 条 Oracle Scene 测试。
- 小型 RAG Benchmark。
- Docker / Docker Compose。
- 最小 FastAPI 服务。

## 2.2 当前不做

- 前端页面。
- 用户登录、权限、RBAC。
- 多项目管理。
- 多套 RuleSet 管理。
- 完整规范版本系统。
- 复杂规范冲突处理。
- PostgreSQL 持久化体系（除非现有代码已经依赖）。
- Kubernetes。
- 生产级高并发。
- 完整领域 Ontology。
- OCR、比例尺识别、CAD 原生拓扑解析本身。
- 大规模真实工程 benchmark。
- 复杂 Supervisor、Agent Debate、长期 Memory。

这些能力后续扩展，但本轮不提前实现。

---

# 3. 技术栈

```text
Python
FastAPI
LangGraph
Pydantic
Qdrant
BM25
RRF
Reranker
Qwen API
Shapely
pytest
Docker
Docker Compose
```

说明：

- FastAPI：上传图纸和发起审查。
- LangGraph：固定 Workflow、分支、Agent 流程和状态管理。
- Qdrant：Dense Retrieval。
- BM25：关键词 / 专业术语检索。
- RRF：融合 Dense 与 Sparse 结果。
- Qwen：Planner / Executor / Reviewer。
- Shapely：距离、包含、相交等确定性空间计算。
- Docker Compose：作为正式运行环境。

---

# 4. Docker 运行方式

Docker 是 MVP 必须项。

默认启动：

```bash
docker compose up --build
```

至少包含：

```text
construction-police-api
qdrant
```

如果 MVP 最终确实使用 PostgreSQL，再加入：

```text
postgres
```

要求：

- 根目录有 `Dockerfile`。
- 有 `docker-compose.yml`。
- 有 `.dockerignore`。
- API Key、模型、Qdrant 地址等通过环境变量注入。
- 容器之间通过 service name 访问，不写死宿主机 `localhost`。
- README 默认使用 Docker Compose 启动。
- E2E 和 Eval 可以在容器环境中运行。
- 不要求 Kubernetes 和生产级部署。

---

# 5. 推荐目录

如果现有仓库已有合理结构，可以复用，不要求机械照搬。

```text
construction_police/
├── app/
│   ├── api/
│   └── main.py
├── domain/
│   ├── scene.py
│   ├── rule.py
│   ├── audit.py
│   └── evidence.py
├── scene/
│   ├── cv_client.py
│   └── adapter.py
├── knowledge/
│   ├── rules/
│   ├── dense_retriever.py
│   ├── bm25_retriever.py
│   └── hybrid_retriever.py
├── semantics/
│   ├── terms.py
│   └── aligner.py
├── audit/
│   ├── graph.py
│   ├── state.py
│   ├── router.py
│   ├── agents/
│   │   ├── planner.py
│   │   ├── executor.py
│   │   └── reviewer.py
│   ├── tools/
│   │   ├── registry.py
│   │   └── geometry.py
│   ├── judge.py
│   ├── scorer.py
│   └── report.py
├── eval/
│   ├── datasets/
│   ├── metrics.py
│   └── runner.py
├── tests/
├── data/
│   ├── regulations/
│   ├── rules/
│   ├── terms/
│   └── scenes/
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
└── README.md
```

---

# 6. 核心数据结构

本轮只保留真正需要贯穿主流程的核心模型。

## 6.1 SceneContext

所有下游逻辑只依赖标准化后的 Scene，不直接读取原始 CV JSON。

```python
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
- image_width
- image_height
- scale
- elements
- capabilities
```

`capabilities` 至少描述：

```text
has_bbox
has_polygon
has_scale
has_topology
```

如果没有比例尺，明确：

```text
scale = None
has_scale = False
```

禁止推测。

---

## 6.2 Rule

当前 Rule 直接从真实规范人工整理。

```python
Rule
- rule_id
- text
- score
- entities
- mandatory
- mode: SIMPLE | COMPLEX
- verification_spec | None
- source
- version
```

说明：

- `text` 保留原始规范语义。
- SIMPLE Rule 可以带 `verification_spec`。
- COMPLEX Rule 不要求预先编译成完整 DSL。
- 不允许按 `rule_id` 写专用判断函数。

---

## 6.3 DomainTerm

V0.1 不做完整 Ontology，只维护标准词和别名。

```python
DomainTerm
- canonical_id
- canonical_name
- aliases
- cv_labels
```

---

## 6.4 AuditPlan

Planner 的结构化输出：

```python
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

---

## 6.5 Evidence

Tool 产生的可复核事实：

```python
Evidence
- tool
- args
- value
- element_ids
- raw_values
- missing_capabilities
- error
```

Evidence 不能是 LLM 自由生成的一段解释。

---

## 6.6 RuleResult

最终结果：

```python
RuleResult
- rule_id
- status
- deduction
- evidence
- reason
- review_status
```

状态：

```text
PASS
FAIL
NEED_REVIEW
ERROR
```

---

## 6.7 AuditState

LangGraph 运行状态：

```python
AuditState
- scene
- rules
- alignments
- current_rule
- audit_plan
- evidence
- review_result
- rule_results
- score
- trace
```

---

# 7. 图纸输入与 CV

正式流程：

```text
Image
  ↓
CVClient
  ↓
CV API
  ↓
Raw JSON
  ↓
SceneAdapter
  ↓
SceneContext
```

要求：

- CVClient 单独封装。
- SceneAdapter 单独封装。
- 下游禁止直接依赖 CV API 的临时字段。
- 当前 CV 返回什么字段就保留什么字段。
- 缺少比例尺、polygon、topology 等能力时，写入 `capabilities`。

测试时允许直接输入 Oracle SceneContext，绕过 CV，以隔离上游识别误差。

---

# 8. 规范 Rule 与 Hybrid RAG

## 8.1 当前 Rule 准备

本轮不做完整自动规范入库系统。

从当前真实规范里人工整理约 5–10 条代表性原子 Rule，保存为：

```text
rules.yaml
或
rules.json
```

每条至少包含：

```text
rule_id
text
score
entities
mandatory
mode
source
version
```

优先选择不同类型：

- existence
- count
- region / position
- distance
- coverage / relation
- 至少 1–2 条复杂规则

---

## 8.2 Hybrid Retrieval

实现：

```text
metadata / basic filtering
        ↓
Dense Retrieval ─┐
                 ├─ RRF
BM25 Retrieval ──┘
        ↓
Candidate Rules
        ↓
Reranker
        ↓
Mandatory Rule Injection
```

Dense 用 Qdrant。

Sparse 用 BM25。

保留并复用现有项目的 Reranker，在 RRF 融合后对候选 Rule 重排，再执行 Mandatory Rule Injection。

RAG 的目标是：

> 找全“当前图纸需要审的规则”。

不是做 QA。

---

# 9. Semantic Alignment

解决：

```text
CV label
规范术语
Tool 参数
```

不一致的问题。

V0.1 流程：

```text
canonical exact / alias
        ↓
embedding similarity
        ↓
LLM fallback
        ↓
canonical_id / unresolved
```

约 10–20 个真实任务需要的标准概念即可。

要求：

- 原始 label 必须保留。
- 最终映射到稳定 `canonical_id`。
- 无法可靠对齐时标记 `unresolved`。
- LLM fallback 只能在候选标准词之间选择，不自由发明 taxonomy。

Semantic Alignment 负责“对象是不是同一个概念”，不负责决定“规则怎么审”。

---

# 10. LangGraph 审查流程

总体：

```text
START
  ↓
prepare_scene
  ↓
retrieve_rules
  ↓
semantic_alignment
  ↓
for each rule
  ↓
complexity_router
   /             \
SIMPLE          COMPLEX
  │                │
deterministic    Planner
execute             ↓
  │             Executor
  │                ↓
  │             Reviewer
  └───────┬────────┘
          ↓
        Judge
          ↓
      RuleResult
          ↓
        Scorer
          ↓
        Report
          ↓
         END
```

V0.1 可以串行处理 Rule，不要求先做并发。

后续需要并行时，按 Rule task fan-out 即可，不改变每条 Rule 的内部接口。

---

# 11. SIMPLE Fast Path

SIMPLE Rule 不经过 Agent。

适合：

- existence；
- count；
- 简单距离；
- 简单区域；
- 能直接结构化计算的 threshold。

流程：

```text
Rule.verification_spec
        ↓
Deterministic Executor
        ↓
Tool
        ↓
Evidence
        ↓
Judge
```

禁止让 LLM 计算距离、数量或比较阈值。

---

# 12. Planner / Executor / Reviewer

Agent 设计按当前既定方案保留。

## 12.1 Planner Agent

职责：

> 把复杂自然语言 Rule 转换成可执行 AuditPlan。

输入：

- Rule；
- 对齐后的实体；
- Scene capabilities；
- 可用 Tool schema。

输出：

- predicate；
- involved_entities；
- required_evidence；
- tool_steps；
- verifiability；
- missing_capabilities。

Planner：

- 不直接输出最终 PASS/FAIL；
- 不做具体几何/数量计算；
- 不允许调用不存在的 Tool。

---

## 12.2 Executor Agent

职责：

> 根据 AuditPlan 和 Tool Observation 动态执行工具，收集 Evidence。

循环：

```text
AuditPlan
   ↓
选择 Tool
   ↓
Tool Call
   ↓
Observation
   ↓
是否还缺证据？
   ├─ 是 → 下一 Tool
   └─ 否 → 结束
```

要求：

- 只能调用 ToolRegistry 中的 Tool。
- 最大 Tool Step 必须有限制。
- 不允许伪造 Tool Observation。
- 计算结果必须来自确定性 Tool。
- 输出 Evidence，不直接生成最终 RuleResult。

---

## 12.3 Reviewer Agent

职责：

> 检查 Rule–Plan–Evidence 是否一致，证据是否真的覆盖了规则要求。

例如：

```text
Rule：
“大门应直通施工道路”

Evidence：
找到大门
找到道路

但没有 connectivity evidence
```

Reviewer 应判定：

```text
RE_AUDIT
```

输出：

```text
ACCEPT
RE_AUDIT
NEED_REVIEW
```

V0.1：

```text
max_reaudit = 1
```

超过一次仍证据不足：

```text
NEED_REVIEW
```

Reviewer 不重新算距离、不负责扣分、不处理规范版本冲突。

---

# 13. Tool

不要先建设完整“通用工程几何平台”。

先根据当前 5–10 条真实 Rule 反推需要哪些 Tool。

建议最小集合：

```text
find_elements
count_elements
distance
check_region
check_coverage / check_connectivity（二选一或按真实规则需要）
```

如果当前数据不具备 Tool 所需能力，例如：

```text
distance 需要 scale
connectivity 需要 topology
```

Tool 必须返回：

```text
missing_capabilities
```

最终走 `NEED_REVIEW`。

统一 Tool 输出：

```python
ToolResult
- success
- value
- element_ids
- raw_values
- missing_capabilities
- error
```

使用统一 ToolRegistry：

```text
register
get
invoke
```

---

# 14. Evidence、Judge 与 Scorer

## 14.1 Evidence

每次 Tool 调用保留：

- tool；
- args；
- result；
- element_ids；
- 关键数值；
- missing capabilities；
- error。

例如：

```text
rule: R003
tool: distance
elements: [E01, E08]
pixel_distance: 326.4
scale: null
distance_m: null
missing: [scale]
```

这条规则最终应进入 `NEED_REVIEW`。

---

## 14.2 Judge

最终状态只能由确定性 Judge 统一生成。

基本逻辑：

```text
系统 / Tool 错误
    → ERROR

关键数据或能力不足
    → NEED_REVIEW

Reviewer 仍要求复审且达到重试上限
    → NEED_REVIEW

Evidence 充分
    → PASS / FAIL
```

禁止 LLM 自由决定最终扣分状态。

---

## 14.3 Scorer

- 只对 FAIL 扣分。
- PASS 不扣分。
- NEED_REVIEW 不按违规扣分。
- ERROR 单独显示。
- LLM 不参与数值计算。

---

# 15. 审查报告

V0.1 输出：

```text
report.json
report.md
```

至少包含：

```text
图纸 ID
审查时间
总分

每条规则：
- rule_id
- 规范原文
- PASS / FAIL / NEED_REVIEW / ERROR
- 扣分
- 原因
- Evidence
- 相关 element_id

问题汇总：
- 违规项
- 扣分项
- 人工复审项
```

报告主体由程序生成。

LLM Summary 可以后补，不是 MVP 必须项。

---

# 16. Evaluation

当前没有完整专家真实审查数据，因此 MVP 使用受控评测。

## 16.1 Oracle Scene Benchmark

人工构造约 20–30 个 SceneContext。

Gold：

```text
PASS
FAIL
NEED_REVIEW
```

至少覆盖：

- SIMPLE PASS / FAIL；
- COMPLEX PASS / FAIL；
- 缺比例尺；
- 缺关键图元；
- semantic alias；
- 干扰图元；
- Reviewer 应 RE_AUDIT；
- Tool error。

---

## 16.2 RAG Benchmark

为真实 Rule 准备多个查询表达：

```text
query
expected_rule_ids
```

至少评：

```text
Recall@K
MRR
```

---

## 16.3 MVP 核心指标

只保留：

```text
Overall Decision Accuracy
Automation Coverage
Selective Accuracy
Review Recall
False Pass Rate
System Error Rate
```

暂时不做 Planner、Executor、Reviewer 的完整独立指标体系。

---

# 17. FastAPI

至少提供：

```http
POST /api/v1/audit
```

输入：

- 工程图纸文件；
- 可选 drawing_id。

流程：

```text
upload
→ CV API
→ SceneAdapter
→ review
→ report
```

返回：

```json
{
  "audit_id": "...",
  "score": 0,
  "results": [],
  "manual_review": [],
  "report": "..."
}
```

测试时可另外提供内部接口或脚本直接输入 SceneContext。

---

# 18. 配置

以下必须配置化：

```text
CV_API_URL
CV_API_KEY

LLM_API_KEY
LLM_BASE_URL
PLANNER_MODEL
EXECUTOR_MODEL
REVIEWER_MODEL

EMBEDDING_MODEL

QDRANT_URL
QDRANT_COLLECTION

DENSE_TOP_K
SPARSE_TOP_K
FINAL_TOP_K

ALIGNMENT_THRESHOLD

MAX_TOOL_STEPS
MAX_REAUDIT

TRACE_ENABLED
```

禁止在代码里写死 Key、模型名和服务地址。

---

# 19. Tracing

V0.1 只做轻量 JSON Trace。

至少记录：

```text
CV result
retrieved rule ids
semantic alignment
Planner output
Tool calls
Evidence
Reviewer result
final RuleResult
latency / error
```

不要求 LangSmith。

---

# 20. 开发顺序

## Phase 0：扫描仓库

Codex 先输出：

- 当前已有模块；
- 可复用代码；
- 与本方案冲突的旧实现；
- 本轮修改清单。

---

## Phase 1：Docker + 核心 Schema

先建立：

```text
Dockerfile
docker-compose.yml
.env.example
```

确保：

```text
construction-police-api
qdrant
```

可以启动。

然后实现：

```text
SceneContext
Rule
DomainTerm
AuditPlan
Evidence
RuleResult
AuditState
```

---

## Phase 2：选 Rule

从真实规范选 5–10 条，整理：

| Rule | 类型 | 需要图元 | 需要能力 | Tool | SIMPLE/COMPLEX |
|---|---|---|---|---|---|

这个表决定后面的 Tool 和测试，不先凭空写功能。

---

## Phase 3：CV + Scene

打通：

```text
Image
→ CV API
→ Raw JSON
→ SceneContext
```

---

## Phase 4：Hybrid RAG + Alignment

打通：

```text
Rule
→ Qdrant / BM25
→ RRF
→ Relevant Rules
→ Semantic Alignment
```

---

## Phase 5：SIMPLE E2E

先完成一条：

```text
Rule
→ Tool
→ Evidence
→ Judge
→ Result
```

---

## Phase 6：COMPLEX E2E

再完成：

```text
Rule
→ Planner
→ Executor
→ Tool
→ Reviewer
→ Judge
```

---

## Phase 7：LangGraph 整合

把前面已经单独验证过的模块接入正式 Workflow。

---

## Phase 8：Report + Eval

完成：

```text
report.json
report.md
Oracle Eval
RAG Eval
```

并在 Docker 环境中完整跑通。

---

# 21. 禁止做偏

Codex 不应：

- 把系统做成聊天 QA。
- 把整份规范直接扔给 LLM 一次性审图。
- 删除 SceneAdapter。
- 删除 Hybrid RAG。
- 删除 Semantic Alignment。
- 把所有规则都交给 LLM。
- 把所有规则都强制走 Multi-Agent。
- 根据 rule_id 写死判断。
- 用 LLM 算距离、数量或分数。
- 把缺失证据判成 FAIL。
- 为了“正式系统”提前开发多项目、多版本、权限、数据库管理后台。
- 为了“后续可扩展”提前实现当前根本没有数据支撑的复杂 Tool。
- 在宿主机裸跑作为正式交付方式。

---

# 22. MVP 验收标准

完成以下条件才算 V0.1 跑通：

- [ ] Docker Compose 可启动 API + Qdrant。
- [ ] 用户可上传图纸。
- [ ] 系统真实调用 CV API。
- [ ] CV 结果经过 SceneAdapter。
- [ ] 真实规范 Rule 可以被 Hybrid RAG 检索。
- [ ] Semantic Alignment 可工作。
- [ ] 至少 1 条 SIMPLE Rule 正确 PASS/FAIL。
- [ ] 至少 1 条 COMPLEX Rule 经过 Planner / Executor / Reviewer。
- [ ] 至少 1 条规则因缺数据正确输出 NEED_REVIEW。
- [ ] Tool 错误可以区分为 ERROR。
- [ ] 每条结果有 Evidence。
- [ ] FAIL 能正确扣分。
- [ ] NEED_REVIEW 不被当成违规扣分。
- [ ] 能生成 JSON + Markdown 审查报告。
- [ ] 20–30 条 Oracle Scene Case 可以批量运行。
- [ ] RAG Benchmark 可以输出 Recall@K / MRR。
- [ ] 核心 E2E 测试通过。

---

# 23. 一句话架构定义

> ConstructionPolice MVP 是一个面向施工平面图的自动审查系统：用户上传图纸后，系统调用 CV API 得到图元结构化结果，通过 Hybrid RAG 获取相关规范条款并进行 Semantic Alignment，再由 LangGraph 编排简单规则的确定性审查和复杂规则的 Planner–Executor–Reviewer Agent 审查，最终由确定性 Judge 和 Scorer 输出 PASS / FAIL / NEED_REVIEW / ERROR、扣分结果及可追溯审查报告。

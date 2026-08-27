# Open Questions

## CAD Parser fixture provenance

- 2026-08-27 从 `construction-police` 容器请求 `http://10.201.140.243:8080/api/detection/detect`，实际结果为 `ConnectError: [Errno 111] Connection refused`。
- 同日尝试读取 `Toucming/yyh_yolo` 的 `backend/app/api/detection.py`、`backend/app/services/detection.py` 和 `backend/cache/*.json`；网页读取失败，sparse clone 因 GitHub 443 连接超时失败。
- `tests/fixtures/cv/yyh_yolo_detection_response.json` 因此是依据已确认的真实字段层级构造的 cache-compatible fixture，并非声称从当前不可达仓库下载的原始缓存。`class_counts` 已按确认后的真实 category → `{count, items}` 契约校正。
- fixture 中的具体 category 名称、检测项组合与颜色值仅用于契约测试，不作为 ConstructionPolice 领域分类或语义映射的数据来源。
- 待上游可访问后，需要用 `backend/cache` 中一份代表性响应替换或核验该 fixture，重点确认 `bbox` 与 `color` 的实际编码形式。fixture 中继续移除巨大的 `detected_image` base64 字段。

## Semantic alignment boundaries

- `道路` 与 `施工道路` 当前保留为两个 canonical term；是否允许规则检索阶段建立上下位关系，待 Rule filtering 设计时确认。
- `主门`、`永久性大门` 带有规则约束语义，当前不作为普通 `site_gate` alias；它们是否需要独立 canonical term，待真实 CV label 和 Rule 原子化后确认。
- `施工电梯` 是一种可能的垂直运输设备，但当前不直接作为 `vertical_transport_equipment` alias，避免丢失设备子类型。
- `办公区` 是区域概念，当前不作为 `site_office`（办公用房）alias。
- `厕所`、`卫生间` 与 `临时卫生间` 当前统一到较宽的 `toilet` 概念；临时性要求应由后续 Rule 表达，不由 Semantic Alignment 判断。

## Rule source ambiguities

- `knowledge/source/rules.txt` 第 1.5 节将材料堆场写为“包含要素 0.2 分，共 1.15 分”，但列出的五类单独堆放区各 0.15 分，已列原子项合计为 0.95 分，少于 1.15 分。Task 5 首批 Rule 未纳入该组；扩展装饰装修阶段规则前需确认是否遗漏一个 0.2 分子项或某处分值有误。
- 第 1.8.6 节的父项为“办公用房”，细化要求使用“办公区选址”。首批半径避让 Rule 暂沿用父项对应的稳定 `site_office`；后续准备几何执行数据前需确认“办公区”是否需要独立区域类 canonical term。

## Rule retrieval providers

- Task 6 已建立 embedding provider 与 reranker 边界，并以 deterministic fake 完成离线测试；生产使用的 embedding/rerank 服务、模型及对应 Dense 向量维度尚未选定。接入正式服务前需确认这些部署参数，并保证 `QDRANT_DENSE_VECTOR_SIZE` 与模型输出一致。

## Unified audit implementation contracts

- `NOT_APPLICABLE`、`BLOCKED` 等内部审查语义到对外 `PASS / FAIL / NEED_REVIEW / ERROR`、报告分组及 API 字段的具体映射尚未确定。Task 11 定义 Judge 契约、Task 13 定义报告契约时需要统一确认；在此之前不得将内部状态默认为 `PASS` 或 `FAIL`。
- Raw Audit Trace 已确定必须持久保存或结构化保留，但 MVP 采用文件、审查运行工件还是其他轻量存储，以及保存周期和敏感字段裁剪规则尚未确定。Task 12 应先在不引入完整数据库体系的前提下确认最小方案。
- AuditAgent 所用正式 LLM provider、模型、结构化输出方式和 Tool Calling 兼容性尚未选定。Task 10 可先以可注入 client 和确定性替身开发，但接入 E2E 前需确认模型服务及超时、重试和最大 Tool steps 参数。

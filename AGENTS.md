# ConstructionPolice 项目规则

## 正式代码边界

- ConstructionPolice 正式主链路位于 `construction_police/`。
- 旧 `app/`、`agent_app/` 来源于 ProcurementMind，仅作为通用实现参考；可参考路径见 `docs/LEGACY_REUSE_MAP.md`。
- 新功能不得重新依赖采购业务模块。
- 需要复用旧实现时，应按 ConstructionPolice 当前领域模型改写并落入正式主链路，不保留采购业务兼容层。

## 开发环境

- Python 开发、运行和测试统一在 Docker Compose project `construction-police` 的 `backend` 服务（容器名 `construction-police`）内进行。
- 项目目录在容器内为 `/workspace`。
- 推荐命令形式：`docker compose -p construction-police exec backend <command>`。
- 不创建新的本地 Conda 或 Python 运行环境。
- 密钥和密码只通过未纳入版本控制的环境配置提供，不写入代码、文档、日志或提交。

## Git 工作流

- `main` 表示已经验收的稳定版本。
- 新开发阶段默认从最新 `main` 创建 `feature/task-*` 分支。
- 在 feature branch 内完成开发、测试、commit 和 push。
- 未明确要求时，不主动合并进 `main`，也不执行其他远端变更。
- 不使用 force push 或改写已共享历史，除非任务明确要求。

## 开发原则

- 每个阶段严格控制任务范围，不提前实现后续模块。
- 先读取现有代码和契约，再修改，不重复建设已有能力。
- 真实业务语义优先以 `knowledge/source/` 中的规范和当前领域数据为依据。
- 无法从规范、代码或真实数据确认的业务事实，记录到 `docs/OPEN_QUESTIONS.md`，不自行发明。
- 外部 CV、模型、GitHub 或其他服务不可用时，不阻塞能够独立完成的开发和测试；使用明确标注来源与局限的 fixture 或测试替身。
- 下游审查模块只依赖标准化 `SceneContext`，不重新耦合原始 CV 返回格式。
- 保持 MVP 粒度，避免为了可能的未来需求提前增加复杂抽象。
- Python 变更必须在项目 Docker 容器内完成与风险相称的测试，并确认没有明显 broken import。

## 项目上下文恢复

- 动态项目状态维护在 `docs/PROJECT_STATE.md`。
- 未决事项维护在 `docs/OPEN_QUESTIONS.md`。
- 开发基线位于 `docs/CAD-Police_MVP_V0.1_开发实施基线_精简版.md`。
- 新会话开始时，优先读取 `AGENTS.md` 和 `docs/PROJECT_STATE.md`；再根据当前任务按需阅读开发基线、`docs/OPEN_QUESTIONS.md`、`knowledge/source/` 中的真实规范和相关代码。
- 阶段完成后更新 `PROJECT_STATE.md`；只记录能力、已确认决策、重要数据状态和近期开发位置，不写详细日志、commit hash 或可直接从代码和 Git 获取的信息。

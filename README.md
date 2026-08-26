# ConstructionPolice

工程平面图纸自动审查系统。当前阶段已建立独立的 ConstructionPolice Python 主包和最小 FastAPI 运行骨架；CAD 审查、RAG 与 Agent 能力尚未实现。

## 当前结构

```text
construction_police/
├── __init__.py
├── main.py
├── api/
│   └── router.py
└── core/
    ├── config.py
    ├── exceptions.py
    ├── logging.py
    ├── middleware.py
    └── request_context.py
```

`app/` 与 `agent_app/` 是从 ProcurementMind 保留的旧实现，仅供后续迁移参考。新的 `construction_police/` 主链路不依赖采购数据库、采购 API 或采购 Agent Graph。

## Docker 开发环境

启动开发容器：

```bash
docker compose -p construction-police up -d backend
```

在容器中启动 API：

```bash
docker compose -p construction-police exec backend \
  python -m uvicorn construction_police.main:app --host 0.0.0.0 --port 8000
```

健康检查：

```bash
curl http://127.0.0.1:8000/health
```

预期响应：

```json
{"status":"ok","service":"construction-police"}
```

## 测试

所有 Python 命令均在 Docker 容器中执行：

```bash
docker compose -p construction-police exec backend python -c "import construction_police"
docker compose -p construction-police exec backend python -c "from construction_police.main import app"
docker compose -p construction-police exec backend pytest
```

默认 pytest 只发现 `tests/construction_police/` 中的新项目测试。原 ProcurementMind 测试仍保留在 `tests/` 根目录，作为旧实现参考，不会要求新服务启动采购数据库。

复制 `.env.example` 为本地 `.env` 后可覆盖基础应用设置。真实密钥只写入被 Git 忽略的 `.env`，不要提交到仓库。

旧代码的后续参考关系见 [`docs/LEGACY_REUSE_MAP.md`](docs/LEGACY_REUSE_MAP.md)。

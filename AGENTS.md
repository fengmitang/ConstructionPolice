# 项目环境记忆

## Python 与 Docker 环境

- 本项目统一使用 Docker 作为 Python 运行环境，不使用项目专属的本地 Conda 环境。
- Docker Compose Project：`construction-police`
- Docker Compose Service：`backend`
- Docker Container：`construction-police`
- Docker Image：`construction-police:local`
- 容器工作目录：`/workspace`
- 本地项目 `F:\Studio\ConstructionPolice` bind mount 到容器 `/workspace`。
- 已确认的容器 Python 版本：Python 3.12.13。
- 后续 Python、pip、pytest、uvicorn、FastAPI、LangGraph 和项目脚本统一在 `backend` 容器中执行。
- 推荐命令形式：`docker compose -p construction-police exec backend <command>`。
- 已删除本次临时创建的 `F:\Anaconda\envs\construction-police`；除非用户明确要求，不要重新创建。


## Git 与 GitHub

- 目标远端仓库：`https://github.com/fengmitang/ConstructionPolice.git`
- GitHub 仓库：`fengmitang/ConstructionPolice`
- 默认分支：`main`
- 当前项目统一命名为 `ConstructionPolice`。代码以 ProcurementMind 为基础直接改造，不要求保留原采购业务兼容性。
- 本机 Git for Windows 默认 OpenSSL 通道连接 GitHub 失败；使用 Windows `schannel` 后已验证可以连接。
- 初始化本地仓库后，应设置仓库级配置：`git config http.sslBackend schannel`
- 未经用户明确要求，不执行 fetch、pull、push 或其他会访问、修改远端状态的操作。

## 当前项目目录

- 本地项目目录：`F:\Studio\ConstructionPolice`
- 当前目录已经初始化为 Git 仓库，并跟踪远端 `main` 分支。

## MySQL

- 数据库连接配置保存在项目根目录的 `.env` 中，且 `.env` 已加入 `.gitignore`。
- 数据库地址：`127.0.0.1:3306`
- 数据库名称：`procurement_mind`
- 数据库用户：`root`
- 已确认的 MySQL 版本：MySQL 8.0.44
- 旧采购环境曾使用 `PyMySQL 1.2.0`；ConstructionPolice 后续依赖以 Docker image 和当前项目依赖声明为准。
- 截至 2026-07-29，已验证数据库连接正常，数据库内有 0 张表。
- 不要在代码、文档、日志或 Git 提交中记录数据库密码。

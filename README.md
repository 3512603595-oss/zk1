# DeepSeek 聊天页面

一个使用 vibe coding 方式开发的 **DeepSeek 风格聊天页面**：React 前端 + FastAPI 后端 + MySQL + Docker Compose 三容器编排。

- 前端：React 19（Vite + TypeScript + Tailwind CSS + react-markdown）
- 后端：FastAPI + SQLAlchemy + MySQL + JWT + httpx（代理 DeepSeek 官方 API）
- 部署：Docker Compose（`mysql` / `backend` / `frontend` 三个容器）

## 功能特性

- **登录 / 注册**：用户名 + 密码注册登录（JWT、bcrypt）；也支持 **API Key 登录**（首次使用自动创建账号）
- **SSE 流式对话**：后端代理 DeepSeek `/chat/completions` 流式响应，重新封装为自定义 SSE 事件推给前端
- **Markdown 流式渲染**：`react-markdown` + `remark-gfm` + `rehype-highlight`，代码块高亮与复制
- **深度思考**：流式展示 `reasoning_content`，可折叠面板并显示用时
- **联网搜索**：DeepSeek 服务端工具 `deepseek_web_search`，展示搜索过程、来源卡片与正文引用（仅 Flash 模型支持）
- **会话管理**：会话列表、新建会话、切换会话、重命名、删除（级联删除消息）、自动生成标题（首轮 `title` 特性 + 回退截断）
- **模型切换**：`DeepSeek-V4.1-Flash`（`deepseek-flash`）与 `DeepSeek-V4-Pro`（`deepseek-v4-pro`）
- **API Key 管理**：登录后自行填写 / 更换自己的 DeepSeek API Key，并显示该 Key 的账户余额（`/user/balance`）
- **回答操作**：复制、重新生成、停止生成

> 说明：服务端**不设默认 API Key**，所有对话都使用当前用户绑定的 DeepSeek API Key；API Key 只保存在本地数据库，不提交进仓库。

## 架构

```
┌──────────────────────────┐       ┌──────────────────────────┐       ┌────────────────────────┐
│ React SPA (Vite + TS)    │ HTTP  │ FastAPI 后端             │ HTTPS │ DeepSeek API           │
│  - 登录 / 注册 / Key 登录│ ────▶ │  - /api/auth/*           │ ────▶ │  /chat/completions     │
│  - 侧栏会话管理          │ /api  │  - /api/conversations/*  │  SSE  │  /user/balance         │
│  - 聊天区 + SSE 解析     │ ◀──── │  - /api/chat/stream (SSE)│ ◀──── │                        │
│  - 流式 Markdown 渲染    │  SSE  │  - /api/user/*           │       └────────────────────────┘
└──────────────────────────┘       └────────────┬─────────────┘
                                                │ SQLAlchemy
                                                ▼
                                    ┌──────────────────────────┐
                                    │ MySQL（users /           │
                                    │  conversations /         │
                                    │  messages）              │
                                    └──────────────────────────┘
```

- 请求链路：浏览器 → nginx（frontend 容器，`/api/` 反代、关闭代理缓冲）→ FastAPI → DeepSeek API。
- 后端把上游流式响应解析并重新封装为 `meta` / `reasoning` / `content` / `search` / `done` / `error` 六种 SSE 事件（见设计文档 §9）。

## 目录结构

```
deepseek-chat/
├─ backend/                 # FastAPI 后端
│  ├─ app/
│  │  ├─ main.py            # 应用入口、CORS、路由注册、/api/health、/api/models
│  │  ├─ config.py          # 配置（环境变量）
│  │  ├─ database.py        # SQLAlchemy engine/session/建表重试
│  │  ├─ models.py          # users / conversations / messages
│  │  ├─ schemas.py         # Pydantic 请求/响应模型
│  │  ├─ security.py        # bcrypt、JWT、API Key 掩码
│  │  ├─ deps.py            # get_current_user、get_deepseek_client
│  │  ├─ errors.py          # 统一错误格式 {"detail": {"code", "message"}}
│  │  ├─ routers/           # auth / conversations / chat / user
│  │  └─ services/          # deepseek 客户端、SSE 解析器、上下文构造、流式服务
│  ├─ scripts/probe_upstream.py  # 上游契约实测脚本
│  ├─ tests/                # pytest（SQLite 内存库 + FakeDeepSeekClient）
│  ├─ requirements.txt / requirements-dev.txt
│  ├─ Dockerfile / .dockerignore / .env.example
├─ frontend/                # React 前端
│  ├─ src/
│  │  ├─ pages/             # LoginPage / RegisterPage / ChatPage
│  │  ├─ components/        # Sidebar、ChatMessage、MarkdownRenderer、Composer 等
│  │  ├─ api/               # client / auth / conversations / chat / user
│  │  ├─ context/           # AuthContext
│  │  └─ utils/             # sse 解析、citations、searchEvents、format
│  ├─ vite.config.ts / tsconfig.json / index.html
│  ├─ nginx.conf / Dockerfile / .dockerignore
├─ docs/
│  ├─ GITFLOW.md            # gitflow 规范
│  └─ superpowers/
│     ├─ specs/2026-12-23-deepseek-chat-design.md   # 设计文档
│     └─ plans/2026-12-23-deepseek-chat-plan.md     # 实现计划
│     └─ plans/2026-12-23-deepseek-chat-wbs.md      # 计划详细拆分（WBS）
├─ docker-compose.yml       # mysql + backend + frontend 三容器编排
├─ .env.example             # compose 环境变量样例
├─ CLAUDE.md                # Agent 协作约定（严格遵守 gitflow）
└─ README.md
```

## 快速开始（Docker Compose）

前置：安装 Docker Desktop（Windows 需启用 WSL2），并确保 Docker 正在运行。

```bash
# 1. 准备 compose 环境变量（可选，不创建时使用默认值）
cp .env.example .env

# 2. 构建并启动三个容器
docker compose up -d --build

# 3. 查看容器状态（mysql / backend / frontend）
docker compose ps

# 4. 浏览器访问
#    http://localhost:3000
```

- 端口：前端 `3000`（容器内 nginx 80），后端与 MySQL 仅在 compose 内部网络可达，不暴露宿主机端口。
- 停止：`docker compose down`（保留数据卷）；`docker compose down -v` 会清空数据库。
- 首次启动：`mysql` 健康检查通过后启动 `backend`（自动建表），`backend` 健康检查通过后启动 `frontend`。

## 本地开发

### 1. 数据库

本机 MySQL（如 phpstudy 的 MySQL 5.7/8.x）启动后创建数据库：

```sql
CREATE DATABASE IF NOT EXISTS deepseek_chat CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. 后端（端口 8000）

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt -r requirements-dev.txt   # Windows
# Linux / macOS: .venv/bin/pip install -r requirements.txt -r requirements-dev.txt

cp .env.example .env    # 按需修改 DATABASE_URL 等
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

测试：`cd backend && .venv/Scripts/python.exe -m pytest -q`

### 3. 前端（端口 5173）

```bash
cd frontend
npm install
npm run dev      # Vite 开发服务器，/api 代理到 http://localhost:8000
```

测试 / 构建：`npm test`（vitest）、`npm run build`（tsc + vite build）。

访问 `http://localhost:5173`。

## 环境变量

### 后端（`backend/.env`）

| 变量 | 默认值 / 说明 |
|---|---|
| `DATABASE_URL` | `mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat?charset=utf8mb4` |
| `JWT_SECRET` | JWT 签名密钥（生产环境务必修改为足够长的随机串） |
| `JWT_EXPIRE_DAYS` | 默认 `7` |
| `DEEPSEEK_BASE_URL` | 默认 `https://api.deepseek.com` |
| `CORS_ORIGINS` | 默认 `http://localhost:5173,http://127.0.0.1:5173` |
| `DEEPSEEK_PROBE_API_KEY` | 仅 `scripts/probe_upstream.py` 实测使用，不用于应用运行 |

### Compose（仓库根 `.env`）

| 变量 | 默认值 |
|---|---|
| `MYSQL_ROOT_PASSWORD` | `root` |
| `MYSQL_PASSWORD` | `deepseek123`（用户 `deepseek` / 数据库 `deepseek_chat`） |
| `JWT_SECRET` | `change-me-in-production` |

## 使用说明

1. 打开页面 → 注册账号（用户名 + 密码），或用 **API Key 登录**（输入 DeepSeek API Key，首次自动创建账号）。
2. 登录后点击侧栏左下角「**更换 API Key**」填写 / 更换自己的 DeepSeek API Key，侧栏显示对应余额（如 `余额：CNY 11.87`）。
3. 点击「＋ 新建对话」开始聊天：输入框左下方是「深度思考」「联网搜索」开关，右下方是模型下拉与发送按钮。
4. `DeepSeek-V4-Pro` 不支持联网搜索与自动标题（官方限制，实测返回 400），选择该模型时联网开关会被禁用，标题回退为前 20 字。
5. 会话列表悬停可重命名 / 删除会话；回答下方可复制或重新生成；生成过程中发送按钮变为停止按钮。

## API 概览

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（含数据库 ping） |
| GET | `/api/models` | 可用模型列表 |
| POST | `/api/auth/register` / `login` / `login-by-key` | 注册 / 密码登录 / API Key 登录 |
| GET | `/api/auth/me` | 当前用户信息（含 Key 掩码） |
| GET / POST | `/api/conversations` | 会话列表 / 新建会话 |
| PATCH / DELETE | `/api/conversations/{id}` | 重命名 / 删除会话 |
| GET | `/api/conversations/{id}/messages` | 会话消息历史 |
| POST | `/api/chat/stream` | **SSE 流式对话** |
| GET | `/api/user/balance` | 查询当前用户 Key 的余额 |
| PUT | `/api/user/api-key` | 绑定 / 更换 API Key |

SSE 事件：`meta` → `reasoning` / `content` / `search` → `done` 或 `error`。完整协议见 `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`。

## Gitflow

- `main`：仅通过 Pull Request 合并；禁止直接 commit / push / 强推 / 删除（已在 GitHub 开启分支保护）。
- `dev`：集成分支，只接受 `feature/*` 以 `--no-ff` 方式合并。
- `feature/<topic>`：每个任务从最新 `dev` 切出，完成后合回 `dev` 并推送。

详细规范见 [`docs/GITFLOW.md`](docs/GITFLOW.md)。提交信息使用 Conventional Commits + 中文描述。

## 验收对照表（对照试题评分点）

### 开发规范（50 分）

| 评分点 | 实现位置 | 验证方式 |
|---|---|---|
| React / FastAPI / MySQL 初始化与配置（5） | `frontend/`、`backend/`、`backend/app/database.py` | `npm run dev` / `uvicorn` 可启动；`/api/health` 返回 ok |
| 规格设计文件、计划文档（5） | `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`、`docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md`、`...-wbs.md` | 阅读文档 |
| gitflow：main / dev / feature 分支（10） | `docs/GITFLOW.md`、`CLAUDE.md` | `git log --oneline --graph` 可见逐任务 feature 分支合入 dev；main 无直接提交 |
| 推送 dev 并提交 PR 合并 main（10） | GitHub Pull Request（`dev → main`） | GitHub 仓库 PR 列表中已合并的 PR |
| 远程 main 保护（5） | GitHub Settings → Branches | main 保护规则：要求 PR、管理员同样受限、禁止删除、禁止强推 |
| 前后端 Dockerfile（5） | `backend/Dockerfile`、`frontend/Dockerfile` | 审查文件；`docker compose build` 成功 |
| docker compose 三容器编排（5） | `docker-compose.yml`、`frontend/nginx.conf` | `docker compose up -d --build` 后三容器 healthy，`http://localhost:3000` 可用 |

### 开发任务（50 分）

| 评分点 | 实现位置 | 验证方式 |
|---|---|---|
| 运行正常无报错无 bug（5） | 全部 | 后端 `pytest` 全绿；前端 `npm test` + `npm run build`；浏览器全流程手测无控制台报错 |
| 登录、注册（10） | `backend/app/routers/auth.py`、`frontend/src/pages/LoginPage.tsx`、`RegisterPage.tsx`、`ApiKeyDialog.tsx` | 注册、密码登录、API Key 登录、退出 |
| Markdown 流式渲染（5） | `frontend/src/components/MarkdownRenderer.tsx`、`ChatPage.tsx` | 回答逐字流式出现并渲染标题 / 列表 / 表格 / 代码块（高亮） |
| 深度思考（10） | `backend/app/services/stream_parser.py`、`frontend/src/components/ReasoningPanel.tsx` | 开启后思考面板流式显示 `reasoning_content`，可折叠并显示用时 |
| 联网搜索（10） | `backend/app/routers/chat.py`、`frontend/src/components/SearchPanel.tsx`、`utils/citations.ts` | 开启后显示搜索步骤、来源卡片、正文引用；多轮追问正常 |
| 会话管理（5） | `backend/app/routers/conversations.py`、`frontend/src/components/Sidebar.tsx`、`ConversationItem.tsx` | 新建、列表、切换、重命名、删除、自动标题 |
| 模型切换（5） | `frontend/src/components/ModelSelector.tsx`、`backend/app/config.py` | 下拉切换 Flash / V4-Pro，请求 `model` 字段对应变化 |

### 测试

```bash
# 后端（59 个测试：认证 / 会话 / 上游客户端 / SSE 解析 / 聊天端点 / 联网搜索 / 余额与 API Key）
cd backend && .venv/Scripts/python.exe -m pytest -q

# 前端（vitest：错误解析 / SSR 解析器 / 搜索事件 / 引用 / 余额文案）
cd frontend && npm test && npm run build
```

## 上游实测结论（2026-12-23）

用真实 Key 运行 `backend/scripts/probe_upstream.py` 验证（详见设计文档 §10.4）：

- `deepseek-flash`：深度思考、联网搜索（深度思考搜索）、`title` 自动标题、多轮工具回传全部正常。
- `deepseek-v4-pro`：不支持服务端联网工具，也不支持 `title` 参数（携带均返回 400）；因此联网搜索仅对 Flash 开放，V4-Pro 首轮标题使用回退文案。
- 带 `tools` 的多轮对话：历史 assistant 回传 `reasoning_content`（最后一步思考）+ `server_tool_calls` 正常；历史 `reasoning_content: ""` 也被接受。

## 常见问题

- **Docker 起不来 / 提示 WSL 错误**：Windows 需启用「虚拟机平台」与 WSL2，安装 Docker Desktop 后重启一次电脑，并启动 Docker Desktop。
- **访问 `/api` 502**：确认 `backend` 容器健康（`docker compose ps`），`docker compose logs backend` 查看（MySQL 启动需要十几秒）。
- **发送消息提示 API Key 无效**：点击侧栏「更换 API Key」重新填写（会先调用 `/user/balance` 校验）。
- **选择了 V4-Pro 后联网开关变灰**：正常现象，联网搜索与自动标题仅 `deepseek-flash` 支持。
- **SSE 被缓冲不实时**：确认使用 `frontend/nginx.conf`（已关闭 `proxy_buffering`、`proxy_cache`）。

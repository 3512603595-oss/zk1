# DeepSeek 聊天页面 — 计划详细拆分（WBS）

- 日期：2026-12-23
- 依据文档：设计文档 `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`；实现计划 `docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md`
- 用途：把实现计划里的 15 个任务拆成**可逐项打勾的子任务**。执行时按编号顺序推进，每完成一条就把 `⬜` 改成 `✅`；每条子任务都有明确的产出与验收方式。
- 图例：⬜ 待办 ／ 🟨 进行中 ／ ✅ 已完成
- 拆分粒度：一个子任务 ≈ 一次可验证的操作（写一组测试 / 写一个模块 / 跑一次验证 / 一次提交）。测试一律**先写、先看它失败**（红灯），再实现，再跑绿（红-绿循环）。

---

## 1. 拆分原则与全局约束

1. 一个任务（Task）= 一条 `feature/*` 分支 = 一次「测试先行 → 实现 → 全套测试绿 → 提交 → push → `--no-ff` 合并回 `dev`」的闭环。
2. **绝不对 `main` 做 commit / push / merge**；`dev → main` 只走 GitHub PR（任务 15）。
3. 服务端不设默认 DeepSeek API Key；Key 由用户登录后自行填写（`users.api_key`，明文存储）。
4. 模型 ID 固定：`deepseek-flash`（界面名 `DeepSeek-V4.1-Flash`）、`deepseek-v4-pro`（界面名 `DeepSeek-V4-Pro`）；白名单 `ALLOWED_MODELS`。
5. 默认：深度思考关、联网搜索关、模型 `deepseek-flash`、会话标题 `新对话`。
6. 测试用 SQLite 内存库 + `FakeDeepSeekClient`；真实 Key 只放本地 `backend/.env`（已被 `.gitignore` 忽略）。
7. 端口：后端 8000；前端开发 5173（Vite proxy `/api` → `http://localhost:8000`）；compose 前端暴露 `3000`。
8. 提交信息：Conventional Commits + 中文描述。工作目录：仓库根 `deepseek-chat/`。后端解释器：`backend/.venv/Scripts/python.exe`。
9. 任务 8（上游契约实测）依赖用户提供真实 Key；若到执行时仍无 Key，**跳过执行、保留脚本**，最终在任务 15 的交付说明里标为待办。
10. 联网搜索暂定仅支持 `deepseek-flash`（任务 8 实测后再决定是否放开）。

---

## 2. 里程碑总览

| 里程碑 | 任务 | 内容 | 出口标准 |
|---|---|---|---|
| M0 前置准备 | 0.x | 用户配合项 + 已完成的仓库准备 | 保护已设、Key 到位（或明确延后） |
| M1 后端基础 | 任务 1–3 | 脚手架 → 模型+认证 → 会话 | pytest 全绿，三个 feature 分支已并入 dev |
| M2 后端核心 | 任务 4–7 | 上游客户端/解析器 → 聊天 SSE → 联网搜索 → 余额/Key | pytest 全绿；SSE 端点可用 |
| M3 上游实测 | 任务 8 | 用真实 Key 验证 v4 Pro 联网、空 `reasoning_content` 回传 | 结论回填设计文档 §10.4 |
| M4 前端 | 任务 9–13 | 脚手架+登录 → 会话页 → 流式+Markdown+思考 → 联网搜索 → 模型/余额/Key | `npm test` + `npm run build` 通过，浏览器手测通过 |
| M5 容器化 | 任务 14 | Dockerfile ×2、nginx、compose 三容器、README | `docker compose up -d --build` 三容器正常 |
| M6 验收交付 | 任务 15 | 回归、修复、PR、合并、核对保护 | main 经 PR 合并，README 验收表全绿 |

---

## 3. 跨任务接口契约（先定死的名字）

### 3.1 数据库表（规格 §7）

| 表 | 字段（关键） |
|---|---|
| `users` | id INT PK；username VARCHAR(50) UNIQUE；password_hash VARCHAR(255) NULL；api_key VARCHAR(255) NULL UNIQUE；created_at / updated_at |
| `conversations` | id BIGINT PK；user_id INT FK→users ON DELETE CASCADE；title VARCHAR(200) 默认 `新对话`；model VARCHAR(50) 默认 `deepseek-flash`；created_at / updated_at（index） |
| `messages` | id BIGINT PK；conversation_id BIGINT FK→conversations ON DELETE CASCADE；role；content LONGTEXT；reasoning_content LONGTEXT；final_reasoning LONGTEXT；server_tool_calls JSON；annotations JSON；model；thinking_enabled；web_search_enabled；status（`done`/`stopped`/`error`）；finish_reason；created_at |

> SQLite 兼容写法：主键用 `BigInteger().with_variant(Integer, "sqlite")`；长文本用 `Text().with_variant(LONGTEXT, "mysql")`；SQLite 连接执行 `PRAGMA foreign_keys=ON`。

### 3.2 REST API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | `{status:"ok", database:"ok"}` |
| GET | `/api/models` | 两个模型的 `{id, name, description}` |
| POST | `/api/auth/register` | `{username, password}` → `TokenResponse` |
| POST | `/api/auth/login` | `{username, password}` → `TokenResponse` |
| POST | `/api/auth/login-by-key` | `{api_key}` → `TokenResponse + created` |
| GET | `/api/auth/me` | `UserOut` |
| GET / POST | `/api/conversations` | 列表（`updated_at desc, id desc`）／创建 |
| PATCH / DELETE | `/api/conversations/{id}` | 重命名 `{title}` ／删除（级联） |
| GET | `/api/conversations/{id}/messages` | `{conversation, messages}` |
| POST | `/api/chat/stream` | SSE（见 3.3） |
| GET | `/api/user/balance` | `BalanceOut` |
| PUT | `/api/user/api-key` | `{api_key}` → `BalanceOut` |

错误格式：`{"detail": {"code": "...", "message": "中文提示"}}`（422 校验错误沿用 FastAPI 默认格式）。

### 3.3 自定义 SSE 事件（规格 §9）

| event | data |
|---|---|
| `meta` | `{conversation_id, user_message_id, regenerate}` |
| `reasoning` | `{delta}` |
| `content` | `{delta}` |
| `search` | `{type: step_reasoning_done, step}` 或 `{type: call_started|call_completed, step, call}` |
| `done` | `{assistant_message_id, conversation_id, title, finish_reason, annotations, usage}` |
| `error` | `{code, message, assistant_message_id?}` |

格式：`event: <type>\ndata: <JSON>\n\n`；`meta` 最先、`done` 或 `error` 最后；响应头 `Cache-Control: no-cache`、`X-Accel-Buffering: no`。

### 3.4 错误码与文案（测试断言用）

| code | HTTP | message |
|---|---|---|
| `UNAUTHORIZED` | 401 | 请先登录 / 登录已过期，请重新登录 |
| `USERNAME_TAKEN` | 409 | 用户名已存在 |
| `INVALID_CREDENTIALS` | 401 | 用户名或密码错误 |
| `CONVERSATION_NOT_FOUND` | 404 | 会话不存在 |
| `INVALID_MODEL` | 400 | 不支持的模型 |
| `API_KEY_NOT_SET` | 400 | 请先在左下角「更换 API Key」中填写你的 DeepSeek API Key |
| `MESSAGE_EMPTY` | 400 | 消息内容不能为空 |
| `MESSAGE_TOO_LONG` | 400 | 消息过长（最多 8000 字） |
| `WEB_SEARCH_REQUIRES_FLASH` | 400 | 联网搜索仅支持 DeepSeek-V4.1-Flash 模型 |
| `REGENERATE_UNAVAILABLE` | 400 | 没有可重新生成的回答 |
| `API_KEY_INVALID` | 400 | API Key 无效，请检查后重试（登录接口：API Key 无效或已过期） |
| `API_KEY_IN_USE` | 409 | 该 API Key 已被其他账号绑定 |
| `UPSTREAM_ERROR` | 502 | DeepSeek 服务暂时不可用，请稍后重试（余额：余额查询失败…） |
| SSE `error` 映射 | — | 401/403 `API_KEY_INVALID`；402 `INSUFFICIENT_BALANCE`；429 `RATE_LIMITED`；400 `UPSTREAM_BAD_REQUEST`；其余 `UPSTREAM_ERROR` |

### 3.5 前端类型与工具函数（TS）

- `types.ts`：`User`、`TokenResponse`、`LoginByKeyResponse`、`ModelId`、`Conversation`、`Message`、`Citation`、`BalanceInfo`、`ChatStreamRequest`、`SearchEvent`、`ToolCall`、`Source`。
- `api/client.ts`：`ApiError`、`parseErrorResponse`、`getToken/setToken`、`apiRequest`。
- `core` 工具：`utils/format.ts::formatBalanceText`、`utils/sse.ts::createSSEParser`、`utils/searchEvents.ts::{searchEventsFromServerToolCalls, collectSources, getSourcesForMessage}`、`utils/citations.ts::{insertCitationMarkers, citationLinks}`。
- 模型常量：`MODELS = [{ id: "deepseek-flash", name: "DeepSeek-V4.1-Flash", ... }, { id: "deepseek-v4-pro", name: "DeepSeek-V4-Pro", ... }]`。
- localStorage 键：`ds_token`；全局事件：`auth:unauthorized`。

---

## 4. 阶段 0：前置准备（不写代码，用户配合项）

| 编号 | 内容 | 负责 | 状态 |
|---|---|---|---|
| 0.1 | 用户在 GitHub 网页设置 main 分支保护：Require a pull request before merging、Do not allow bypassing（enforce admins）、关闭 Allow deletions 与 Allow force pushes | 用户 | ⬜ |
| 0.2 | 用户提供测试用 DeepSeek API Key（写入本地 `backend/.env` 的 `DEEPSEEK_PROBE_API_KEY`，不入库） | 用户 | ⬜ |
| 0.3 | 重启电脑一次，使 WSL2 / Docker Desktop 生效（任务 14 验证前完成即可） | 用户 | ⬜ |
| 0.4 | 本机 MySQL 5.7 已启动（root/root），已建 `deepseek_chat` 库（utf8mb4） | 已完成 | ✅ |
| 0.5 | GitHub 仓库已建、已 clone 到 `deepseek-chat/`；`dev` 分支已建并推送；设计文档、计划文档已合入 dev | 已完成 | ✅ |

> 0.1 / 0.2 不阻塞任务 1–7 与 9–13；任务 8 需要 0.2，任务 15 需要 0.1 与 0.3。

---

## 5. 后端任务拆分（任务 1–8）

### 任务 1：后端脚手架与健康检查 ｜ 分支 `feature/backend-scaffold`

提交信息：`feat(backend): 初始化 FastAPI 脚手架与健康检查`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 1.1 | 建 venv 装依赖 | `backend/.venv`；`requirements.txt`（fastapi、uvicorn[standard]、sqlalchemy、pymysql、cryptography、pydantic-settings、PyJWT、bcrypt、httpx，固定版本）；`requirements-dev.txt`（pytest==x） | `pip freeze` 检查；pytest 可运行 | ✅ |
| 1.2 | 环境变量样例 | `backend/.env.example`：`DATABASE_URL`、`JWT_SECRET`、`JWT_EXPIRE_DAYS`、`DEEPSEEK_BASE_URL`、`CORS_ORIGINS`（占位值） | 无真实密钥 | ✅ |
| 1.3 | 写测试（红灯） | `tests/conftest.py`（环境变量指向 sqlite 内存库 + `client` fixture）；`tests/test_health.py::test_health_ok`（200 且 `{"status":"ok","database":"ok"}`） | pytest 失败 | ✅ |
| 1.4 | 配置层 | `app/config.py`：`Settings`（5 字段 + `cors_origin_list`）、`get_settings()`（lru_cache） | — | ✅ |
| 1.5 | 数据库层 | `app/database.py`：`Base`、`engine`（SQLite StaticPool、PRAGMA foreign_keys=ON）、`SessionLocal`、`get_db`、`init_db(retries=15, delay=2)` | — | ✅ |
| 1.6 | 错误与主应用 | `app/errors.py`（`ApiError` + 处理器）；`app/main.py`（lifespan→init_db、CORS、异常处理器、`GET /api/health`、`GET /api/models`） | `pytest -q` → `1 passed` | ✅ |
| 1.7 | 提交合并 | commit；push feature；`merge --no-ff` 回 dev；push dev | dev 有新 merge 提交 | ✅ |

### 任务 2：数据模型与账号认证 ｜ 分支 `feature/auth`

提交信息：`feat(auth): 实现数据模型、注册登录与 JWT 认证`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 2.1 | 写测试（红灯） | `tests/test_security.py`：hash/verify、None 哈希、token 往返、非法 token → None、mask；`tests/test_auth.py`：注册成功返回 token+user、重复用户名 409 `USERNAME_TAKEN`、用户名/密码校验 422、登录成功/密码错 401/未知用户 401、`/me` 200 与无 token/坏 token 401 | pytest 失败 | ✅ |
| 2.2 | conftest 扩充 | autouse `_clean_db`（每测清空表）；`auth_headers` 工厂 fixture | — | ✅ |
| 2.3 | 数据模型 | `app/models.py`：`User` / `Conversation` / `Message` 三表（字段见 3.1）；`BigId`、`LongText` 变体 | SQLite 建表成功 | ✅ |
| 2.4 | 安全工具与 Schema | `app/security.py`：`hash_password`、`verify_password`、`create_access_token`、`decode_access_token`、`mask_api_key`；`app/schemas.py`：`RegisterRequest`（用户名正则、密码 6–64 且 ≤72 字节）、`LoginRequest`、`UserOut`、`TokenResponse`、`serialize_user` | 单测通过 | ✅ |
| 2.5 | 依赖与认证路由 | `app/deps.py`：`bearer_scheme` + `get_current_user`；`app/routers/auth.py`：`POST /register`、`POST /login`、`GET /me`；`main.py` 注册路由 | 接口测试通过 | ✅ |
| 2.6 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ✅ |

### 任务 3：会话 CRUD ｜ 分支 `feature/conversations`

提交信息：`feat(conversations): 实现会话增删改查与消息历史接口`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 3.1 | 写测试（红灯） | `tests/test_conversations.py`（8 个）：默认创建、非法模型 400、列表只看自己且排序、重命名与空/超长标题 422、跨用户 404（patch/delete/messages）、删除级联、消息历史字段结构 | pytest 失败 | ✅ |
| 3.2 | Schema 追加 | `ConversationOut`、`ConversationCreate`、`ConversationUpdate`（strip 后 1–100 字）、`ConversationListOut`、`MessageOut`、`ConversationMessagesOut` | — | ✅ |
| 3.3 | 会话路由 | `app/routers/conversations.py`：`GET/POST /api/conversations`、`PATCH/DELETE /{id}`、`GET /{id}/messages`；全部做归属校验（404 `CONVERSATION_NOT_FOUND`）；`INVALID_MODEL`；`main.py` 注册 | 接口测试 | ✅ |
| 3.4 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ✅ |

### 任务 4：DeepSeek 客户端、流解析器与上下文构造 ｜ 分支 `feature/chat-core`

提交信息：`feat(chat): 实现 DeepSeek 流式客户端、SSE 解析器与上下文构造`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 4.1 | 写测试（红灯） | `tests/test_stream_parser.py`（format_sse、content/reasoning、final chunk 捕获 title/annotations/server_tool_calls/finish_reason/usage、空 chunk）；`tests/test_deepseek_client.py`（balance ok/401、stream 解析到 `[DONE]`、401、error chunk、`map_upstream_error` 5 类）；`tests/test_chat_builder.py`（上下文规则、final_reasoning、空 error 跳过、stopped 保留、标题回退 20 字） | pytest 失败 | ✅ |
| 4.2 | Stream parser | `app/services/stream_parser.py`：`format_sse(event, data)`；`ChatStreamAccumulator`（`content`、`reasoning_content`、`final_reasoning`、`title`、`annotations`、`server_tool_calls`、`finish_reason`、`usage`、`feed(chunk)`） | 单测通过 | ✅ |
| 4.3 | DeepSeek 客户端 | `app/services/deepseek.py`：`UpstreamHTTPError`、`UpstreamStreamError`、`map_upstream_error`、`_extract_error_message`、`DeepSeekClient(base_url, transport=None)` 的 `get_balance` / `stream_chat`（httpx，超时 connect 10 / read 600 / write 30 / pool 10） | 单测通过（MockTransport） | ✅ |
| 4.4 | 上下文构造 | `app/services/chat_builder.py`：`build_upstream_messages(messages, tools_enabled)`（规格 §10.3 规则）；`make_fallback_title(content, limit=20)` | 单测通过 | ✅ |
| 4.5 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ✅ |

### 任务 5：聊天 SSE 端点 ｜ 分支 `feature/chat-stream`

提交信息：`feat(chat): 实现聊天 SSE 流式端点与消息落库`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 5.1 | 写测试（红灯） | `tests/fakes.py`（`FakeDeepSeekClient`，记录 `probes`）；`tests/sse_helpers.py`（`read_sse`）；`tests/test_chat_stream.py`（10 个见计划：正常正文+标题、思考内容落库、回退标题与第二轮不带 title、上游 401 错误事件、校验错误、重新生成替换、无 assistant 可重生成 400、`finish_reason=length`、停止保存 partial、无内容停止不保存） | pytest 失败 | ✅ |
| 5.2 | Schema 与依赖 | `ChatStreamRequest`（conversation_id、content?、model?、thinking、regenerate）；`deps.get_deepseek_client` | — | ✅ |
| 5.3 | 流式服务 | `app/services/chat_service.py::run_chat_stream(...)`（精确签名见计划任务 5）：`meta` → 上游流转发（reasoning/content）→ `done`/`error`；`persist(status)` 落库 assistant 消息并更新会话（model/updated_at/标题）；`CancelledError`/`GeneratorExit` → 保存 `stopped`（无内容不保存） | — | ✅ |
| 5.4 | 聊天路由 | `app/routers/chat.py` `POST /api/chat/stream`：校验顺序与错误码（API_KEY_NOT_SET → CONVERSATION_NOT_FOUND → MESSAGE_EMPTY → MESSAGE_TOO_LONG → INVALID_MODEL）；普通发送与 regenerate 两分支；`build_upstream_messages(tools_enabled=False)`；`thinking` 映射；`title` 仅首轮；`StreamingResponse` + 响应头；`main.py` 注册 | 接口测试 | ✅ |
| 5.5 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ✅ |

### 任务 6：联网搜索与多轮工具回传 ｜ 分支 `feature/web-search`

提交信息：`feat(web-search): 接入联网搜索工具事件与多轮工具回传`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 6.1 | 写测试（红灯） | 追加 `test_stream_parser`（三种 `server_tool_event` 转发、`final_reasoning` 步进）；追加 `test_chat_builder`（tools 时无思考也带 `reasoning_content: ""`、无 `server_tool_calls` 键）；新建 `tests/test_web_search.py` 5 个（tools 声明+事件转发+落库、`WEB_SEARCH_REQUIRES_FLASH`、多轮 tools 回传、无 tools 仍带工具历史、v4-pro 无联网允许） | pytest 失败 | ⬜ |
| 6.2 | 累加器扩展 | `server_tool_event`：`step_reasoning_done` → 置 `_has_step_events` 并重置步进；`call_started`/`call_completed` → 产出 `search` 事件（含 `call`） | 单测通过 | ⬜ |
| 6.3 | 端点扩展 | `ChatStreamRequest.web_search`；`web_search` 且模型非 flash → 400 `WEB_SEARCH_REQUIRES_FLASH`；payload 加 `tools: [{"type":"deepseek_web_search"}]`；`build_upstream_messages(tools_enabled=web_search)`；`run_chat_stream(..., web_search)` 持久化 `web_search_enabled` | 接口测试 | ⬜ |
| 6.4 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ⬜ |

### 任务 7：余额、API Key 与 API Key 登录 ｜ 分支 `feature/user-api-key`

提交信息：`feat(user): 实现余额查询、API Key 绑定与 API Key 登录`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 7.1 | 写测试（红灯） | `tests/test_user_apikey.py`（9 个）：无 key 不调上游、绑定+余额+me 掩码、无效 key 400 不落库、网络错 502、已被他人绑定 409、余额查询 invalid 返回 valid=false、Key 登录已有账号、Key 登录自动建号 `user_`+sha8（无密码）、无效 Key 登录 400 | pytest 失败 | ⬜ |
| 7.2 | Schema 追加 | `ApiKeyUpdateRequest`、`BalanceOut`、`LoginByKeyRequest`、`LoginByKeyResponse` | — | ⬜ |
| 7.3 | 用户路由 | `app/routers/user.py`：`GET /api/user/balance`、`PUT /api/user/api-key`；`_parse_balance`（优先 CNY）；错误映射（401/403 → valid=false 或 400；其他上游/网络 → 502）；冲突 409；`main.py` 注册 | 接口测试 | ⬜ |
| 7.4 | API Key 登录 | `routers/auth.py` 追加 `POST /api/auth/login-by-key`：验证 Key → 查找或创建 `user_<sha256前8>`（`password_hash=None`）→ 返回 `created` | 接口测试 | ⬜ |
| 7.5 | 绿灯 + 提交合并 | `pytest -q` 全绿；commit；push；merge dev | 全绿 | ⬜ |

### 任务 8：上游契约实测（真实 Key）｜ 分支 `feature/upstream-probe`

提交信息：`docs(upstream): 回填 DeepSeek 上游契约实测结论`（如改代码则追加相应 `fix(...)` 提交）

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 8.1 | 探测脚本 | `backend/scripts/probe_upstream.py`：读 `DEEPSEEK_PROBE_API_KEY`（或 `.env`）；5 项探针并打印 JSON 摘要（余额；flash+思考流；flash+思考+联网的 `server_tool_event` / `server_tool_calls` / `annotations` 样例；v4 Pro+联网；带 tools 的第二轮历史） | 无 Key 时给出清晰提示 | ⬜ |
| 8.2 | 运行探针（需要 0.2） | 写入本地 `backend/.env`，运行 `.venv/Scripts/python.exe scripts/probe_upstream.py` | 5 项全部有输出、不崩溃 | ⬜ |
| 8.3 | 回填设计文档 §10.4 | 实测结果表：v4 Pro 是否支持 `deepseek_web_search`；带 tools 时空 `reasoning_content` 是否被接受；真实 chunk 结构样例 | 文档更新 | ⬜ |
| 8.4 | 按结论调整 | 若与暂定默认不同：调整 `routers/chat.py`、`chat_builder.py`、相关测试（及前端任务 12/13 的实现） | 全套测试绿 | ⬜ |
| 8.5 | 提交合并 | commit；push；merge dev。**没有 Key 时：跳过 8.2–8.5，在最终交付里标为待办** | — | ⬜ |

---

## 6. 前端任务拆分（任务 9–13）

### 任务 9：前端脚手架与登录注册 ｜ 分支 `feature/frontend-scaffold`

提交信息：`feat(frontend): 搭建 React 前端与登录注册页面`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 9.1 | 生成脚手架 | `npm create vite@latest frontend -- --template react-ts`；运行依赖：react-router-dom、react-markdown、remark-gfm、rehype-highlight、highlight.js、lucide-react；开发依赖：tailwindcss、@tailwindcss/vite、vitest | 目录与 package.json 就绪 | ⬜ |
| 9.2 | 工程配置 | `vite.config.ts`（react + tailwindcss 插件；proxy `/api`→`http://localhost:8000`；port 5173；`test.environment=node`）；package scripts（dev/build/test/preview）；`index.css`（`@import "tailwindcss"`、highlight github 样式、基础样式）；清理模板示例 | — | ⬜ |
| 9.3 | 写测试（红灯） | `src/api/__tests__/client.test.ts`：`parseErrorResponse`（`detail.code/message`；422 数组 → `VALIDATION_ERROR`） | `npm test` 失败 | ⬜ |
| 9.4 | 基础层 | `src/types.ts`（全部接口类型）；`src/api/client.ts`（`ApiError`、`parseErrorResponse`、token 存取、`apiRequest`、401 → 清 token + `auth:unauthorized` 事件、`auth` 选项）；`src/api/auth.ts`（register/login/loginByKey/fetchMe）；`src/context/AuthContext.tsx`；`src/components/Toast.tsx` | `npm test` 通过 | ⬜ |
| 9.5 | 页面与路由 | `LoginPage.tsx`（账号登录 / API Key 登录两 Tab、显示隐藏密码、loading、内联错误、去注册链接）；`RegisterPage.tsx`（前端校验：用户名 3–20 无空白、密码 6–64、两次一致）；`ChatPage.tsx` 最小占位（问候 + 用户名 + 退出）；`App.tsx` 路由守卫（PublicOnly / RequireAuth / `*` 重定向）；`main.tsx` 包裹 Provider | — | ⬜ |
| 9.6 | 验证 + 提交合并 | `npm test`、`npm run build` 通过；commit；push；merge dev | 通过 | ⬜ |

### 任务 10：聊天页骨架与会话管理 ｜ 分支 `feature/frontend-chat-shell`

提交信息：`feat(frontend): 实现聊天页布局与会话管理界面`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 10.1 | 写测试（红灯） | `src/utils/__tests__/format.test.ts`：`formatBalanceText` 三态（无 key / 失败 / `CNY 11.87`） | `npm test` 失败 | ⬜ |
| 10.2 | API + 工具 | `src/utils/format.ts`；`src/api/conversations.ts`（list/create/rename/delete/getConversationMessages）；`src/api/user.ts`（`getBalance`） | 测试通过 | ⬜ |
| 10.3 | 侧栏组件 | `Sidebar.tsx`（260px 浅灰、＋新建对话、列表滚动区、底部余额/用户名/退出）；`ConversationItem.tsx`（悬停编辑/删除图标、内联重命名 Enter/Esc/失焦、选中高亮、标题截断）；`ConfirmDialog.tsx` | — | ⬜ |
| 10.4 | ChatPage 会话管理 | 初始加载列表 + 余额；选择会话加载历史；新建（复用空「新对话」）；重命名；删除（确认框 + 若为当前会话清空）；空状态（「我是 DeepSeek，很高兴见到你！」）；消息列表先以纯文本渲染（user 气泡 / assistant 左对齐）；`refreshBalance()`；窄屏侧栏可折叠（<768px 汉堡按钮 + 遮罩） | — | ⬜ |
| 10.5 | 验证 + 提交合并 | `npm test`、`npm run build` 通过；commit；push；merge dev | 通过 | ⬜ |

### 任务 11：流式聊天、Markdown 渲染与深度思考 ｜ 分支 `feature/frontend-streaming`

提交信息：`feat(chat-ui): 实现 SSE 流式聊天、Markdown 渲染与深度思考`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 11.1 | 写测试（红灯） | `src/utils/__tests__/sse.test.ts`：跨 chunk 解析、单 chunk 多事件、CRLF + 多行 data + 坏 JSON 忽略、无空行尾部事件 `flush()` | `npm test` 失败 | ⬜ |
| 11.2 | SSE 与聊天 API | `src/utils/sse.ts`（`createSSEParser`）；`src/api/chat.ts`（`streamChat(body, handlers, signal)`：fetch + reader + 事件分发；`!res.ok` 抛 `parseErrorResponse`；支持 Abort） | sse 测试通过 | ⬜ |
| 11.3 | Markdown 与思考组件 | `MarkdownRenderer.tsx`（react-markdown + remark-gfm + rehype-highlight；`a` 新窗口；代码块语言标签 + 复制；表格横向滚动；`.md-content` 样式）；`ReasoningPanel.tsx`（思考中/已深度思考（用时 X 秒）、自动展开收起、灰色内容）；`ChatMessage.tsx`（用户气泡、助手消息、ReasoningPanel、流式占位、error 文案+重生成、stopped、length、content_filter、操作行复制/重新生成） | — | ⬜ |
| 11.4 | Composer | `Composer.tsx`：textarea 自动增高（≤160px）；Enter 发送 / Shift+Enter 换行 / 输入法组合保护；「深度思考」开关；发送/停止圆形按钮；`centerSlot`、`hint` 预留 | — | ⬜ |
| 11.5 | ChatPage 流式集成 | `send()`（无 key 时 toast；无会话先建会话；乐观追加 user+assistant 占位；事件更新：meta/reasoning/content/done/error）；`reasoningSeconds` 计时；`stop()`（abort → stopped，空内容移除占位）；`regenerate()`（仅最后一条 assistant）；切换/新建/删除会话前先 `stop()` 并等流结束；`onDone` 更新标题、置顶会话、`refreshBalance()`；自动滚动（仅在底部附近时跟随）；加载历史时 `setModel(conversation.model)` | — | ⬜ |
| 11.6 | 验证 + 提交合并 | `npm test`、`npm run build` 通过；启动后端 + `npm run dev` 手测：流式正文、Markdown、深度思考、停止、重新生成、复制；commit；push；merge dev | 通过 | ⬜ |

### 任务 12：联网搜索前端 ｜ 分支 `feature/frontend-search`

提交信息：`feat(search-ui): 实现联网搜索过程展示、引用与开关`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 12.1 | 写测试（红灯） | `src/utils/__tests__/searchEvents.test.ts`：flatten 事件顺序、sources 按 url 去重；`citations.test.ts`：码点位置插入、emoji 多字节、多个注释乱序、越界忽略 | `npm test` 失败 | ⬜ |
| 12.2 | 工具函数 | `src/utils/searchEvents.ts`：`searchEventsFromServerToolCalls`、`collectSources`（含 page）、`getSourcesForMessage`；`src/utils/citations.ts`：`insertCitationMarkers`（`[n](url)` 插在 end_index，URL 括号空格转义）、`citationLinks` | 测试通过 | ⬜ |
| 12.3 | 搜索 UI 与接入 | `SearchPanel.tsx`（call_started 行：搜索/打开网页/页内查找/阅读链接；call_completed 完成态与失败态；来源卡片去重、超 8 个展开）；`ChatMessage.tsx` 接入（SearchPanel、`insertCitationMarkers` 渲染正文、参考来源列表）；`Composer.tsx` 加「联网搜索」开关 + `webSearchDisabled` 禁用与提示；`ChatPage.tsx` 传 `web_search`、收集 `onSearch` 事件、v4 Pro 时强制关闭联网 | — | ⬜ |
| 12.4 | 验证 + 提交合并 | `npm test`、`npm run build` 通过；浏览器手测联网搜索（搜索过程、来源、引用、v4 Pro 禁用）；commit；push；merge dev | 通过 | ⬜ |

### 任务 13：模型切换、余额与更换 API Key 弹窗 ｜ 分支 `feature/frontend-model-apikey`

提交信息：`feat(frontend): 实现模型切换、余额展示与 API Key 弹窗`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 13.1 | API + 组件 | `src/api/user.ts` 追加 `updateApiKey`；`ModelSelector.tsx`（MODELS 两项、向上弹出菜单、当前项打勾、点击外部关闭、disabled）；`ApiKeyDialog.tsx`（当前掩码、密码型输入+显示隐藏、保存 loading、内联错误、toast「API Key 已保存」、`onSaved`、获取 Key 提示） | — | ⬜ |
| 13.2 | 接线 | Sidebar 加「更换 API Key」按钮；发送前无 `has_api_key` → 打开弹窗（替代仅 toast）；`onApiKeySaved` → `setBalance`；`handleModelChange`（v4 Pro 时关联网并提示）；切换会话恢复模型；Composer `centerSlot=<ModelSelector .../>` | — | ⬜ |
| 13.3 | 验证 + 提交合并 | `npm run build` 通过；浏览器手测模型切换、余额、设置/更换 Key（无效报错、有效保存）、API Key 登录；commit；push；merge dev | 通过 | ⬜ |

---

## 7. 容器化与交付任务拆分（任务 14–15）

### 任务 14：Docker 容器化、compose 与 README ｜ 分支 `feature/docker`

提交信息：`chore(docker): 添加前后端 Dockerfile、nginx 与 compose 三容器编排`

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 14.1 | 镜像文件 | `backend/Dockerfile`（python:3.11-slim、清华源、`uvicorn app.main:app --host 0.0.0.0 --port 8000`）；`backend/.dockerignore`；`frontend/Dockerfile`（node:20-alpine 构建 + nginx:alpine、npmmirror）；`frontend/nginx.conf`（`/api/`→`http://backend:8000`，`proxy_buffering off`、`proxy_cache off`、`proxy_read_timeout 600s`、SPA fallback）；`frontend/.dockerignore` | 静态检查 | ⬜ |
| 14.2 | Compose 与 env | `docker-compose.yml`（mysql:8.0 / backend / frontend 三服务；MySQL healthcheck；backend `depends_on: service_healthy`；frontend `3000:80`；volume `mysql_data`；MySQL 不映射宿主机端口）；根目录 `.env.example`（`MYSQL_ROOT_PASSWORD`/`MYSQL_PASSWORD`/`JWT_SECRET`） | `docker compose config -q` | ⬜ |
| 14.3 | README 重写 | 项目简介、功能、技术栈、架构、目录、本地开发步骤、Docker Compose 步骤、环境变量表、API Key 说明、gitflow、**评分点验收对照表** | 文档齐全 | ⬜ |
| 14.4 | 容器验证（需 0.3 重启后） | `docker compose up -d --build`；`docker compose ps` 三容器 healthy；`curl http://localhost:3000/api/health`；`curl -o /dev/null -w "%{http_code}" http://localhost:3000/` → 200；注册 + 聊天 SSE curl 验证 nginx 不缓冲 | 全通过（未就绪则记入任务 15） | ⬜ |
| 14.5 | 提交合并 | commit；push；merge dev | — | ⬜ |

### 任务 15：验收走查、缺陷修复与 PR 合并（分支：每个缺陷 `feature/fix-<topic>`）

| 编号 | 子任务 | 产出 / 具体内容 | 验收方式 | 状态 |
|---|---|---|---|---|
| 15.1 | 后端回归 | `cd backend && .venv/Scripts/python.exe -m pytest -q` | 全绿 | ⬜ |
| 15.2 | 前端回归 | `cd frontend && npm test && npm run build` | 通过 | ⬜ |
| 15.3 | 手工验收（对照设计文档 §15） | 注册→自动登录→密码登录→API Key 登录；设置/更换 Key→余额；新建会话→发送（Markdown 流式）→深度思考→联网搜索→模型切换；重命名/删除/切换；复制/重生成/停止；刷新后历史恢复 | 逐项记录结果 | ⬜ |
| 15.4 | 缺陷修复 | 每个缺陷：新建 `feature/fix-<topic>` 分支 → 先补失败测试 → 修复 → 合回 dev；commit `fix(...): ...` | 回归全绿 | ⬜ |
| 15.5 | Docker 联调（需 0.3） | 任务 14 第 4 步子任务全部通过 | 通过 | ⬜ |
| 15.6 | push dev + 创建 PR | GitHub API `POST /repos/3512603595-oss/zk1/pulls`，head `dev` → base `main`，标题「feat: DeepSeek 聊天页面（dev → main）」，正文列功能与验证；确认 201 | PR 已创建 | ⬜ |
| 15.7 | 合并 PR | `PUT .../pulls/{number}/merge` `{"merge_method":"merge"}` → 200 merged | main 更新 | ⬜ |
| 15.8 | 核对 main 保护与分支 | `GET /branches/main/protection`（若 404 → 提醒用户按 0.1 设置）；远程存在 main/dev/feature/*；main 最新提交为 PR 的 merge commit；`git log --oneline --graph` 可追溯 | 记录核对结果 | ⬜ |
| 15.9 | 最终交付说明 | 报告：完成项、验收结果、启动方式、**待办**（真实 Key 实测如未做、main 保护、Docker 重启验证）；推送收尾改动 | 交付用户 | ⬜ |

---

## 8. 依赖关系与执行顺序

```
0.4 / 0.5 (已完成)
   │
   ├─ T1 ─▶ T2 ─▶ T3 ─▶ T4 ─▶ T5 ─▶ T6 ─▶ T7     （后端，必须顺序）
   │                                   │
   │                                   ├─▶ T8 ◀── 0.2（真实 Key）
   │
   └─ T9 ─▶ T10 ─▶ T11 ─▶ T12 ─▶ T13              （前端，必须顺序；依赖后端接口已存在）
                                  │
                                  ├─▶ T14 ◀── 0.3（重启后 Docker 可用）
                                  └─▶ T15 ◀── 0.1（main 保护）
```

- T9–T13 需要后端接口按计划就绪（T1–T7 已完成的前提下）。
- T8 可以在 T9–T13 期间等 Key；没有 Key 就顺延到 T15 之后补做。
- T14 的代码与文档可随时提交；容器验证需要重启电脑后的 Docker Desktop。
- T15 最后执行，依赖以上全部。

---

## 9. 风险与应对

| 风险 / 卡点 | 应对 |
|---|---|
| 真实 Key 未到位（0.2） | T8 跳过执行，保留脚本；在 T15 交付说明标为待办；不阻塞其余任务 |
| Docker 需重启（0.3） | T14 先完成文件与提交；重启后在 T14/15 做容器联调 |
| v4 Pro 是否支持联网、空 `reasoning_content` 回传未知 | T8 实测；在结论回来前按暂定默认（仅 Flash 联网）实现，实测不同再改 |
| 多轮工具字段导致上游 400 | T6 专门测试多轮回放；如实测异常按 T8 结论调整 `build_upstream_messages` |
| nginx 缓冲导致 SSE 不实时 | `nginx.conf` 关闭 `proxy_buffering`/`proxy_cache`，`proxy_read_timeout 600s`，并在 T14 用 `curl -N` 验证 |
| npm / pip 网络慢 | 前端用 npmmirror（`.npmrc`/Dockerfile），Docker 内 pip 用清华镜像 |
| main 保护由用户设置，可能忘记 | T15 用 API 核对 `protection`，404 则提醒用户；未设置时「提 PR 合并」仍可完成，但会明确告知 |
| 上下文被压缩后忘记进度 | 每完成一个子任务/任务即 commit + 勾选本表；git 历史可追溯每个任务 |

---

## 10. 执行约定

- 每完成一个任务：跑该任务的全套测试 → 提交（Conventional Commits + 中文）→ push feature → `merge --no-ff` 回 `dev` → push `dev`。
- 每完成一条子任务：把本文档对应行 `⬜` 改为 `✅`（随该任务的提交一起提交）。
- 修复缺陷一律开 `feature/fix-<topic>` 分支并先补测试。
- 任务 8 拿到 Key 后立即执行，并把结论回填设计文档 §10.4。
- 最终验收对照表写入 `README.md`，并在任务 15 的交付说明中同步给出。

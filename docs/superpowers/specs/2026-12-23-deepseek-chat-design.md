# DeepSeek 聊天页面 — 设计文档

- 日期：2026-12-23
- 状态：待实现
- 关联计划：`docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md`
- 仓库：https://github.com/3512603595-oss/zk1

## 1. 意图与背景

本项目是「2601A 第一周周考技能试题」的技能题：使用 vibe coding 的方式开发一套 **DeepSeek 的聊天页面**。评分由两部分组成：

- **开发规范（50 分）**：前后端项目初始化与配置（React / FastAPI / MySQL）、规格设计文件与计划文档、严格 gitflow（main / dev / feature）、远程仓库 main 保护与 PR 合并、前后端 Dockerfile、docker compose 三容器编排。
- **开发任务（50 分）**：运行正常无报错、登录注册、Markdown 流式渲染、深度思考、联网搜索、会话管理、模型切换（flash / v4 Pro）。

参考界面（试题文档第一张截图）的要点：

- 左侧栏：顶部「+ 新建对话」按钮；会话列表（如「昆明三天旅游规划」）；底部显示「余额：CNY 11.87」与「更换 API Key」。
- 主区域：助手回答为 Markdown 排版，回答下方有「复制」「重新生成」操作。
- 底部输入框：占位文字「给 DeepSeek 发送消息」；左下「深度思考」「联网搜索」两个开关；右下模型下拉（显示 `DeepSeek-V4.1-Flash`）与圆形发送按钮（↑）。

## 2. 目标、非目标、反目标

### 2.1 目标

1. 用户可注册、登录；也可使用 DeepSeek API Key 直接登录。
2. 登录后用户自行填写 / 更换自己的 DeepSeek API Key（无服务端默认 Key），并显示该 Key 的账户余额。
3. 完整会话管理：会话列表、新建会话、删除会话、为会话重命名。
4. 聊天基于 **SSE 流式输出**，回答实时渲染 Markdown。
5. 支持「深度思考」：流式展示思考过程（`reasoning_content`），可折叠。
6. 支持「联网搜索」：调用 DeepSeek 服务端联网搜索工具，展示搜索过程、来源与引用。
7. 用户可手动切换 `DeepSeek-V4.1-Flash` 与 `DeepSeek-V4-Pro` 两个模型。
8. 支持复制回答、重新生成；生成过程中可停止。
9. 严格遵循 gitflow；提供 Dockerfile 与 docker-compose（前端 + 后端 + MySQL 三容器）。
10. 交付规格设计文档、计划文档与 README。

### 2.2 非目标

- 不做多模态 / 文件上传 / 语音 / 图片输入（虽然 flash 支持图像，但本题不需要）。
- 不做邮箱验证、找回密码、第三方 OAuth 登录。
- 不做管理后台、计费充值、用量统计报表。
- 不做多语言、暗色主题（界面以浅色还原截图为主）。

### 2.3 反目标（技术上可行但会让项目算失败）

- 在 `main` 分支上直接提交、推送或强制推送。
- 用假数据 / 定时器模拟流式输出冒充真实 SSE。
- 把 API Key 明文写进代码或提交进仓库。
- 引入第三方搜索 API（官方已有 `deepseek_web_search`，无需额外 Key）。
- 跳过 feature 分支直接在 `dev` 上开发单个任务。

## 3. 约束

| 约束 | 说明 |
|---|---|
| 技术栈 | 前端 React；后端 FastAPI；数据库 MySQL |
| 远程仓库 | GitHub `3512603595-oss/zk1`，main 分支已有初始 README |
| Gitflow | main / dev / feature；main 禁止修改、提交、推送；每个 task 从 dev 新建 feature 分支，完成后合回 dev；最后推送 dev 并提 PR 合并 main |
| main 保护 | 远程 main 不允许删除、不允许直接推送，合并必须走 PR |
| API Key | 由用户登录后自行填写；支持用 API Key 直接登录；服务端不设默认 Key |
| 本地环境 | Windows 11；Node 20 / npm（npmmirror）；Git；phpstudy MySQL 5.7（root / root）；Docker Desktop 待安装 |
| 项目位置 | 仓库根目录 `deepseek-chat/`（位于试题文件夹内），试题 docx 不进入仓库 |
| 上游 API | DeepSeek 官方 `https://api.deepseek.com`，OpenAI 兼容 Chat Completions |

## 4. 实现方案

### 方案 A（选定）：后端代理 + 自研 React 前端

- 前端：React（Vite + TypeScript + Tailwind CSS + react-markdown）。
- 后端：FastAPI + SQLAlchemy + MySQL + JWT；后端调用 DeepSeek `/chat/completions`，把上游流式响应重新封装成自己的 SSE 事件协议推给前端。
- 深度思考：请求 `thinking: {"type": "enabled" | "disabled"}`，流式解析 `delta.reasoning_content`。
- 联网搜索：请求 `tools: [{"type": "deepseek_web_search"}]`（服务端工具，客户端不执行搜索），解析 `server_tool_event` 与最终 chunk 的 `annotations` / `server_tool_calls`。
- 余额：`GET /user/balance`；会话标题：首轮请求带 `title: {"enabled": true}`。
- 优点：全部考点覆盖；API Key 不落前端；UI 可还原参考截图；无第三方依赖。
- 代价：需要自行处理 SSE 解析/转发、多轮工具字段回传、流式 Markdown 渲染。

### 方案 B（淘汰）：前端直连 DeepSeek API

- 前端直接用用户 Key 请求 DeepSeek，后端只存账号与会话历史。
- 淘汰原因：API Key 暴露在浏览器与网络请求中；CORS 不可控；后端职责形同虚设；与「后端 FastAPI」要求不相称。

### 方案 C（淘汰）：现成聊天组件库 + 第三方搜索 API

- 如 Ant Design X 等组件库 + Tavily / Bocha 等第三方搜索。
- 淘汰原因：界面难以还原参考图；联网搜索还要额外申请 Key 与额度；依赖重、镜像大；而官方 API 已原生提供联网工具与深度思考。

**结论**：采用方案 A。用户已确认的技术约定：

- React 技术栈使用 Vite SPA（不用 Next.js）。
- API Key 由用户自行填写；支持 API Key 直接登录。
- 远程仓库为上述 GitHub 仓库；PR 由实现者通过 GitHub 完成。
- 本地 MySQL 使用 root / root；Docker Desktop 现在安装。

## 5. 架构总览

```
┌────────────────────────────┐        ┌────────────────────────────┐        ┌────────────────────┐
│  React SPA (Vite + TS)     │  HTTP  │  FastAPI 后端              │  HTTPS │  DeepSeek API      │
│  - 登录/注册/API Key 登录  │ ─────▶ │  - /api/auth/*             │ ─────▶ │  /chat/completions │
│  - 侧栏会话管理            │  /api  │  - /api/conversations/*    │  SSE   │  /user/balance     │
│  - 聊天区 + SSE 解析       │ ◀───── │  - /api/chat/stream (SSE)  │ ◀───── │                    │
│  - 流式 Markdown 渲染      │  SSE   │  - /api/user/*             │        └────────────────────┘
└────────────────────────────┘        └─────────────┬──────────────┘
                                                    │ SQLAlchemy
                                                    ▼
                                        ┌────────────────────┐
                                        │ MySQL              │
                                        │ users              │
                                        │ conversations      │
                                        │ messages           │
                                        └────────────────────┘
```

- 开发环境：Vite dev server `5173`（通过 Vite proxy 把 `/api` 代理到 `http://localhost:8000`），FastAPI `8000`，MySQL 本机 `3306`。
- 容器环境：`docker compose` 启动 `mysql`、`backend`、`frontend` 三个容器；`frontend` 的 nginx 提供静态页面并把 `/api/` 反代到 `backend:8000`（关闭代理缓冲以支持 SSE）；`frontend` 暴露宿主机 `3000` 端口。

## 6. 功能规格

### 6.1 注册 / 密码登录 / API Key 登录

- **注册**：用户名（3–20 字符，字母/数字/下划线/中文，不含空白）+ 密码（6–64 字符）+ 确认密码。用户名重复返回 409。密码使用 bcrypt 哈希。注册成功直接返回 JWT 并登录进入聊天页。
- **密码登录**：用户名 + 密码 → JWT；错误统一提示「用户名或密码错误」。
- **API Key 登录**：在登录页选择「API Key 登录」，粘贴 DeepSeek API Key：
  1. 后端用该 Key 调用 `GET /user/balance` 验证有效性；401/403 视为无效，提示「API Key 无效或已过期」。
  2. 若已有账号绑定了该 Key → 直接签发 JWT 登录。
  3. 若没有账号绑定该 Key → 自动创建一个账号（用户名自动生成，如 `user_` + Key 的 SHA-256 前 8 位；`password_hash` 为空），绑定该 Key 后签发 JWT。自动创建账号不能用用户名密码登录，只能继续用 API Key 登录。
- 登录态：JWT（HS256，`sub`=用户 id，有效期 7 天），前端存 `localStorage`；请求头 `Authorization: Bearer <token>`。未登录访问聊天页重定向 `/login`；已登录访问 `/login`、`/register` 重定向 `/`。
- 前端提供「退出登录」。

### 6.2 API Key 管理 与 余额

- 服务端**不设默认 API Key**；每个用户在自己的账号上绑定一把 DeepSeek API Key（`users.api_key`，明文存储 —— 调用上游 API 需要还原该 Key，这是考试场景的取舍）。
- 「更换 API Key」弹窗（入口在侧栏底部，文案沿用截图）：
  - 显示当前 Key 掩码（如 `sk-****a1b2`），输入新 Key 并保存。
  - 后端先调用 `/user/balance` 校验；无效 → 400；该 Key 已绑定到其他账号 → 409；成功则更新到当前用户。
- 侧栏底部显示「余额：CNY 11.87」：
  - 已绑定 Key：调用 `/user/balance`，取 CNY（无 CNY 则取第一条）的 `total_balance`，格式化为 `CNY 11.87`。
  - 未绑定 Key：显示「余额：未设置 API Key」；此时发送消息会被拒绝（见 6.4），前端自动弹出「更换 API Key」弹窗。
  - 余额查询失败/Key 失效：显示「余额：获取失败」，并在弹窗中提示重新填写。
- 每次聊天完成（`done`）后前端刷新一次余额。

### 6.3 会话管理

- 侧栏顶部「＋ 新建对话」：调用 `POST /api/conversations` 创建标题为「新对话」的会话并选中；若当前选中的会话本来就是空会话（无消息且标题为默认），则不再重复创建，直接聚焦输入框。
- 会话列表按 `updated_at` 倒序排列；选中项高亮；标题即会话标题。
- 重命名：列表项悬停出现编辑图标，点击后原位变成输入框（Enter 保存，Esc 取消，空标题不保存）；调用 `PATCH /api/conversations/{id}`。
- 删除：悬停出现删除图标，点击弹确认框（「删除后不可恢复」）；调用 `DELETE /api/conversations/{id}` 并级联删除消息；若删除的是当前会话，切回空状态（或列表下一个会话）。
- 自动标题：会话的首个请求携带 `title: {"enabled": true}`，上游在最后一个 chunk 的 `delta.title` 返回标题；若没有返回，则在首轮回答完成后取首条用户消息前 20 个字符（压缩空白）作为标题。之后可以手动重命名。
- 切换会话：调用 `GET /api/conversations/{id}/messages` 加载历史消息（含思考内容、引用、模型等），并恢复该会话的模型选择。

### 6.4 聊天与 SSE 流式输出

- 前端 `POST /api/chat/stream`（`fetch` + `ReadableStream`，因为要携带 Authorization 头并 POST）。
- 请求体：
  ```json
  {
    "conversation_id": 1,
    "content": "用户输入",
    "model": "deepseek-flash",
    "thinking": true,
    "web_search": false,
    "regenerate": false
  }
  ```
  `regenerate: true` 时忽略 `content`，使用最后一条 assistant 消息保存的 `model/thinking/web_search` 重新生成（后端删除该 assistant 消息后重放历史）。
- 校验（返回普通 JSON 错误，不进入流）：未登录 401；会话不存在/不属于当前用户 404；内容为空 400；`content` 超过 8000 字符 400；未绑定 API Key 400（`code = API_KEY_NOT_SET`）；`web_search=true` 且模型不是 `deepseek-flash` 时 400（`code = WEB_SEARCH_REQUIRES_FLASH`，见 10.4 的实测结论）。
- 处理流程：
  1. 插入用户消息，更新会话 `model`、`updated_at`。
  2. 从数据库读取该会话全部消息，按 10.3 规则拼装上游 `messages`。
  3. 构造上游请求：`model`、`messages`、`stream: true`、`thinking`；`web_search` 时加 `tools: [{"type": "deepseek_web_search"}]`；首轮加 `title: {"enabled": true}`。
  4. 用 `httpx.AsyncClient.stream` 读取上游 SSE，解析后即时转发为自定义 SSE 事件（见第 9 节）。
  5. 流结束（成功 / 上游错误 / 客户端断开）后落库 assistant 消息并更新会话。
- 生成过程中：
  - 发送按钮变为「停止」；点击后前端 `AbortController.abort()` 断开请求。后端检测到断开后把已生成的部分内容保存为 `status = "stopped"` 的 assistant 消息，前端保留已显示内容并可「重新生成」。
  - 无内容累加时（例如上游立刻报错），assistant 消息保存为空内容、`status = "error"`；前端不显示空气泡，只在错误位置显示错误提示与「重新生成」按钮；之后构造历史时跳过「空且 error」的 assistant 消息。
- 上游错误映射（SSE `error` 事件的 `message`）：
  - 401/403 → 「API Key 无效，请在左下角「更换 API Key」中更新」
  - 402 → 「DeepSeek 账户余额不足，请充值后重试」
  - 429 → 「请求过于频繁，请稍后再试」
  - 400 → 透出上游 `error.message`（截断到 300 字）
  - 5xx / 网络异常 → 「DeepSeek 服务暂时不可用，请稍后重试」
- 前端发送流程：乐观追加用户消息气泡与 assistant 占位气泡 → 接收事件刷新内容 → `done` 时用返回的 `assistant_message_id`、`title` 校正本地状态（会话标题、列表排序）→ `error` 时在占位气泡处显示错误。
- 复制：复制 assistant 消息的原始 Markdown 文本，成功后按钮短暂显示「已复制」。
- 重新生成：仅最后一条 assistant 消息显示可点击；点击后清空该气泡并重新流式接收。

### 6.5 深度思考

- 输入区「深度思考」开关（默认关闭）。开启时上游请求 `thinking: {"type": "enabled"}`，关闭时 `thinking: {"type": "disabled"}`（不能省略，因为上游默认开启）。
- 上游在 `delta.reasoning_content` 流式返回思考内容，在 `delta.content` 返回正文；两者可能先后/交错输出。
- 前端展示：
  - 在回答正文上方渲染可折叠的「深度思考」面板：思考进行中标题为「思考中…」且自动展开，实时渲染思考内容（Markdown/纯文本，灰色小字）；首个正文到达或生成结束后显示「已深度思考（用时 X 秒）」，默认自动折叠，点击可展开/收起。
  - 用时 = 从第一个 `reasoning` 事件到流结束（或首个正文到达）的秒数，取整。
- 历史消息：`messages.reasoning_content` 保存全部思考文本用于展示；`messages.final_reasoning` 保存最后一步思考用于回传（见 10.3）。

### 6.6 联网搜索

- 输入区「联网搜索」开关（默认关闭）。开启时上游请求携带 `tools: [{"type": "deepseek_web_search"}]`（仅 `deepseek-flash`，见 10.4）。
- 上游流式下发 `choice.server_tool_event`（与 `delta` 并列的扩展字段，一个 chunk 最多一个事件）：
  - `step_reasoning_done`：第 `step` 步思考结束（思考模式下出现）。
  - `call_started`：一步中发起调用，含 `call.action`（`search` 带 `queries`；`open_page` 带 `url`；`find_in_page` 带 `url`、`pattern`）与 `call.kind`。
  - `call_completed`：调用结束，含 `status`（`completed`/`failed`）以及 `sources`（搜索结果列表）、`page`（网页信息）或 `error`。
- 最后一个 chunk 的 `delta` 里一次性给出完整 `server_tool_calls` 与 `annotations`（`url_citation`，`start_index`/`end_index` 按 `content` 的 Unicode 码点计数）。
- 前端展示（回答正文上方，与深度思考面板并列）：
  - 搜索过程面板：每个调用列出状态行，例如「正在搜索：{queries}」→「已搜索：{queries} · N 个来源」；`open_page` 显示「打开网页：{title/url}」；`find_in_page` 显示「页内查找：{pattern}」。可折叠。
  - 来源卡片：来自 `call.sources` / `page`，显示标题（无标题用 URL）、站点名、url，点击新窗口打开。
  - 正文引用：利用 `annotations`，在 `content` 对应 `end_index` 处插入形如 `[1](url)` 的 Markdown 上标链接；回答下方列出「参考来源 [1] 标题 — 站点」。
- 多轮：带联网工具的历史消息需按 10.3 规则回传 `server_tool_calls`（以及 `reasoning_content`）。
- 深度思考 + 联网搜索同时开启时，工具以「深度思考搜索」方式工作（`kind = deep_search`），流程与上面一致。

### 6.7 Markdown 流式渲染

- 使用 `react-markdown` + `remark-gfm` + `rehype-highlight`（代码高亮）+ 自定义组件样式。
- 每收到 `content` 增量即更新消息文本并重新渲染；支持标题、列表、表格、引用、链接、行内代码、代码块（带语言标签与复制按钮）。
- 流式过程中不完整 Markdown 也要正常显示（react-markdown 容错，不需要等待闭合）。
- 复制按钮复制原始 Markdown 文本。
- 流式期间用户上滚查看历史时，不强制把滚动位置拉回底部（仅当用户原本就在底部附近时自动跟随）。

### 6.8 模型切换

- 输入区右下模型下拉，两项：
  - `DeepSeek-V4.1-Flash` → 上游 `deepseek-flash`（默认）
  - `DeepSeek-V4-Pro` → 上游 `deepseek-v4-pro`
- 下拉菜单向上弹出，显示名称与一句描述，当前项打勾。
- 选择结果保存到 `conversations.model`（随下一条消息由后端保存；切换会话时恢复为该会话保存的模型）。新建对话默认 `deepseek-flash`。
- 若当前模型为 `deepseek-v4-pro`，禁用「联网搜索」开关并提示「联网搜索仅支持 DeepSeek-V4.1-Flash」（依据 10.4 的实测结论，若实测 v4 Pro 可用则改为允许）。

### 6.9 页面与交互细节

- 路由：`/login`、`/register`、`/`（聊天页）。
- 登录/注册页：浅色背景，居中卡片；顶部 `deepseek` 字标（自绘文字 + 简单图形）；登录卡片内「账号登录 / API Key 登录」两个 Tab；底部「还没有账号？立即注册」。密码/Key 输入框支持显示/隐藏切换。按钮 loading 态、错误提示文案内联显示。
- 聊天页：
  - 侧栏宽约 260px，浅灰背景，右边框；会话列表可滚动；侧栏底部依次为「余额：CNY xx.xx」与「更换 API Key」、用户名 +「退出」。
  - 主区白色背景；空状态居中显示问候语与提示；消息列表最大宽度约 820px 居中；用户消息靠右浅色气泡，助手消息左对齐无气泡；助手消息底部操作行「复制」「重新生成」。
  - 底部输入卡片：圆角边框、自动增高 textarea（最多约 6 行）、Enter 发送 / Shift+Enter 换行（输入法组合中按 Enter 不发送）；左下两个开关；右下模型下拉 + 圆形发送按钮（空闲蓝色上箭头；流式中变为停止方块）。
  - 全局 toast 提示错误；删除会话有确认弹窗；更换 API Key 弹窗包含输入框、保存按钮、当前 Key 掩码与提示。
  - 窄屏（<768px）侧栏可折叠（顶栏汉堡按钮），不做复杂适配。

## 7. 数据库设计（MySQL）

数据库名 `deepseek_chat`，字符集 `utf8mb4`，排序规则 `utf8mb4_unicode_ci`。后端启动时用 SQLAlchemy `Base.metadata.create_all` 自动建表（容器启动时数据库等待就绪重试）。

### users

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INT | PK, AUTO_INCREMENT | |
| username | VARCHAR(50) | UNIQUE, NOT NULL | 登录名 |
| password_hash | VARCHAR(255) | NULL | bcrypt；API Key 自动创建的账号为 NULL |
| api_key | VARCHAR(191) | NULL, UNIQUE | DeepSeek API Key（明文，调用上游需要）。注：MySQL 5.7 + utf8mb4 的唯一索引键长上限为 767 字节，255 会报 1071 错误，191*4=764 可行 |
| created_at | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP | |
| updated_at | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | |

### conversations

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK, AUTO_INCREMENT | |
| user_id | INT | FK users.id ON DELETE CASCADE, INDEX | 归属用户 |
| title | VARCHAR(200) | NOT NULL, DEFAULT '新对话' | 会话标题 |
| model | VARCHAR(50) | NOT NULL, DEFAULT 'deepseek-flash' | 该会话最近使用的模型 |
| created_at | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP | |
| updated_at | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP, INDEX | 列表排序依据 |

### messages

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | BIGINT | PK, AUTO_INCREMENT | |
| conversation_id | BIGINT | FK conversations.id ON DELETE CASCADE, INDEX | |
| role | VARCHAR(16) | NOT NULL | `user` / `assistant` |
| content | LONGTEXT | NOT NULL | 正文（Markdown） |
| reasoning_content | LONGTEXT | NULL | 展示用：全部思考文本拼接 |
| final_reasoning | LONGTEXT | NULL | 回传用：最后一步思考 |
| server_tool_calls | JSON | NULL | 上游最终 `delta.server_tool_calls` 原样 |
| annotations | JSON | NULL | 上游最终 `delta.annotations` 原样 |
| model | VARCHAR(50) | NULL | 生成该回答的模型（assistant） |
| thinking_enabled | TINYINT(1) | NOT NULL, DEFAULT 0 | 该轮是否开启深度思考 |
| web_search_enabled | TINYINT(1) | NOT NULL, DEFAULT 0 | 该轮是否开启联网搜索 |
| status | VARCHAR(16) | NOT NULL, DEFAULT 'done' | `done` / `stopped` / `error` |
| finish_reason | VARCHAR(32) | NULL | `stop` / `length` / `content_filter` |
| created_at | DATETIME | NOT NULL, DEFAULT CURRENT_TIMESTAMP | |

> 说明：`content` / `reasoning_content` / `final_reasoning` 使用 MySQL `LONGTEXT`（长思考内容可能超过 64KB TEXT 上限），通过 SQLAlchemy `Text().with_variant(LONGTEXT, "mysql")` 定义，保证测试用 SQLite 也能建表。

## 8. 后端 REST API

所有接口前缀 `/api`。除 `/api/health`、`/api/auth/register`、`/api/auth/login`、`/api/auth/login-by-key`、`/api/models` 外均需 `Authorization: Bearer <JWT>`。错误统一格式：

```json
{ "detail": { "code": "ERROR_CODE", "message": "中文提示" } }
```

（FastAPI 默认 422 校验错误保留；前端做兜底提示。）

| 方法 | 路径 | 请求 | 响应 |
|---|---|---|---|
| GET | `/api/health` | — | `{status: "ok", database: "ok"}`（DB ping） |
| GET | `/api/models` | — | `{models: [{id, name, description}]}` |
| POST | `/api/auth/register` | `{username, password}` | `{access_token, token_type, user}` |
| POST | `/api/auth/login` | `{username, password}` | `{access_token, token_type, user}` |
| POST | `/api/auth/login-by-key` | `{api_key}` | `{access_token, token_type, user, created}` |
| GET | `/api/auth/me` | — | `user` |
| GET | `/api/conversations` | — | `{conversations: [{id, title, model, updated_at, created_at}]}` |
| POST | `/api/conversations` | `{model?}` | `conversation` |
| PATCH | `/api/conversations/{id}` | `{title}` | `conversation` |
| DELETE | `/api/conversations/{id}` | — | `{ok: true}` |
| GET | `/api/conversations/{id}/messages` | — | `{conversation, messages: [message]}` |
| POST | `/api/chat/stream` | 见 6.4 | `text/event-stream`（第 9 节） |
| GET | `/api/user/balance` | — | `{has_api_key, valid, is_available, currency, total_balance, granted_balance, topped_up_balance, masked_key, error?}` |
| PUT | `/api/user/api-key` | `{api_key}` | 同上（保存成功后返回最新余额信息） |

`user` 结构：`{id, username, has_api_key, api_key_masked}`（不返回明文 Key）。

`message` 结构：`{id, role, content, reasoning_content, server_tool_calls, annotations, model, thinking_enabled, web_search_enabled, status, finish_reason, created_at}`。

## 9. 自定义 SSE 事件协议

响应头：`Content-Type: text/event-stream; charset=utf-8`、`Cache-Control: no-cache`、`X-Accel-Buffering: no`。
每条事件格式：

```
event: <type>\n
data: <JSON 字符串，单行>\n
\n
```

| event | data | 时机 |
|---|---|---|
| `meta` | `{conversation_id, user_message_id, regenerate}` | 流开始，校验通过并完成用户消息落库后 |
| `reasoning` | `{delta: "..."}` | 思考文本增量 |
| `content` | `{delta: "..."}` | 正文增量 |
| `search` | `{type: "step_reasoning_done", step}` 或 `{type: "call_started", step, call}` 或 `{type: "call_completed", step, call}` | 转发上游 `server_tool_event`（`call` 为上游原样对象，含 `action` / `kind` / `status` / `sources` / `page` / `error`） |
| `done` | `{assistant_message_id, conversation_id, title, finish_reason, annotations, usage}` | 上游正常结束并落库后 |
| `error` | `{code, message, assistant_message_id?}` | 出错；流结束 |

约定：

- `meta` 一定最先发送；`done` 或 `error` 一定最后发送（客户端断开除外）。
- 前端解析器需处理 TCP 分片：维护字符串缓冲，按 `\n\n` 切分事件块，块内按行解析 `event:` 与 `data:`（多行 `data:` 拼接）。
- `error` 之后连接关闭。

## 10. DeepSeek 上游 API 映射

### 10.1 基础参数

- Base URL：`https://api.deepseek.com`（可由环境变量 `DEEPSEEK_BASE_URL` 覆盖，测试时指向 mock 服务）。
- `POST /chat/completions`，请求头 `Authorization: Bearer <用户的 API Key>`、`Content-Type: application/json`。
- 模型 ID：`deepseek-flash`（界面名 `DeepSeek-V4.1-Flash`）、`deepseek-v4-pro`（界面名 `DeepSeek-V4-Pro`）。
- 思考模式：`thinking: {"type": "enabled" | "disabled"}`（顶层字段；上游默认开启，所以关闭时必须显式传 `disabled`）。
- 联网工具：`tools: [{"type": "deepseek_web_search"}]`；不要传 `web_search_options` 或 `response_format`；`tool_choice` 不能指定该工具。
- 会话标题：`title: {"enabled": true}`，只在会话首轮请求携带（**仅 `deepseek-flash` 支持**，v4 Pro 携带会 400，见 10.4；v4 Pro 首轮用回退标题）；标题出现在最后一个 chunk 的 `delta.title`。

### 10.2 流式响应解析（`stream: true`）

逐行读取上游 SSE，`data: ` 开头；`data: [DONE]` 结束；每行 JSON 结构关注：

- `choices[0].delta.reasoning_content`：思考增量（字符串，可能为空）。
- `choices[0].delta.content`：正文增量（字符串，可能为空）。
- `choices[0].server_tool_event`：联网工具事件（`step_reasoning_done` / `call_started` / `call_completed`）。
- 含 `finish_reason` 的最后一个 chunk：`choices[0].delta` 中还可能带 `annotations`、`server_tool_calls`、`title`；顶层可能有 `usage`。
- `choices[0].finish_reason`：`stop`（正常）、`length`（超长截断）、`content_filter`（审核拒答，`content` 为空）。

### 10.3 多轮上下文与回传规则（关键）

- 历史 `user` 消息：`{role: "user", content}`。
- 历史 `assistant` 消息：
  - `content` 必传。
  - 若该消息有 `server_tool_calls`：原样回传 `server_tool_calls`；`reasoning_content` 传 `final_reasoning`。
  - 若该消息只有普通思考（无 `server_tool_calls`）：`reasoning_content` 传 `reasoning_content`；不回传 `server_tool_calls`。
  - **当前请求携带 `tools`（联网搜索开启）时**：所有历史 assistant 消息都必须包含 `reasoning_content` 字段（无思考内容则为空字符串 `""`）；此前开启了工具的轮次带 `server_tool_calls`。
  - **当前请求不携带 `tools`**：`reasoning_content` 可省略（上游会忽略）；如历史消息带 `server_tool_calls` 仍可原样回传。
  - 不回传 `status = "error"` 且 `content` 为空的消息；`status = "stopped"` 的部分回答按普通 assistant 消息回传。
- `annotations` 不需要回传。
- 不额外添加 system 提示词（保持与 DeepSeek 网页端一致；如后续需要可在服务端拼接，但不得写入数据库历史）。

### 10.4 需要实测确认的点（已于 2026-12-23 用真实 Key 实测，见下表）

实测脚本：`backend/scripts/probe_upstream.py`（Key 只放在本地 `backend/.env`，不入库）。

| 项目 | 实测结果 | 采取的行为 |
|---|---|---|
| `GET /user/balance` | 200，返回 `balance_infos`（CNY `total_balance` 等） | 余额接口直接解析 |
| `deepseek-flash` + `thinking: enabled` | 流式返回 `reasoning_content` 与 `content`；最终 chunk 带 `delta.title`（如「昆明一句话介绍」） | 按设计解析，首轮开启 `title` |
| `deepseek-flash` + `thinking: enabled` + `tools: [{"type":"deepseek_web_search"}]` | 进入「深度思考搜索」（`kind = deep_search`）；`server_tool_event` 依次为 `step_reasoning_done` → `call_started`（`action.type` 含 `search` / `open_page` / `find_in_page`）→ `call_completed`（带 `status`、`sources` 等）；最终 chunk `delta` 带完整 `server_tool_calls`（每步含 `reasoning_content` 与 `calls`）与 `annotations`（`url_citation`）；`message.reasoning_content` 等于最后一个 `step_reasoning_done` 之后的思考，且与各步 `reasoning_content` 之和等于全部流式思考 | 按设计实现，累加器的步进逻辑与实测一致 |
| `deepseek-v4-pro` + `tools: [{"type":"deepseek_web_search"}]` | **400**：`The server-side tool calls (deepseek_web_search, deepseek_read_url) and the title generation feature are unavailable for model deepseek-v4-pro. Please use deepseek-flash instead.` | **保持**「联网搜索仅支持 `deepseek-flash`」：前端选 v4 Pro 时禁用联网开关并提示；后端返回 400 `WEB_SEARCH_REQUIRES_FLASH` |
| `deepseek-v4-pro` + `title: {"enabled": true}` | **400**（同上错误：title 生成也不支持 v4 Pro） | **仅对 `deepseek-flash` 发送 `title`**；v4 Pro 首轮不传 title，用 `make_fallback_title`（首条用户消息前 20 字）回退标题；测试 `test_web_search.py::test_v4_pro_first_turn_omits_title_and_falls_back` |
| 带 `tools` 多轮：历史 assistant 回传 `reasoning_content`（最后一步）+ `server_tool_calls` | **200**，正常继续联网问答 | `build_upstream_messages` 规则保持不变 |
| 带 `tools` 多轮：历史 assistant 的 `reasoning_content: ""`（未开启思考的轮次） | **200**，被接受 | 带 `tools` 时对所有历史 assistant 恒带 `reasoning_content`（无思考为 `""`）的规则成立 |

## 11. 前端设计

### 11.1 目录结构（计划）

```
frontend/
├─ src/
│  ├─ main.tsx / App.tsx / index.css
│  ├─ api/ (client.ts, auth.ts, conversations.ts, chat.ts, user.ts)
│  ├─ context/AuthContext.tsx
│  ├─ hooks/ (useChat.ts, useAutoScroll.ts ...)
│  ├─ pages/ (LoginPage.tsx, RegisterPage.tsx, ChatPage.tsx)
│  ├─ components/
│  │  ├─ Sidebar.tsx / ConversationItem.tsx / ConfirmDialog.tsx
│  │  ├─ ChatMessage.tsx / MarkdownRenderer.tsx / ReasoningPanel.tsx
│  │  ├─ SearchPanel.tsx / Composer.tsx / ModelSelector.tsx
│  │  ├─ ApiKeyDialog.tsx / Toast.tsx
│  ├─ utils/ (sse.ts, markdown.ts, citations.ts, format.ts)
│  └─ types.ts
├─ index.html, vite.config.ts, tailwind.config.js, tsconfig.json, package.json
├─ nginx.conf, Dockerfile, .dockerignore
```

### 11.2 状态与数据流

- `AuthContext`：`token`、`user`、`login/logout`、`refreshMe`；启动时若有 token 调 `/api/auth/me`，401 则清除并跳转登录。
- `ChatPage` 持有：会话列表、当前会话 id、消息列表、流式状态（`streamingMessageId`、`AbortController`）、输入区状态（`model`、`thinking`、`webSearch`、`input`）、弹窗状态。
- 发送消息（`useChat` / `chat.ts`）：
  1. 校验有 Key；无 Key 打开 `ApiKeyDialog` 提示。
  2. `POST /api/chat/stream`，读取流 → 按事件类型更新占位 assistant 消息对象：
     - `meta`：记录服务端 `user_message_id`。
     - `reasoning`：追加 `reasoning_content`。
     - `content`：追加 `content`。
     - `search`：追加/更新 `searchEvents` 列表。
     - `done`：写入 `id`、`annotations`、`status`、`finish_reason`，更新会话标题与列表排序，刷新余额。
     - `error`：标记失败并显示错误文案。
  3. `AbortController` 用于停止生成。
- 接口封装：`client.ts` 统一拼 `/api` 前缀、附 token、解析错误 JSON（`detail.code/message`）、401 时清理登录态并跳 `/login`。

### 11.3 样式

- 用 Tailwind CSS（v3 或 v4 均可，实现时按稳定配置）+ 少量自定义 CSS 变量；主色 `#4d6bfe`（DeepSeek 蓝），用户气泡浅蓝 `#eff6ff` 类似色，侧栏浅灰 `#f9fafb`。
- 字体使用系统中文字体栈 + `-apple-system`；代码块高亮引入 `highlight.js` 样式（github）。
- 关键视觉对齐截图：侧栏结构、输入框卡片、两个开关胶囊、模型下拉、圆形发送按钮、助手消息下方「复制 重新生成」。

## 12. Docker 与部署

### 12.1 backend/Dockerfile

- `python:3.11-slim`；复制 `requirements.txt` 后 `pip install --no-cache-dir -r requirements.txt`（可加 `-i https://pypi.tuna.tsinghua.edu.cn/simple` 加速）；复制源码；`EXPOSE 8000`；`CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]`。

### 12.2 frontend/Dockerfile

- 多阶段：`node:20-alpine` 中 `npm ci`（或 `npm install`，配置 npmmirror 源）→ `npm run build`；`nginx:alpine` 复制 `dist` 与 `nginx.conf`；`EXPOSE 80`。

### 12.3 frontend/nginx.conf

- SPA 回退：`location / { try_files $uri $uri/ /index.html; }`
- `/api/` 反代到 `http://backend:8000`（保留路径），设置 `proxy_http_version 1.1`、`proxy_buffering off`、`proxy_cache off`、`proxy_read_timeout 600s`、转发 Host 等头，保证 SSE 实时输出。

### 12.4 docker-compose.yml（三容器）

| service | 镜像 / 构建 | 说明 |
|---|---|---|
| `mysql` | `mysql:8.0` | 环境变量：`MYSQL_ROOT_PASSWORD`、`MYSQL_DATABASE=deepseek_chat`、`MYSQL_USER=deepseek`、`MYSQL_PASSWORD`；volume `mysql_data:/var/lib/mysql`；healthcheck `mysqladmin ping`；不映射宿主机端口（避免与本机 3306 冲突） |
| `backend` | 构建 `./backend` | 环境变量：`DATABASE_URL=mysql+pymysql://deepseek:<pwd>@mysql:3306/deepseek_chat?charset=utf8mb4`、`JWT_SECRET`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`；`depends_on: mysql (condition: service_healthy)`；healthcheck 访问 `/api/health` |
| `frontend` | 构建 `./frontend` | `ports: "3000:80"`；`depends_on: backend` |

- 环境变量通过仓库根 `.env`（从 `.env.example` 复制）注入 compose，`.env` 不入库。
- 启动命令：`docker compose up -d --build`，浏览器访问 `http://localhost:3000`。
- 后端启动时对数据库连接做重试（若干次、间隔 2 秒），随后 `create_all`。

## 13. Gitflow 规范 与 Agent 规则

- `main`：仅通过 PR 合并；**禁止直接 commit / push / force push / 删除**。远程已配置保护（要求 PR、禁止删除、禁止强推、管理员同样受限）。
- `dev`：集成分支。每个任务从最新 `dev` 新建 `feature/<topic>` 分支；完成后用 `--no-ff` 合并回 `dev`（保留 merge commit 证据），并推送 `dev` 与 feature 分支到 `origin`。
- `feature/<topic>`：一次只做一件事；命名见计划文档的分支任务表。
- 提交信息：Conventional Commits + 中文描述，如 `feat(auth): 实现注册登录接口`、`fix(chat): 修复停止生成后状态未落库`、`docs: 添加设计文档`、`chore(docker): 添加 compose 编排`。
- 最终：推送 `dev` → 在 GitHub 创建 `dev → main` 的 PR（标题与正文说明功能与验证）→ 合并。
- 仓库内 `docs/GITFLOW.md` 与 `CLAUDE.md` 写明上述规则，要求 Agent 每次开工前阅读并严格遵守。

## 14. 错误处理与边界清单

- 未登录/令牌过期：前端自动跳登录；后端 401。
- 未绑定 Key 时发送消息：后端 400 `API_KEY_NOT_SET`；前端打开「更换 API Key」弹窗。
- Key 无效（上游 401）：聊天错误提示 + 余额显示获取失败；提示更换 Key。
- 余额不足（402）、限流（429）、上游 5xx：对应中文错误提示，可重新生成。
- 空输入 / 全空白：发送按钮禁用；后端 400。
- 生成中切换会话 / 新建会话：先停止当前生成（abort）再切换。
- 生成中刷新页面：已落库的消息保留（未完成的是停止状态部分内容）；前端重新加载历史。
- 删除当前会话：清空聊天区回到空状态。
- 重命名空标题：不提交。
- `finish_reason = length`：保留内容并在消息下方提示「回答已达长度上限」。
- `finish_reason = content_filter`：显示「内容被安全策略拦截」，保留已返回的搜索过程信息（若有）。
- SQL 注入 / XSS：全部走 ORM；Markdown 渲染禁用原始 HTML（react-markdown 默认不解析 HTML）。
- 并发归属校验：所有会话/消息操作都校验 `user_id` 属于当前用户。

## 15. 验收标准（对照评分表）

**开发规范（50 分）**

| 评分点 | 验收方式 |
|---|---|
| React / FastAPI / MySQL 初始化与配置（5） | 目录结构、依赖、`.env.example`、可启动 |
| 规格设计文件、计划文档（5） | `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`、`docs/superpowers/plans/2026-12-23-deepseek-chat-plan.md` |
| gitflow（10） | `git log --graph` 可见 main ← dev ← feature/*，main 无直接提交；远程存在 dev 与 feature 分支 |
| 推送 dev + PR 合并 main（10） | GitHub 上有已合并的 `dev → main` PR |
| 远程 main 保护（5） | GitHub 分支保护：Require PR、禁止删除、禁止强推、enforce admins |
| Docker 容器化（5） | `backend/Dockerfile`、`frontend/Dockerfile` |
| Docker compose 三容器（5） | `docker-compose.yml` 含 mysql/backend/frontend；`docker compose up -d --build` 后三容器正常，http://localhost:3000 可用 |

**开发任务（50 分）**

| 评分点 | 验收方式 |
|---|---|
| 运行正常无报错无 bug（5） | 全流程手动验证 + 后端测试通过 + 浏览器控制台无报错 |
| 登录、注册（10） | 注册新用户 → 自动登录；退出 → 密码登录；API Key 登录（新 Key 自动建号 / 已绑定直接登录） |
| Markdown 流式渲染（5） | 回答包含标题/列表/表格/代码块，随流式逐步渲染，代码高亮 |
| 深度思考（10） | 开启后出现思考面板，流式展示 `reasoning_content`，可折叠，显示用时；关闭后无思考 |
| 联网搜索（10） | 开启后出现搜索过程与来源、正文引用；多轮追问不报错 |
| 会话管理（5） | 新建、列表、切换、重命名、删除（含级联）均正常；标题自动生成 |
| 模型切换（5） | 下拉切换 Flash / V4-Pro，请求使用对应模型 ID，切换会话恢复模型 |

## 16. 留给建造者的决定

- 具体 Tailwind 版本与配置细节、组件拆分粒度、图标选用（内联 SVG 或 `lucide-react` 均可）。
- 前端状态组织方式（Context / 自定义 hooks），不必引入 Redux 等重型库。
- 后端测试框架与覆盖范围（推荐 pytest + SQLite 内存库 + Mock 上游；至少覆盖认证、会话归属、SSE 解析核心函数）。
- 依赖小版本锁定策略。
- 从 design 到实现的目录细节，只要与本文档一致即可。

## 17. 建造者检查后的决定与环境安排

| 事项 | 决定 |
|---|---|
| 真实 API Key | 由用户提供一把测试用 DeepSeek API Key（只写入本地 `backend/.env`，已被 `.gitignore` 忽略，不提交仓库），用于 §10.4 实测与端到端联调；未拿到前用 Mock 上游 + 自动测试推进，不阻塞开发 |
| Docker 环境 | Docker Desktop 4.103 已通过 winget 安装（WSL2 后端）；VirtualMachinePlatform 与 WSL 功能已启用、WSL 3.0.5 已安装；**需要重启一次电脑**后启动 Docker Desktop 并执行 `docker compose up -d --build` 做容器联调 |
| PR 创建与合并 | 使用本机已保存的 GitHub HTTPS 凭证（`3512603595-oss`，具备 repo 权限）通过 git push + GitHub REST API 创建 `dev → main` PR 并合并 |
| main 分支保护 | 由用户在 GitHub 网页设置：Require a pull request before merging、Do not allow bypassing（enforce admins）、关闭 Allow deletions 与 Allow force pushes |
| 上游契约实测 | 拿到 Key 后作为独立任务执行：验证 v4 Pro + `deepseek_web_search`、带 tools 时空 `reasoning_content` 回传；采集真实 chunk 样例；结论回填本文档 §10.4 与对应代码 |

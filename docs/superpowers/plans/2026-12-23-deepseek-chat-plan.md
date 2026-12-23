# DeepSeek 聊天页面 实现计划

> **面向 AI 代理的工作者：** 必需子技能：使用 subagent-driven-development（推荐）或 executing-plans 逐任务实现此计划。步骤使用复选框（`- [ ]`）语法来跟踪进度。

**目标：** 构建一个可用的 DeepSeek 风格聊天页面（React 前端 + FastAPI 后端 + MySQL + Docker Compose），满足周考全部功能与规范要求。

**架构：** 前端 React SPA（Vite + TS + Tailwind）通过 `/api` 调用 FastAPI；FastAPI 用 SQLAlchemy 访问 MySQL，并用 httpx 代理 DeepSeek 官方 `/chat/completions` 流式接口，重封装为自定义 SSE 事件；docker compose 编排 mysql / backend / frontend 三容器。

**技术栈：** React 19 + Vite + TypeScript + Tailwind CSS v4 + react-markdown；FastAPI + SQLAlchemy 2 + PyMySQL + PyJWT + bcrypt + httpx；MySQL 5.7（本地）/ 8.0（compose）；Docker Compose。

**规格：** `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`（执行者必须与计划一起阅读；计划中提到「见规格 §x」即指该文档章节）

## 全局约束

- 所有开发走 gitflow：每个任务开始前 `git checkout dev && git pull origin dev && git checkout -b feature/<name>`；完成后 `git push -u origin feature/<name>` → `git checkout dev` → `git merge --no-ff feature/<name>` → `git push origin dev`（见 `docs/GITFLOW.md`）。
- **禁止在任何情况下对 `main` 执行 commit / push / merge 本地操作**；`dev → main` 只通过 GitHub PR。
- 服务端不设默认 DeepSeek API Key；Key 由用户登录后自行填写（`users.api_key`，明文存储）。
- 上游模型 ID 固定：`deepseek-flash`（界面名 `DeepSeek-V4.1-Flash`）、`deepseek-v4-pro`（界面名 `DeepSeek-V4-Pro`）；模型白名单常量 `ALLOWED_MODELS = ("deepseek-flash", "deepseek-v4-pro")`。
- 默认：深度思考关、联网搜索关、模型 `deepseek-flash`、会话标题 `新对话`。
- 服务端测试：SQLite 内存库（`sqlite+pysqlite:///:memory:`，StaticPool）+ FastAPI 依赖覆盖 `FakeDeepSeekClient`；真实 Key 只放本地 `backend/.env`（已被 `.gitignore` 忽略），绝不入库。
- 后端端口 8000，前端开发 5173（Vite proxy `/api` → `http://localhost:8000`），compose 前端暴露宿主机 3000。
- 提交信息 Conventional Commits + 中文描述（如 `feat(auth): 实现注册登录接口`）。
- 工作目录：仓库根 `deepseek-chat/`（后文路径均相对仓库根）。后端 Python 用 `backend/.venv/Scripts/python.exe`（Git Bash 下）。
- 联网搜索暂定仅支持 `deepseek-flash`（任务 8 实测后按结论调整）。
- 任务顺序执行，每个任务结束时把该任务的复选框勾上并 commit。

## 审查重点（Review Focus）

1. **客户端中途断开（停止生成）**：已生成的部分内容必须落库为 `status="stopped"`，无内容时不产生空气泡消息 —— 任务 5 `test_chat_stream_stop_saves_partial_assistant`、`test_chat_stream_stop_before_any_content_saves_nothing`。
2. **联网搜索开启时的多轮对话**：历史 assistant 消息必须带 `reasoning_content`（无则 `""`）与 `server_tool_calls`（如有），否则上游 400 —— 任务 6 `test_multi_turn_with_tools_replays_reasoning_and_server_tool_calls`、`test_multi_turn_without_tools_still_sends_tool_history`。
3. **上游错误（401/402/429/400/5xx/网络）**：转成 SSE `error` 事件与中文提示，不留半截脏状态 —— 任务 5 `test_chat_stream_upstream_401_emits_error_event`、任务 7 `test_put_api_key_*`。
4. **跨用户越权**：访问他人会话/消息返回 404 —— 任务 3 `test_rename_other_users_conversation_returns_404`、`test_get_messages_other_user_404`、`test_delete_other_users_conversation_returns_404`。
5. **非法输入组合**：空输入、超长输入、非法模型、`deepseek-v4-pro` + 联网搜索，必须 400 且不产生任何数据库写入 —— 任务 5 `test_chat_stream_validation_errors`、任务 6 `test_web_search_requires_flash`。

---

## 文件结构总览

```
backend/
├─ requirements.txt / requirements-dev.txt / .env.example / Dockerfile / .dockerignore
├─ app/
│  ├─ __init__.py
│  ├─ config.py          # Settings、get_settings
│  ├─ database.py        # engine、SessionLocal、Base、get_db、init_db
│  ├─ errors.py          # ApiError 与处理器
│  ├─ models.py          # User / Conversation / Message
│  ├─ schemas.py         # Pydantic 请求/响应模型
│  ├─ security.py        # bcrypt、JWT、mask_api_key
│  ├─ deps.py            # get_current_user、get_deepseek_client
│  ├─ main.py            # create app、CORS、路由注册、lifespan、/api/health、/api/models
│  ├─ routers/ auth.py conversations.py chat.py user.py
│  └─ services/ deepseek.py stream_parser.py chat_builder.py chat_service.py
├─ scripts/probe_upstream.py
└─ tests/ conftest.py fakes.py sse_helpers.py test_*.py

frontend/
├─ package.json / package-lock.json / vite.config.ts / tsconfig*.json / index.html
├─ nginx.conf / Dockerfile / .dockerignore
└─ src/
   ├─ main.tsx App.tsx index.css types.ts
   ├─ api/ client.ts auth.ts conversations.ts chat.ts user.ts
   ├─ context/AuthContext.tsx
   ├─ pages/ LoginPage.tsx RegisterPage.tsx ChatPage.tsx
   ├─ components/ Toast.tsx Sidebar.tsx ConversationItem.tsx ConfirmDialog.tsx
   │              ChatMessage.tsx MarkdownRenderer.tsx ReasoningPanel.tsx SearchPanel.tsx
   │              Composer.tsx ModelSelector.tsx ApiKeyDialog.tsx
   └─ utils/ format.ts sse.ts searchEvents.ts citations.ts (+ __tests__/)

docker-compose.yml / .env.example / README.md / CLAUDE.md / docs/
```

---

### 任务 1：后端脚手架与健康检查

**分支：** `feature/backend-scaffold`

**文件：**
- 创建：`backend/requirements.txt`、`backend/requirements-dev.txt`、`backend/.env.example`
- 创建：`backend/app/__init__.py`、`backend/app/config.py`、`backend/app/database.py`、`backend/app/errors.py`、`backend/app/main.py`
- 创建：`backend/tests/__init__.py`、`backend/tests/conftest.py`、`backend/tests/test_health.py`

- [ ] **步骤 1：切分支并建虚拟环境**

```bash
git checkout dev && git pull origin dev && git checkout -b feature/backend-scaffold
cd backend && /d/Miniconda3/python -m venv .venv
.venv/Scripts/python.exe -m pip install "fastapi" "uvicorn[standard]" "sqlalchemy" "pymysql" "cryptography" "pydantic-settings" "PyJWT" "bcrypt" "httpx" "pytest"
.venv/Scripts/python.exe -m pip freeze > requirements.txt
```
从 `requirements.txt` 去掉 `pytest` 及其专属依赖（`iniconfig`、`pluggy`、`pygments` 视情况保留），把 `pytest` 单独写进 `requirements-dev.txt`（建议带 `==版本`）。

- [ ] **步骤 2：写失败的测试**

`backend/tests/conftest.py`（后续任务会在此基础上追加 fixture）：
```python
import os
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["DEEPSEEK_BASE_URL"] = "https://api.deepseek.com"

import pytest
from fastapi.testclient import TestClient

@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c
```

`backend/tests/test_health.py`：
```python
def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok"}
```

- [ ] **步骤 3：运行测试验证失败**

运行：`cd backend && .venv/Scripts/python.exe -m pytest tests/test_health.py -q`
预期：FAIL/ERROR（`ModuleNotFoundError: No module named 'app'`）。

- [ ] **步骤 4：实现**

- `app/config.py`：`Settings(BaseSettings)` 字段 `database_url`（默认 `mysql+pymysql://root:root@127.0.0.1:3306/deepseek_chat?charset=utf8mb4`）、`jwt_secret`（默认 `dev-secret-change-me`）、`jwt_expire_days: int = 7`、`deepseek_base_url`（默认 `https://api.deepseek.com`）、`cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"`，`model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")`；属性 `cors_origin_list -> list[str]`；`@lru_cache get_settings() -> Settings`。环境变量大小写不敏感（`DATABASE_URL` 等）。
- `app/database.py`：
  - `Base(DeclarativeBase)`；`engine = create_engine(settings.database_url, ...)`；若 URL 以 `sqlite` 开头：`connect_args={"check_same_thread": False}`，内存库加 `poolclass=StaticPool`；MySQL 加 `pool_pre_ping=True`。
  - 在 `engine` 的 `connect` 事件中，SQLite 连接执行 `PRAGMA foreign_keys=ON`。
  - `SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)`。
  - `get_db()` 产出 session 并在 finally 关闭。
  - `init_db(retries: int = 15, delay_seconds: float = 2.0) -> None`：循环尝试 `SELECT 1` + `Base.metadata.create_all(bind=engine)`（先 `from . import models`），捕获 `sqlalchemy.exc.OperationalError` 时 `time.sleep(delay_seconds)` 重试，最终失败抛出。
- `app/errors.py`：`ApiError(Exception)`（`status_code: int, code: str, message: str`）与 `async def api_error_handler(request, exc) -> JSONResponse`，响应体 `{"detail": {"code": exc.code, "message": exc.message}}`。
- `app/main.py`：`app = FastAPI(title="DeepSeek Chat", lifespan=lifespan)`；lifespan 启动时 `init_db()`；`app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])`；`app.add_exception_handler(ApiError, api_error_handler)`；`GET /api/health` 用 `Depends(get_db)` 执行 `text("SELECT 1")`，成功返回 `{"status": "ok", "database": "ok"}`；`GET /api/models` 返回 `{"models": [{"id": "deepseek-flash", "name": "DeepSeek-V4.1-Flash", "description": "响应更快，适合日常对话"}, {"id": "deepseek-v4-pro", "name": "DeepSeek-V4-Pro", "description": "能力更强，适合复杂任务"}]}`。
- `backend/.env.example`：`DATABASE_URL=...`、`JWT_SECRET=change-me`、`JWT_EXPIRE_DAYS=7`、`DEEPSEEK_BASE_URL=https://api.deepseek.com`、`CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`（占位值，不含真实密钥）。

- [ ] **步骤 5：运行测试验证通过**

运行：`cd backend && .venv/Scripts/python.exe -m pytest -q`
预期：`1 passed`。

- [ ] **步骤 6：Commit、推送、合并回 dev**

```bash
git add backend/requirements.txt backend/requirements-dev.txt backend/.env.example backend/app backend/tests
git commit -m "feat(backend): 初始化 FastAPI 脚手架与健康检查"
git push -u origin feature/backend-scaffold
git checkout dev && git merge --no-ff feature/backend-scaffold -m "Merge branch 'feature/backend-scaffold' into dev" && git push origin dev
```

---

### 任务 2：数据模型与账号认证（注册 / 登录 / me）

**分支：** `feature/auth`（从 dev 切出）

**文件：**
- 创建：`backend/app/models.py`、`backend/app/security.py`、`backend/app/deps.py`、`backend/app/routers/__init__.py`、`backend/app/routers/auth.py`
- 创建：`backend/app/schemas.py`（本任务放入认证相关模型）
- 修改：`backend/app/main.py`（注册 auth 路由）
- 测试：`backend/tests/test_security.py`、`backend/tests/test_auth.py`

- [ ] **步骤 1：写失败的测试**

`tests/test_security.py`：
```python
def test_hash_and_verify_password():
    h = hash_password("secret123")
    assert h != "secret123" and verify_password("secret123", h) and not verify_password("wrong", h)

def test_verify_password_handles_none_hash():
    assert verify_password("x", None) is False

def test_access_token_roundtrip():
    assert decode_access_token(create_access_token(42)) == 42

def test_decode_invalid_token_returns_none():
    assert decode_access_token("not-a-token") is None

def test_mask_api_key():
    assert mask_api_key("sk-abcdefgh1234") == "sk-****1234"
    assert mask_api_key(None) is None
```

`tests/test_auth.py`（`auth_headers` 是 conftest 新增的工厂 fixture：注册一个用户并返回 `{"Authorization": "Bearer ..."}` 头）：
```python
def test_register_returns_token_and_user(client):
    r = client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    assert r.status_code == 200
    b = r.json(); assert b["access_token"] and b["token_type"] == "bearer"
    assert b["user"]["username"] == "alice" and b["user"]["has_api_key"] is False
    assert b["user"]["api_key_masked"] is None and "password_hash" not in b["user"]

def test_register_duplicate_username_conflict(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    r = client.post("/api/auth/register", json={"username": "alice", "password": "other123"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "USERNAME_TAKEN"

def test_register_validation(client):
    assert client.post("/api/auth/register", json={"username": "a b", "password": "secret123"}).status_code == 422
    assert client.post("/api/auth/register", json={"username": "alice", "password": "123"}).status_code == 422

def test_login_success_and_failures(client):
    client.post("/api/auth/register", json={"username": "alice", "password": "secret123"})
    ok = client.post("/api/auth/login", json={"username": "alice", "password": "secret123"})
    assert ok.status_code == 200 and ok.json()["access_token"]
    bad = client.post("/api/auth/login", json={"username": "alice", "password": "nope123"})
    assert bad.status_code == 401 and bad.json()["detail"]["code"] == "INVALID_CREDENTIALS"
    ghost = client.post("/api/auth/login", json={"username": "nobody", "password": "secret123"})
    assert ghost.status_code == 401 and ghost.json()["detail"]["code"] == "INVALID_CREDENTIALS"

def test_me(client, auth_headers):
    headers = auth_headers("alice")
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 200 and r.json()["username"] == "alice"
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
```
conftest 追加：
```python
@pytest.fixture(autouse=True)
def _clean_db(client):
    # 每个测试前清空表（在 client 触发 lifespan 建表之后）
    from app.database import Base, engine
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    yield

@pytest.fixture
def auth_headers(client):
    def _make(username="alice", password="secret123"):
        r = client.post("/api/auth/register", json={"username": username, "password": password})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return _make
```
（注意 fixture 顺序：`_clean_db` 依赖 `client`，确保表已建好。）

- [ ] **步骤 2：运行测试验证失败** —— `pytest tests/test_security.py tests/test_auth.py -q` 预期大量 ImportError/404。

- [ ] **步骤 3：实现**

- `app/models.py`（按规格 §7）：
  - 类型别名：`BigId = BigInteger().with_variant(Integer, "sqlite")`（SQLite 自增主键必须是 INTEGER）；`LongText = Text().with_variant(LONGTEXT, "mysql")`。
  - `User`（`users`）：`id: int` PK、`username: String(50) unique index not null`、`password_hash: String(255) null`、`api_key: String(255) unique null`、`created_at`/`updated_at: DateTime server_default=func.now()`（`updated_at` 加 `onupdate=func.now()`）。
  - `Conversation`（`conversations`）：`id: BigId` PK、`user_id: Integer FK users.id ondelete=CASCADE index not null`、`title: String(200) not null default "新对话"`、`model: String(50) not null default "deepseek-flash"`、`created_at`、`updated_at`（index + onupdate）。
  - `Message`（`messages`）：`id: BigId` PK、`conversation_id: BigInteger FK conversations.id ondelete=CASCADE index not null`、`role: String(16) not null`、`content: LongText not null default ""`、`reasoning_content: LongText null`、`final_reasoning: LongText null`、`server_tool_calls: JSON null`、`annotations: JSON null`、`model: String(50) null`、`thinking_enabled: Boolean not null default False`、`web_search_enabled: Boolean not null default False`、`status: String(16) not null default "done"`、`finish_reason: String(32) null`、`created_at`。
  - 全部使用 SQLAlchemy 2 风格 `Mapped`/`mapped_column` 或经典 `Column` 均可，但字段名必须与上面一致。
- `app/security.py`：`ALGORITHM = "HS256"`；`hash_password(password: str) -> str`（`bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode()`）；`verify_password(password: str, password_hash: str | None) -> bool`（None/异常返回 False）；`create_access_token(user_id: int) -> str`（payload `{"sub": str(user_id), "exp": 过期时间}`，`expire_days` 取 settings）；`decode_access_token(token: str) -> int | None`（失败返回 None）；`mask_api_key(api_key: str | None) -> str | None`（`sk-` 前缀保留 + `****` + 后 4 位；非 sk- 前缀则 `****` + 后 4 位）。
- `app/schemas.py`：
  - `RegisterRequest(username: str, password: str)`：username 校验 `re.fullmatch(r"[\w一-鿿]{3,20}", v)`（不含空白）；password 长度 6–64 且 `len(v.encode("utf-8")) <= 72`（bcrypt 上限）。
  - `LoginRequest(username: str, password: str)`。
  - `UserOut(id, username, has_api_key: bool, api_key_masked: str | None)`；`TokenResponse(access_token, token_type="bearer", user: UserOut)`。
  - 辅助 `serialize_user(user) -> dict`（模型 → UserOut 字段，`has_api_key=bool(user.api_key)`，`api_key_masked=mask_api_key(user.api_key)`）。
- `app/deps.py`：`bearer_scheme = HTTPBearer(auto_error=False)`；`get_current_user(credentials=Depends(bearer_scheme), db=Depends(get_db)) -> User`：缺失/格式错误/解码失败/用户不存在 → `ApiError(401, "UNAUTHORIZED", ...)`。
- `app/routers/auth.py`：`router = APIRouter(prefix="/api/auth", tags=["auth"])`
  - `POST /register`：校验 → 查重（存在 → `ApiError(409, "USERNAME_TAKEN", "用户名已存在")`）→ 创建用户（bcrypt 哈希）→ 捕获 `IntegrityError` 同样 409 → 返回 `TokenResponse`。
  - `POST /login`：查用户 + `verify_password` → 失败 `ApiError(401, "INVALID_CREDENTIALS", "用户名或密码错误")` → 返回 `TokenResponse`。
  - `GET /me`：`Depends(get_current_user)` → 返回 `serialize_user`。
  - （`POST /login-by-key` 在任务 7 添加。）
- `app/main.py`：`app.include_router(auth.router)`。

- [ ] **步骤 4：运行测试验证通过** —— `pytest -q`，预期全部通过。

- [ ] **步骤 5：Commit、推送、合并回 dev**（提交信息 `feat(auth): 实现数据模型、注册登录与 JWT 认证`）。

---

### 任务 3：会话 CRUD

**分支：** `feature/conversations`

**文件：**
- 修改：`backend/app/schemas.py`（追加 Conversation/Message 相关模型）
- 创建：`backend/app/routers/conversations.py`
- 修改：`backend/app/main.py`（include router）
- 测试：`backend/tests/test_conversations.py`

- [ ] **步骤 1：写失败的测试**

```python
def test_create_conversation_defaults(client, auth_headers):
    h = auth_headers("alice")
    r = client.post("/api/conversations", json={}, headers=h)
    assert r.status_code == 200
    b = r.json(); assert b["title"] == "新对话" and b["model"] == "deepseek-flash" and isinstance(b["id"], int)

def test_create_conversation_invalid_model(client, auth_headers):
    r = client.post("/api/conversations", json={"model": "gpt-5"}, headers=auth_headers())
    assert r.status_code == 400 and r.json()["detail"]["code"] == "INVALID_MODEL"

def test_list_only_own_and_sorted(client, auth_headers):
    h1, h2 = auth_headers("alice"), auth_headers("bob")
    c1 = client.post("/api/conversations", json={}, headers=h1).json()
    c2 = client.post("/api/conversations", json={}, headers=h1).json()
    client.post("/api/conversations", json={}, headers=h2)
    items = client.get("/api/conversations", headers=h1).json()["conversations"]
    assert [c["id"] for c in items] == [c2["id"], c1["id"]]

def test_rename_and_validation(client, auth_headers):
    h = auth_headers(); cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    r = client.patch(f"/api/conversations/{cid}", json={"title": "昆明三天旅游规划"}, headers=h)
    assert r.status_code == 200 and r.json()["title"] == "昆明三天旅游规划"
    assert client.patch(f"/api/conversations/{cid}", json={"title": "   "}, headers=h).status_code == 422
    assert client.patch(f"/api/conversations/{cid}", json={"title": "x" * 101}, headers=h).status_code == 422

def test_cross_user_access_returns_404(client, auth_headers):
    h1, h2 = auth_headers("alice"), auth_headers("bob")
    cid = client.post("/api/conversations", json={}, headers=h1).json()["id"]
    assert client.patch(f"/api/conversations/{cid}", json={"title": "hack"}, headers=h2).status_code == 404
    assert client.delete(f"/api/conversations/{cid}", headers=h2).status_code == 404
    assert client.get(f"/api/conversations/{cid}/messages", headers=h2).status_code == 404
    assert client.get("/api/conversations/99999/messages", headers=h1).status_code == 404

def test_delete_conversation_cascades_messages(client, auth_headers):
    h = auth_headers(); cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    from app.database import SessionLocal
    from app.models import Conversation, Message
    with SessionLocal() as db:
        db.add(Message(conversation_id=cid, role="user", content="hi")); db.commit()
    r = client.delete(f"/api/conversations/{cid}", headers=h)
    assert r.status_code == 200 and r.json() == {"ok": True}
    from sqlalchemy import select, func
    with SessionLocal() as db:
        assert db.get(Conversation, cid) is None
        assert db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == cid)) == 0

def test_get_messages_history_shape(client, auth_headers):
    h = auth_headers(); cid = client.post("/api/conversations", json={}, headers=h).json()["id"]
    from app.database import SessionLocal
    from app.models import Message
    with SessionLocal() as db:
        db.add_all([Message(conversation_id=cid, role="user", content="q"),
                    Message(conversation_id=cid, role="assistant", content="a", model="deepseek-flash", status="done")]); db.commit()
    b = client.get(f"/api/conversations/{cid}/messages", headers=h).json()
    assert b["conversation"]["id"] == cid and [m["role"] for m in b["messages"]] == ["user", "assistant"]
    assert "reasoning_content" in b["messages"][1] and "server_tool_calls" in b["messages"][1]
```

- [ ] **步骤 2：运行测试验证失败**。

- [ ] **步骤 3：实现**

- `app/schemas.py` 追加：
  - `ConversationOut(id: int, title: str, model: str, created_at: datetime, updated_at: datetime)`（`model_config = ConfigDict(from_attributes=True)`）。
  - `ConversationCreate(model: str | None = None)`；`ConversationUpdate(title: str)`（`title` 校验：`strip()` 后 1–100 字符，否则 ValueError → 422）。
  - `MessageOut(id, role, content, reasoning_content, server_tool_calls, annotations, model, thinking_enabled, web_search_enabled, status, finish_reason, created_at)`（`from_attributes=True`）。
  - `ConversationListOut(conversations: list[ConversationOut])`；`ConversationMessagesOut(conversation: ConversationOut, messages: list[MessageOut])`。
- `app/routers/conversations.py`（`prefix="/api/conversations"`，全部依赖 `get_current_user`）：
  - `GET ""` → 当前用户会话按 `updated_at desc, id desc` 返回 `ConversationListOut`。
  - `POST ""` → 校验 model（None → `deepseek-flash`；不在 `ALLOWED_MODELS` → `ApiError(400, "INVALID_MODEL", "不支持的模型")`）→ 创建并返回 `ConversationOut`。
  - `PATCH "/{conversation_id}"` → 归属校验（不存在或非本人 → `ApiError(404, "CONVERSATION_NOT_FOUND", "会话不存在")`）→ 更新 title → 返回 `ConversationOut`。
  - `DELETE "/{conversation_id}"` → 归属校验 → 删除 → `{"ok": True}`。
  - `GET "/{conversation_id}/messages"` → 归属校验 → 按 `id asc` 返回 `ConversationMessagesOut`。
- `app/main.py` include。

- [ ] **步骤 4：运行测试验证通过**。**步骤 5：Commit / push / merge dev**（`feat(conversations): 实现会话增删改查与消息历史接口`）。

---

### 任务 4：DeepSeek 客户端、流解析器与上下文构造

**分支：** `feature/chat-core`

**文件：**
- 创建：`backend/app/services/__init__.py`、`backend/app/services/deepseek.py`、`backend/app/services/stream_parser.py`、`backend/app/services/chat_builder.py`
- 测试：`backend/tests/test_stream_parser.py`、`backend/tests/test_deepseek_client.py`、`backend/tests/test_chat_builder.py`

- [ ] **步骤 1：写失败的测试**

`tests/test_stream_parser.py`：
```python
from app.services.stream_parser import ChatStreamAccumulator, format_sse

def test_format_sse_single_line_json():
    assert format_sse("content", {"delta": "你好"}) == 'event: content\ndata: {"delta": "你好"}\n\n'

def test_accumulator_streams_content_and_reasoning():
    acc = ChatStreamAccumulator()
    assert acc.feed({"choices": [{"delta": {"reasoning_content": "先想"}}]}) == [("reasoning", {"delta": "先想"})]
    assert acc.feed({"choices": [{"delta": {"content": "**答"}}]}) == [("content", {"delta": "**答"})]
    assert acc.feed({"choices": [{"delta": {}}]}) == []
    assert acc.feed({"choices": []}) == []
    assert (acc.reasoning_content, acc.content, acc.final_reasoning) == ("先想", "**答", "先想")

def test_accumulator_captures_final_chunk_fields():
    acc = ChatStreamAccumulator()
    acc.feed({"choices": [{"delta": {"content": "完"}}]})
    events = acc.feed({"choices": [{"delta": {"title": "寒暄", "annotations": [{"type": "url_citation"}],
                                 "server_tool_calls": [{"index": 0}]}, "finish_reason": "stop"}],
                       "usage": {"total_tokens": 12}})
    assert events == []
    assert acc.title == "寒暄" and acc.finish_reason == "stop" and acc.usage == {"total_tokens": 12}
    assert acc.annotations == [{"type": "url_citation"}] and acc.server_tool_calls == [{"index": 0}]
```

`tests/test_deepseek_client.py`（`httpx.MockTransport` 注入；异步用 `asyncio.run`）：
```python
def test_get_balance_ok():
    def handler(req):  # 断言 Authorization 头与路径
        assert req.headers["Authorization"] == "Bearer sk-test" and req.url.path == "/user/balance"
        return httpx.Response(200, json={"is_available": True, "balance_infos": []})
    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(handler))
    assert asyncio.run(ds.get_balance("sk-test"))["is_available"] is True

def test_get_balance_401_raises():
    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(
        lambda req: httpx.Response(401, json={"error": {"message": "bad"}})))
    with pytest.raises(UpstreamHTTPError) as ei: asyncio.run(ds.get_balance("sk-bad"))
    assert ei.value.status_code == 401

def test_stream_chat_parses_sse_until_done():
    body = b'data: {"choices":[{"delta":{"content":"hi"}}]}\n\ndata: [DONE]\n\n'
    def handler(req):
        assert req.url.path == "/chat/completions" and json.loads(req.content) == {"model": "deepseek-flash", "stream": True}
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})
    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(handler))
    async def collect(): return [c async for c in ds.stream_chat("sk-test", {"model": "deepseek-flash", "stream": True})]
    chunks = asyncio.run(collect())
    assert chunks == [{"choices": [{"delta": {"content": "hi"}}]}]

def test_stream_chat_401_raises_http_error():
    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(lambda req: httpx.Response(401, text="no")))
    async def collect(): return [c async for c in ds.stream_chat("sk-bad", {})]
    with pytest.raises(UpstreamHTTPError): asyncio.run(collect())

def test_stream_chat_error_chunk_raises_stream_error():
    body = b'data: {"error":{"message":"boom"}}\n\n'
    ds = DeepSeekClient("https://api.deepseek.com", transport=httpx.MockTransport(
        lambda req: httpx.Response(200, content=body)))
    async def collect(): return [c async for c in ds.stream_chat("sk-test", {})]
    with pytest.raises(UpstreamStreamError) as ei: asyncio.run(collect())
    assert "boom" in str(ei.value)

def test_map_upstream_error():
    assert map_upstream_error(401, "")[0] == "API_KEY_INVALID"
    assert map_upstream_error(402, "")[0] == "INSUFFICIENT_BALANCE"
    assert map_upstream_error(429, "")[0] == "RATE_LIMITED"
    code, msg = map_upstream_error(400, '{"error":{"message":"bad model"}}')
    assert code == "UPSTREAM_BAD_REQUEST" and "bad model" in msg
    assert map_upstream_error(500, "")[0] == "UPSTREAM_ERROR"
```

`tests/test_chat_builder.py`（构造 `Message` 对象不需入库）：
```python
def test_plain_history_and_tools_rule():
    msgs = [Message(conversation_id=1, role="user", content="q1"),
            Message(conversation_id=1, role="assistant", content="a1", reasoning_content="r1"),
            Message(conversation_id=1, role="user", content="q2"),
            Message(conversation_id=1, role="assistant", content="a2", reasoning_content=None)]
    out = build_upstream_messages(msgs, tools_enabled=False)
    assert out[1] == {"role": "assistant", "content": "a1", "reasoning_content": "r1"}
    assert "reasoning_content" not in out[3]  # 无思考且无 tools 时不带
    out = build_upstream_messages(msgs, tools_enabled=True)
    assert out[3]["reasoning_content"] == ""   # 带 tools 时所有历史 assistant 必带

def test_tool_calls_history_uses_final_reasoning():
    tc = [{"index": 0, "reasoning_content": "", "calls": []}]
    m = Message(conversation_id=1, role="assistant", content="a", reasoning_content="all",
                final_reasoning="last", server_tool_calls=tc)
    assert build_upstream_messages([m], tools_enabled=False)[0] == {
        "role": "assistant", "content": "a", "reasoning_content": "last", "server_tool_calls": tc}
    assert build_upstream_messages([m], tools_enabled=True)[0]["server_tool_calls"] == tc

def test_skips_empty_error_messages_and_keeps_stopped():
    msgs = [Message(conversation_id=1, role="assistant", content="", status="error"),
            Message(conversation_id=1, role="assistant", content="半截", status="stopped"),
            Message(conversation_id=1, role="user", content="q")]
    out = build_upstream_messages(msgs, tools_enabled=False)
    assert [m["role"] for m in out] == ["assistant", "user"] and out[0]["content"] == "半截"

def test_fallback_title():
    assert make_fallback_title("  昆明  三天\n旅游规划  ") == "昆明 三天 旅游规划"
    assert make_fallback_title("一" * 30) == "一" * 20
```

- [ ] **步骤 2：运行测试验证失败**。

- [ ] **步骤 3：实现**

- `app/services/deepseek.py`：
  - `class UpstreamHTTPError(Exception)`：`status_code: int`、`body_text: str`。
  - `class UpstreamStreamError(Exception)`：`message: str`。
  - `map_upstream_error(status_code: int, body_text: str) -> tuple[str, str]`：401/403 → `("API_KEY_INVALID", "API Key 无效，请在左下角「更换 API Key」中更新")`；402 → `("INSUFFICIENT_BALANCE", "DeepSeek 账户余额不足，请充值后重试")`；429 → `("RATE_LIMITED", "请求过于频繁，请稍后再试")`；400 → `("UPSTREAM_BAD_REQUEST", 截取上游 error.message 或 body 前 300 字)`；其余 → `("UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")`。
  - `_extract_error_message(body_text: str) -> str`：尝试解析 `{"error": {"message": ...}}`，失败则返回原文本。
  - `class DeepSeekClient`：`__init__(self, base_url: str, transport: httpx.AsyncBaseTransport | None = None)`。
    - `_client()` 返回 `httpx.AsyncClient(base_url=self.base_url, transport=self.transport, timeout=httpx.Timeout(connect=10.0, read=600.0, write=30.0, pool=10.0))`。
    - `async def get_balance(self, api_key: str) -> dict[str, Any]`：`GET /user/balance`，`Authorization: Bearer <key>`；`status_code >= 400` → `raise UpstreamHTTPError(status_code, resp.text)`；返回 `resp.json()`。
    - `async def stream_chat(self, api_key: str, payload: dict[str, Any]) -> AsyncIterator[dict[str, Any]]`：`POST /chat/completions`，`stream=True` 由调用方放在 payload 里；`status_code >= 400` → `await resp.aread()` 后 `raise UpstreamHTTPError(resp.status_code, body_text)`；用 `async for line in resp.aiter_lines()`：跳过空行，只处理以 `data:` 开头的行；`data == "[DONE]"` 结束；`json.loads` 失败则跳过；若 `isinstance(obj, dict) and obj.get("error")` → `raise UpstreamStreamError(_extract_error_message(json.dumps(obj, ensure_ascii=False)))`；否则 `yield obj`。注意流式错误要先把错误响应体读完再抛（`await resp.aread()`）。
- `app/services/stream_parser.py`：
  - `format_sse(event: str, data: dict) -> str`：`f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"`。
  - `class ChatStreamAccumulator`：属性 `content: str = ""`、`reasoning_content: str = ""`、`_step_reasoning: str = ""`、`_has_step_events: bool = False`、`server_tool_calls: list | None = None`、`annotations: list | None = None`、`title: str | None = None`、`finish_reason: str | None = None`、`usage: dict | None = None`；属性 `final_reasoning -> str`（`_has_step_events` 为真时返回 `_step_reasoning`，否则返回 `reasoning_content`）。
  - `feed(self, chunk: dict) -> list[tuple[str, dict]]`：取 `choices[0]`（空 choices 也要捕获顶层 `usage`）；`delta.reasoning_content` 非空 → 追加到 `reasoning_content` 与 `_step_reasoning`，产出 `("reasoning", {"delta": rc})`；`delta.content` 非空 → 追加 `content`，产出 `("content", {"delta": c})`；捕获 `delta.annotations` / `delta.server_tool_calls` / `delta.title`（is not None 时覆盖）、`choice.finish_reason`、顶层 `usage`。（`server_tool_event` 在任务 6 加入。）
- `app/services/chat_builder.py`：
  - `build_upstream_messages(messages: list[Message], tools_enabled: bool) -> list[dict]`（按规格 §10.3；逻辑见测试：user 只带 role/content；assistant 跳过 `status == "error" and not content.strip()`；有 `server_tool_calls` 时带 `reasoning_content = final_reasoning if final_reasoning is not None else (reasoning_content or "")` 与 `server_tool_calls`；无 `server_tool_calls` 时 `tools_enabled` 为真必带 `reasoning_content = reasoning_content or ""`，否则仅当 `reasoning_content` 非空才带）。
  - `make_fallback_title(content: str, limit: int = 20) -> str`：`t = " ".join(content.split())`，返回 `t[:limit]`。

- [ ] **步骤 4：运行测试验证通过**。**步骤 5：Commit / push / merge dev**（`feat(chat): 实现 DeepSeek 流式客户端、SSE 解析器与上下文构造`）。

---

### 任务 5：聊天 SSE 端点（正文 / 深度思考 / 标题 / 落库 / 错误 / 重新生成 / 停止落库）

**分支：** `feature/chat-stream`

**文件：**
- 创建：`backend/app/services/chat_service.py`、`backend/app/routers/chat.py`
- 修改：`backend/app/schemas.py`（`ChatStreamRequest`）、`backend/app/deps.py`（`get_deepseek_client`）、`backend/app/main.py`（include chat 路由）
- 创建：`backend/tests/fakes.py`、`backend/tests/sse_helpers.py`
- 测试：`backend/tests/test_chat_stream.py`

- [ ] **步骤 1：写失败的测试**

`tests/fakes.py`：
```python
class FakeDeepSeekClient:
    def __init__(self, chunks=None, balance=None, stream_error=None, balance_error=None):
        self.chunks = chunks or []; self.balance = balance
        self.stream_error = stream_error; self.balance_error = balance_error
        self.probes = []  # 记录每次调用的 {"api_key", "payload"}

    async def stream_chat(self, api_key, payload):
        self.probes.append({"api_key": api_key, "payload": payload})
        if self.stream_error: raise self.stream_error
        for c in self.chunks: yield c

    async def get_balance(self, api_key):
        self.probes.append({"api_key": api_key})
        if self.balance_error: raise self.balance_error
        return self.balance
```

`tests/sse_helpers.py`：
```python
def read_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.split("\n\n"):
        if not block.strip(): continue
        event, data = "message", []
        for line in block.split("\n"):
            if line.startswith("event:"): event = line[6:].strip()
            elif line.startswith("data:"): data.append(line[5:].strip())
        events.append((event, json.loads("\n".join(data))))
    return events
```
（测试里用 `client.stream("POST", "/api/chat/stream", json=body, headers=h)` 收集 `"".join(resp.iter_text())`。）

`tests/test_chat_stream.py` 中的测试（每个测试用 `app.dependency_overrides[get_deepseek_client] = lambda: fake`，测试结束清空；`_setup(client, auth_headers, api_key="sk-test")` 为测试文件内辅助函数：注册用户 → 直接写 DB 绑定 `api_key` → 建会话 → 返回 `(headers, cid, user_id)`）：
```python
def test_chat_stream_normal_text_and_title(client, auth_headers): ...
    # chunks = [{"choices":[{"delta":{"content":"你好"}}]},
    #           {"choices":[{"delta":{"content":"！","title":"寒暄"},"finish_reason":"stop"}],"usage":{"total_tokens":12}}]
    # 事件序列：meta → content("你好") → content("！") → done
    # done.data: assistant_message_id 为 int, conversation_id == cid, title == "寒暄", finish_reason == "stop"
    # DB: assistant content == "你好！", status == "done", model == "deepseek-flash", thinking_enabled == False
    # conversation.title == "寒暄", model == "deepseek-flash"
    # fake.probes[0]["payload"] == {"model":"deepseek-flash","messages":[...user...],"stream":True,
    #                                "thinking":{"type":"disabled"},"title":{"enabled":True}}
    # fake.probes[0]["api_key"] == "sk-test"

def test_chat_stream_thinking_reasoning_saved(client, auth_headers): ...
    # thinking=True；chunks: reasoning "思" → content "考" → content "答" + finish stop
    # 事件里 reasoning 出现在 content 之前；DB message.reasoning_content == "思考"；final_reasoning == "思考"
    # payload["thinking"] == {"type":"enabled"}

def test_chat_stream_fallback_title_and_second_turn_no_title(client, auth_headers): ...
    # 第一轮无 delta.title → conversation.title == make_fallback_title(用户内容)（前 20 字）
    # 第二轮请求 payload 中不含 "title" 键；messages 含第一轮 user + assistant

def test_chat_stream_upstream_401_emits_error_event(client, auth_headers): ...
    # fake.stream_error = UpstreamHTTPError(401, '{"error":{"message":"bad key"}}')
    # 最后事件为 ("error", {"code":"API_KEY_INVALID","message": 含 "API Key 无效", "assistant_message_id": int})
    # DB: assistant 行 status == "error", content == ""；user 消息保留

def test_chat_stream_validation_errors(client, auth_headers): ...
    # 分别断言:
    #  content "" / "   " → 400 detail.code == "MESSAGE_EMPTY"
    #  content "x"*8001 → 400 "MESSAGE_TOO_LONG"
    #  model "gpt-x" → 400 "INVALID_MODEL"
    #  conversation 属于别人 → 404 "CONVERSATION_NOT_FOUND"
    #  user.api_key 为 None → 400 "API_KEY_NOT_SET"
    #  每次失败后 DB 中 messages 数量不增加

def test_chat_stream_regenerate_replaces_last_assistant(client, auth_headers): ...
    # 先正常一轮（fake.chunks 第一组）→ 记录 old assistant 行 id
    # 再 POST {"conversation_id": cid, "regenerate": True}
    # fake.probes[1]["payload"]["messages"] == [{"role":"user","content": 首条内容}]  （旧 assistant 被排除）
    # DB: 旧 assistant id 不存在；新 assistant 存在；conversation.title 不变

def test_chat_stream_regenerate_without_assistant_returns_400(client, auth_headers): ...
    # 新建空会话直接 regenerate → 400 "REGENERATE_UNAVAILABLE"

def test_chat_stream_finish_reason_length_reported(client, auth_headers): ...
    # finish_reason "length" → done.finish_reason == "length"；assistant 行 finish_reason == "length"、status == "done"

def test_chat_stream_stop_saves_partial_assistant(client, auth_headers): ...
    # 直接调用 run_chat_stream(...)：fake.chunks = [{"choices":[{"delta":{"content":"第一段"}}]}] + 更多 chunk
    # async def run(): agen = run_chat_stream(...); 读事件直到出现 content 事件; await agen.aclose()
    # asyncio.run(run()) 后：DB 存在 assistant 行 content 含 "第一段"、status == "stopped"

def test_chat_stream_stop_before_any_content_saves_nothing(client, auth_headers): ...
    # aclose() 于 meta 之后：DB 无新的 assistant 行
```

- [ ] **步骤 2：运行测试验证失败**。

- [ ] **步骤 3：实现**

- `app/schemas.py` 追加：`ChatStreamRequest(conversation_id: int, content: str | None = None, model: str | None = None, thinking: bool = False, regenerate: bool = False)`。
- `app/deps.py` 追加：`def get_deepseek_client() -> DeepSeekClient: return DeepSeekClient(get_settings().deepseek_base_url)`。
- `app/services/chat_service.py`：按以下签名实现（`session_factory` 默认 `SessionLocal`，便于测试）：
  ```python
  async def run_chat_stream(
      *, conversation_id: int, user_message_id: int | None, regenerate: bool,
      api_key: str, upstream_payload: dict, enable_title: bool,
      fallback_title_source: str, model: str, thinking: bool,
      deepseek: DeepSeekClient,
  ) -> AsyncIterator[str]:
  ```
  行为：
  1. 立即 `yield format_sse("meta", {"conversation_id": conversation_id, "user_message_id": user_message_id, "regenerate": regenerate})`。
  2. `acc = ChatStreamAccumulator()`；`try:` 内 `async for chunk in deepseek.stream_chat(api_key, upstream_payload):` → 若 `chunk` 含非空 `error` 字段则 `raise UpstreamStreamError(_extract_error_message(json.dumps(chunk, ensure_ascii=False)))` → `for ev in acc.feed(chunk): yield format_sse(*ev)`。
  3. 捕获 `UpstreamHTTPError` → `code, message = map_upstream_error(exc.status_code, exc.body_text)`；捕获 `UpstreamStreamError` → `("UPSTREAM_ERROR", str(exc) or "DeepSeek 服务返回错误")`；捕获 `httpx.HTTPError` → `("UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")`。后两者均令 `status = "error"`。
  4. 正常结束：调用内部 `persist("done")`（新开 `SessionLocal()`）：插入 assistant `Message`（content、reasoning_content=acc.reasoning_content or None、final_reasoning=acc.final_reasoning、server_tool_calls、annotations、model、thinking_enabled=thinking、status、finish_reason、created_at 默认），`db.flush()` 拿 id；更新 `Conversation.model = model`、`updated_at = datetime.now()`；若 `enable_title` 且 `(acc.title.strip() or make_fallback_title(fallback_title_source))` 非空且 `conv.title == "新对话"` → 写回新标题（截断 200）；commit。然后 `yield format_sse("done", {"assistant_message_id": msg_id, "conversation_id": conversation_id, "title": new_title or acc.title, "finish_reason": acc.finish_reason, "annotations": acc.annotations, "usage": acc.usage})`。
  5. 错误结束：`persist("error")` → `yield format_sse("error", {**error_info, "assistant_message_id": msg_id})`。
  6. `except (asyncio.CancelledError, GeneratorExit):` 若 `acc.content` 或 `acc.reasoning_content` 非空则 `persist("stopped")`（内容为空则不保存任何 assistant 行），然后 `raise`。
- `app/routers/chat.py`：`router = APIRouter(prefix="/api/chat", tags=["chat"])`，`POST "/stream"`：
  - 依赖：`payload: ChatStreamRequest`、`user=Depends(get_current_user)`、`db=Depends(get_db)`、`ds=Depends(get_deepseek_client)`。
  - 校验（`ApiError`）：无 `user.api_key` → 400 `API_KEY_NOT_SET`「请先在左下角「更换 API Key」中填写你的 DeepSeek API Key」；会话不存在或 `user_id != user.id` → 404 `CONVERSATION_NOT_FOUND`「会话不存在」。
  - 普通发送分支：`content = (payload.content or "").strip()`；空 → 400 `MESSAGE_EMPTY`「消息内容不能为空」；`len(content) > 8000` → 400 `MESSAGE_TOO_LONG`「消息过长（最多 8000 字）」；`model = payload.model or "deepseek-flash"`；不在 `ALLOWED_MODELS` → 400 `INVALID_MODEL`「不支持的模型」；`thinking = payload.thinking`；插入 user `Message` 并 `db.flush()`；`conv.model = model; conv.updated_at = datetime.now(); db.commit()`。
  - `regenerate=True` 分支：取会话最后一条消息（`order_by(Message.id.desc()).limit(1)`）；不是 assistant → 400 `REGENERATE_UNAVAILABLE`「没有可重新生成的回答」；`model = last.model or "deepseek-flash"`、`thinking = bool(last.thinking_enabled)`；删除该 assistant 行并 `db.commit()`；`user_message_id = None`。
  - 重新加载该会话全部消息（`id asc`）；`history` 即这些消息；`last_user = 最后一条 role == "user" 的消息`（不存在则 400）；`enable_title = 不存在 role == "assistant" 的消息`；`upstream_messages = build_upstream_messages(history, tools_enabled=False)`。
  - `upstream_payload = {"model": model, "messages": upstream_messages, "stream": True, "thinking": {"type": "enabled" if thinking else "disabled"}}`；若 `enable_title` 加 `"title": {"enabled": True}`。
  - 返回 `StreamingResponse(run_chat_stream(...), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"})`。注意 streaming 内使用 `session_factory`（默认 `SessionLocal`）自己的 session，不复用请求的 `db`。
- `app/main.py` include chat router。

- [ ] **步骤 4：运行测试验证通过**。**步骤 5：Commit / push / merge dev**（`feat(chat): 实现聊天 SSE 流式端点与消息落库`）。

---

### 任务 6：联网搜索与多轮工具回传

**分支：** `feature/web-search`

**文件：**
- 修改：`backend/app/services/stream_parser.py`、`backend/app/services/chat_service.py`、`backend/app/routers/chat.py`、`backend/app/schemas.py`
- 测试：追加 `backend/tests/test_stream_parser.py`、`backend/tests/test_chat_builder.py`；新建 `backend/tests/test_web_search.py`

- [ ] **步骤 1：写失败的测试**

`test_stream_parser.py` 追加：
```python
def test_accumulator_search_events_and_final_reasoning():
    acc = ChatStreamAccumulator()
    assert acc.feed({"choices": [{"delta": {"reasoning_content": "查一下"}}]}) == [("reasoning", {"delta": "查一下"})]
    assert acc.feed({"choices": [{"server_tool_event": {"type": "step_reasoning_done", "step": 0}}]}) == \
        [("search", {"type": "step_reasoning_done", "step": 0})]
    call = {"index": 0, "id": "c1", "type": "deepseek_web_search", "kind": "search",
            "action": {"type": "search", "queries": ["昆明天气"]}}
    ev = acc.feed({"choices": [{"server_tool_event": {"type": "call_started", "step": 0, "call": call}}]})
    assert ev == [("search", {"type": "call_started", "step": 0, "call": call})]
    done_call = {"index": 0, "id": "c1", "status": "completed", "sources": [{"url": "https://example.com", "title": "天气"}]}
    ev = acc.feed({"choices": [{"server_tool_event": {"type": "call_completed", "step": 0, "call": done_call}}]})
    assert ev == [("search", {"type": "call_completed", "step": 0, "call": done_call})]
    acc.feed({"choices": [{"delta": {"reasoning_content": "再确认"}}]})
    assert (acc.reasoning_content, acc.final_reasoning) == ("查一下再确认", "再确认")
```
`test_web_search.py`（复用 `_setup` 做法）：
```python
def test_web_search_sends_tools_and_forwards_events(client, auth_headers): ...
    # POST {"conversation_id": cid, "content": "今天昆明天气", "model": "deepseek-flash",
    #        "thinking": True, "web_search": True}
    # fake.chunks: reasoning → step_reasoning_done → call_started → call_completed → reasoning →
    #   最后 chunk delta {"content":"多云","annotations":[{"type":"url_citation","url_citation":{"url":"https://example.com","title":"天气","start_index":0,"end_index":2}}],
    #                    "server_tool_calls":[{"index":0,"reasoning_content":"","calls":[call]}]} finish_reason "stop"
    # 断言 SSE 含 search 事件（三种 type 各至少一个），且 done 的 annotations == 上述数组
    # fake.probes[0]["payload"]["tools"] == [{"type": "deepseek_web_search"}]
    # fake.probes[0]["payload"]["thinking"] == {"type": "enabled"}
    # DB assistant 行：web_search_enabled True, server_tool_calls == 上述数组, annotations == 上述数组,
    #   reasoning_content == 全部思考, final_reasoning == 最后一步思考

def test_web_search_requires_flash(client, auth_headers): ...
    # {"model": "deepseek-v4-pro", "web_search": True, ...} → 400 detail.code == "WEB_SEARCH_REQUIRES_FLASH"

def test_multi_turn_with_tools_replays_reasoning_and_server_tool_calls(client, auth_headers): ...
    # 第一轮：thinking=True, web_search=True（fake 返回带 step_reasoning_done + final server_tool_calls 的流）
    # 第二轮：web_search=True → 断言 fake.probes[-1]["payload"]["messages"][1] == {
    #   "role": "assistant", "content": 第一轮正文, "reasoning_content": 第一轮 final_reasoning,
    #   "server_tool_calls": 第一轮 server_tool_calls}
    # 第三轮（先发一条 thinking=True, web_search=False 的普通思考轮）：再发 web_search=True 的第四轮
    #   → 断言第四轮 payload 中普通思考轮对应的 assistant 消息 "reasoning_content" == 该轮完整思考
    #   → 断言一个未开启思考的轮次对应 "reasoning_content" == ""

def test_multi_turn_without_tools_still_sends_tool_history(client, auth_headers): ...
    # 第一轮 web_search=True；第二轮 web_search=False
    # → 第二轮 payload 无 "tools"；历史 assistant 仍带 "server_tool_calls" 与 "reasoning_content"(final_reasoning)

def test_v4_pro_without_web_search_is_allowed(client, auth_headers): ...
    # model "deepseek-v4-pro", web_search False → 正常 done；payload model == "deepseek-v4-pro"，无 "tools" 键
```
`test_chat_builder.py` 追加：
```python
def test_tools_enabled_seed_without_thinking_gets_empty_reasoning_content():
    m = Message(conversation_id=1, role="assistant", content="a", reasoning_content=None, status="done")
    assert build_upstream_messages([m], tools_enabled=True)[0]["reasoning_content"] == ""
    assert "server_tool_calls" not in build_upstream_messages([m], tools_enabled=True)[0]
```

- [ ] **步骤 2：运行测试验证失败**（当前 `ChatStreamRequest` 没有 `web_search`、累加器不认 `server_tool_event`）。

- [ ] **步骤 3：实现**

- `stream_parser.py` 的 `ChatStreamAccumulator.feed`：
  - `choice.get("server_tool_event")` 非空时：`t = ev.get("type")`；
    - `"step_reasoning_done"` → `self._has_step_events = True; self._step_reasoning = ""`，产出 `("search", {"type": "step_reasoning_done", "step": ev.get("step")})`；
    - `"call_started"` / `"call_completed"` → 产出 `("search", {"type": t, "step": ev.get("step"), "call": ev.get("call")})`；
    - 其余类型忽略（或原样转发，不强制）。
  - `final_reasoning` 属性改按 `_has_step_events` 逻辑（任务 4 已留好接口）。
- `schemas.py`：`ChatStreamRequest` 加 `web_search: bool = False`。
- `routers/chat.py`：`thinking = payload.thinking`（普通发送分支）；`web_search = payload.web_search`（regenerate 分支取 `bool(last.web_search_enabled)`，且不校验 model 组合）；校验：`if web_search and model != "deepseek-flash": raise ApiError(400, "WEB_SEARCH_REQUIRES_FLASH", "联网搜索仅支持 DeepSeek-V4.1-Flash 模型")`。
  - 构建 payload：`build_upstream_messages(history, tools_enabled=web_search)`；若 `web_search` 加 `"tools": [{"type": "deepseek_web_search"}]`。
  - `run_chat_stream(..., web_search=web_search)`。
- `chat_service.py`：`run_chat_stream` 增加参数 `web_search: bool = False`；persist 时写 `web_search_enabled=web_search`。（`server_tool_event` 的 `search` 事件由累加器 `feed` 产出后自动转发；最终 chunk 的 `server_tool_calls` / `annotations` 已由累加器捕获并持久化。）

- [ ] **步骤 4：运行测试验证通过**。**步骤 5：Commit / push / merge dev**（`feat(web-search): 接入联网搜索工具事件与多轮工具回传`）。

---

### 任务 7：余额、API Key 与 API Key 登录

**分支：** `feature/user-api-key`

**文件：**
- 修改：`backend/app/schemas.py`、`backend/app/routers/auth.py`、`backend/app/main.py`
- 创建：`backend/app/routers/user.py`
- 测试：`backend/tests/test_user_apikey.py`

- [ ] **步骤 1：写失败的测试**

`tests/test_user_apikey.py`（`FakeDeepSeekClient.balance` 设为 `{"is_available": True, "balance_infos": [{"currency": "CNY", "total_balance": "11.87", "granted_balance": "0.00", "topped_up_balance": "11.87"}]}`；`balance_error` 设为 `UpstreamHTTPError(401, ...)` 等）：
```python
def test_get_balance_without_key_returns_unbound(client, auth_headers): ...
    # GET /api/user/balance → 200 {"has_api_key": False, "valid": False, "masked_key": None, ...}
    # 且 fake.probes == []（不调用上游）

def test_bind_key_then_balance_and_me(client, auth_headers): ...
    # PUT /api/user/api-key {"api_key": "sk-test1234abcd"} → 200
    #   has_api_key True, valid True, currency "CNY", total_balance "11.87", masked_key "sk-****abcd"
    # GET /api/user/balance 同样结果；GET /api/auth/me → has_api_key True, api_key_masked "sk-****abcd"
    # DB: user.api_key == "sk-test1234abcd"

def test_bind_invalid_key_returns_400_and_does_not_save(client, auth_headers): ...
    # fake.balance_error = UpstreamHTTPError(401, '{"error":{"message":"bad"}}')
    # PUT → 400 detail.code == "API_KEY_INVALID"；DB user.api_key 仍为 None

def test_bind_upstream_network_error_returns_502(client, auth_headers): ...
    # fake.balance_error = httpx.ConnectError("boom") → 502 detail.code == "UPSTREAM_ERROR"

def test_bind_key_bound_by_other_user_conflict(client, auth_headers): ...
    # alice 绑定 sk-key-aaaa → 200；bob PUT 同一 key → 409 detail.code == "API_KEY_IN_USE"

def test_get_balance_invalid_key_returns_valid_false(client, auth_headers): ...
    # 先绑定 ok；再 fake.balance_error = UpstreamHTTPError(401,...)
    # GET balance → 200, valid False, error 非空, masked_key 仍有值

def test_login_by_key_existing_account(client, auth_headers): ...
    # alice 已绑定 sk-key-aaaa；POST /api/auth/login-by-key {"api_key": "sk-key-aaaa"}（不带 Authorization）
    # → 200 access_token, created False, user.username == "alice"

def test_login_by_key_creates_account_when_unbound(client): ...
    # POST /api/auth/login-by-key {"api_key": "sk-brandnew-9999"}（fake.balance 正常）
    # → 200 created True, user.username startswith "user_", has_api_key True
    # DB: password_hash is None, api_key == "sk-brandnew-9999"
    # 再次同 key 登录 → created False，user.id 相同

def test_login_by_key_invalid_returns_400(client): ...
    # fake.balance_error = UpstreamHTTPError(401,...) → 400 detail.code == "API_KEY_INVALID"
```

- [ ] **步骤 2：运行测试验证失败**。

- [ ] **步骤 3：实现**

- `schemas.py` 追加：
  - `ApiKeyUpdateRequest(api_key: str)`（校验 `strip()` 后非空、长度 ≤ 255）。
  - `BalanceOut(has_api_key: bool, valid: bool, is_available: bool = False, currency: str | None = None, total_balance: str | None = None, granted_balance: str | None = None, topped_up_balance: str | None = None, masked_key: str | None = None, error: str | None = None)`。
  - `LoginByKeyRequest(api_key: str)`；`LoginByKeyResponse(access_token, token_type="bearer", user: UserOut, created: bool)`。
- `app/routers/user.py`：`router = APIRouter(prefix="/api/user", tags=["user"])`。
  - 内部辅助 `_fetch_balance(ds: DeepSeekClient, api_key: str) -> dict`：调 `ds.get_balance`，`UpstreamHTTPError` 且 status in (401, 403) → 返回哨兵表示无效；其他 `UpstreamHTTPError`/`httpx.HTTPError` → `raise ApiError(502, "UPSTREAM_ERROR", "DeepSeek 服务暂时不可用，请稍后重试")`。
  - `_parse_balance(data: dict) -> dict`：取 `balance_infos` 中 `currency == "CNY"` 的项，否则第一项；返回 is_available/currency/total_balance/granted_balance/topped_up_balance；空列表时字段为 None。
  - `GET /api/user/balance`（Depends `get_current_user`、`get_deepseek_client`）：无 `user.api_key` → `BalanceOut(has_api_key=False, valid=False)`；有则调用；无效（401/403）→ 200 `BalanceOut(has_api_key=True, valid=False, masked_key=mask_api_key(key), error="API Key 无效")`；有效 → 填入解析字段、`valid=True`、`masked_key`。
  - `PUT /api/user/api-key`：`key = payload.api_key.strip()`；先调 `ds.get_balance(key)`：401/403 → 400 `API_KEY_INVALID`「API Key 无效，请检查后重试」；其他上游/网络错误 → 502 `UPSTREAM_ERROR`；检查 `select(User).where(User.api_key == key, User.id != user.id).first()` 存在 → 409 `API_KEY_IN_USE`「该 API Key 已被其他账号绑定」；`user.api_key = key`；commit（`IntegrityError` → 409）；返回与 GET balance 相同结构（成功结果：has_api_key True, valid True, ...）。
- `app/routers/auth.py` 追加 `POST /login-by-key`（无需登录）：
  - `key = payload.api_key.strip()`；调 `ds.get_balance(key)`：401/403 → `ApiError(400, "API_KEY_INVALID", "API Key 无效或已过期")`；其他 `UpstreamHTTPError`/`httpx.HTTPError` → 502 `UPSTREAM_ERROR`。
  - `user = db.scalar(select(User).where(User.api_key == key))`；若 None：`username = "user_" + hashlib.sha256(key.encode()).hexdigest()[:8]`（若已存在则在 hexdigest 后追加字符换一个）；创建 `User(username=username, password_hash=None, api_key=key)`，commit，`created = True`；否则 `created = False`。
  - 返回 `LoginByKeyResponse(access_token=create_access_token(user.id), user=serialize_user(user), created=created)`。
- `app/main.py` include user router。

- [ ] **步骤 4：运行测试验证通过**。**步骤 5：Commit / push / merge dev**（`feat(user): 实现余额查询、API Key 绑定与 API Key 登录`）。

---

### 任务 8：上游契约实测（真实 Key）

**分支：** `feature/upstream-probe`

**文件：**
- 创建：`backend/scripts/probe_upstream.py`
- 修改（视实测结果）：`docs/superpowers/specs/2026-12-23-deepseek-chat-design.md` §10.4 回填结论；如结论与暂定默认不同，同步修改 `routers/chat.py`、前端任务 12/13 的相应实现与测试

- [ ] **步骤 1：写探测脚本**

`backend/scripts/probe_upstream.py`：读取环境变量 `DEEPSEEK_PROBE_API_KEY`（若未设置，尝试从 `backend/.env` 的 `DEEPSEEK_API_KEY`/`DEEPSEEK_PROBE_API_KEY` 行读取，不打印 Key），依次执行并打印 JSON 摘要：
1. `GET /user/balance` → 打印 is_available 与 CNY total_balance。
2. `deepseek-flash` + `thinking: enabled` 流式请求「用一句话介绍昆明」→ 采样统计：`reasoning_content` 片段数、`content` 片段数、`delta.title`（若带 `title: {"enabled": true}`）、`finish_reason`。
3. `deepseek-flash` + `thinking: enabled` + `tools: [{"type":"deepseek_web_search"}]` 流式请求「今天昆明天气怎么样？」→ 打印 `server_tool_event` 的 type/step/action 样例、最终 chunk 中 `delta.server_tool_calls` 与 `delta.annotations` 的键结构（截断打印）、`reasoning_content` 最后一步切分情况。
4. `deepseek-v4-pro` + `tools: [{"type":"deepseek_web_search"}]` → 打印 HTTP 状态码或流式结果（验证是否支持联网搜索）。
5. 用第 3 步同一会话追加第二轮（带 tools，历史 assistant 带 `reasoning_content`（最后一步）与 `server_tool_calls`）→ 打印是否 200；再测一次历史中带 `reasoning_content: ""` 的 assistant 是否被接受。

- [ ] **步骤 2：用户提供 Key 后运行**

用户把测试 Key 发给实现者（或自行写入 `backend/.env` 的 `DEEPSEEK_PROBE_API_KEY=...`），运行：
`cd backend && .venv/Scripts/python.exe scripts/probe_upstream.py`
成功标准：五项探针全部有输出（不崩溃）。

- [ ] **步骤 3：回填结论**

把探针输出结论写入设计文档 §10.4（表格：项目 / 实测结果 / 采取的行为）。重点：
- v4 Pro + `deepseek_web_search` 可用 → 去掉 `WEB_SEARCH_REQUIRES_FLASH` 校验与前端禁用（同步更新测试与任务 12/13）；不可用 → 保持现状并记录错误信息。
- 空 `reasoning_content` 是否被接受 → 若不被接受，调整 `build_upstream_messages`（例如无思考历史不传该字段 / 传其他值）并补测试。

- [ ] **步骤 4：Commit / push / merge dev**（`docs(upstream): 回填 DeepSeek 上游契约实测结论`）。
  *若尚未拿到 Key：本任务暂停执行，继续任务 9；在任务 15 的交付说明中把「真实 Key 实测」列为待办，并在拿到 Key 后回到本任务补做。*

---

### 任务 9：前端脚手架与登录注册

**分支：** `feature/frontend-scaffold`

**文件：**
- 创建（脚手架生成）：`frontend/package.json`、`frontend/package-lock.json`、`frontend/index.html`、`frontend/vite.config.ts`、`frontend/tsconfig*.json`、`frontend/src/main.tsx`、`frontend/src/App.tsx`、`frontend/src/index.css`、`frontend/src/vite-env.d.ts`
- 创建：`frontend/src/types.ts`、`frontend/src/api/client.ts`、`frontend/src/api/auth.ts`、`frontend/src/context/AuthContext.tsx`、`frontend/src/components/Toast.tsx`、`frontend/src/pages/LoginPage.tsx`、`frontend/src/pages/RegisterPage.tsx`、`frontend/src/pages/ChatPage.tsx`（最小占位：问候语 + 退出按钮）
- 测试：`frontend/src/api/__tests__/client.test.ts`（vitest）

- [ ] **步骤 1：切分支并生成脚手架**

```bash
git checkout dev && git checkout -b feature/frontend-scaffold
# 在仓库根目录（deepseek-chat/）执行
npm create vite@latest frontend -- --template react-ts
cd frontend && npm install
npm install react-router-dom react-markdown remark-gfm rehype-highlight highlight.js lucide-react
npm install -D tailwindcss @tailwindcss/vite vitest
```

- [ ] **步骤 2：配置**

- `vite.config.ts`：`plugins: [react(), tailwindcss()]`；`server: { port: 5173, proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } } }`；`test: { environment: "node" }`（用 `/// <reference types="vitest/config" />` 或 `defineConfig` from `vitest/config`）。
- `package.json` scripts：`"dev": "vite"`, `"build": "tsc -b && vite build"`, `"test": "vitest run"`, `"preview": "vite preview"`。
- `src/index.css`：`@import "tailwindcss";` + 基础样式（`html, body, #root { height: 100% }`、系统字体栈、滚动条、`@import "highlight.js/styles/github.css";` 放最前）。
- 清理 Vite 默认的 `App.css`/示例内容。

- [ ] **步骤 3：写失败的测试（vitest）**

```ts
// src/api/__tests__/client.test.ts
import { parseErrorResponse } from "../client";
import { expect, test } from "vitest";

test("parseErrorResponse prefers detail.code/detail.message", () => {
  const e1 = parseErrorResponse(400, { detail: { code: "X", message: "出错了" } });
  expect(e1).toMatchObject({ status: 400, code: "X", message: "出错了" });
  const e2 = parseErrorResponse(422, { detail: [{ msg: "bad" }] });
  expect(e2.code).toBe("VALIDATION_ERROR");
  expect(e2.message).toBeTruthy();
});
```

- [ ] **步骤 4：运行 `npm test` 验证失败**（模块不存在）。

- [ ] **步骤 5：实现**

- `src/types.ts`：`User { id; username; has_api_key; api_key_masked }`、`TokenResponse`、`LoginByKeyResponse`、`ModelId = "deepseek-flash" | "deepseek-v4-pro"`、`PromptOptions`、`Conversation`、`Message`、`Citation`、`BalanceInfo`、`ChatStreamRequest`、`SearchEvent`、`ToolCall`、`Source`（字段与后端 schemas 对齐；时间字段为 string）。
- `src/api/client.ts`：
  - `export class ApiError extends Error { status: number; code: string; }`。
  - `parseErrorResponse(status: number, data: unknown): ApiError`（`detail.code/message`；`detail` 为数组（422）→ code `VALIDATION_ERROR`、message 取第一条 `msg` 或 `"请求参数有误"`；其他 → code `UNKNOWN_ERROR`、message `"请求失败"`）。
  - token 存取：`const TOKEN_KEY = "ds_token"`；`getToken()`、`setToken(token | null)`。
  - `apiRequest<T>(path: string, opts?: { method?: string; body?: unknown; signal?: AbortSignal }): Promise<T>`：`fetch("/api" + path, ...)`，带 `Authorization`；`!res.ok` → `parseErrorResponse` 后 `throw`；若 status 401 → `setToken(null)` 并 `window.dispatchEvent(new Event("auth:unauthorized"))`；`res.status === 204` 返回 `undefined as T`；否则 `res.json()`。
  - `apiNoAuthRequest` 或 `apiRequest` 增加 `auth?: boolean` 选项（登录/注册/Key 登录不带 token）。
- `src/api/auth.ts`：`register(username, password)`、`login(username, password)`、`loginByKey(apiKey)`、`fetchMe()`（对应 `POST /api/auth/register|login|login-by-key`、`GET /api/auth/me`）。
- `src/context/AuthContext.tsx`：`AuthProvider` + `useAuth()`：状态 `user: User | null`、`token: string | null`、`initializing: boolean`；`useEffect` 启动时：无 token → `initializing=false`；有 token → `fetchMe()` 成功设 user，失败 `setToken(null)`；监听 `window` 的 `auth:unauthorized` → 清空 user/token。方法：`login(username, password)`、`loginWithKey(apiKey)`、`register(username, password)`（成功后 `setToken` 并 `setUser`）、`logout()`、`updateUser(patch: Partial<User>)`。
- `src/components/Toast.tsx`：`ToastProvider` + `useToast()` → `show(message: string, type?: "error" | "success")`；固定在顶部居中，`setTimeout` 3 秒消失。
- `src/pages/LoginPage.tsx`：居中卡片；DeepSeek 字标（简单 SVG + `deepseek` 文本）；两个 Tab「账号登录」「API Key 登录」：
  - 账号登录：用户名、密码（带显示/隐藏）、提交按钮（loading 禁用）、`auth.login` 成功后 `navigate("/")`；失败内联显示 `err.message`。
  - API Key 登录：密码型输入框（带显示/隐藏）、提示语「输入你的 DeepSeek API Key，将自动登录；首次使用会自动创建账号」、提交 → `auth.loginWithKey` → `navigate("/")`；失败内联显示。
  - 底部链接「还没有账号？立即注册」→ `/register`。
- `src/pages/RegisterPage.tsx`：用户名、密码、确认密码；前端校验（用户名 3–20 不含空白、密码 6–64、两次一致）；提交 `auth.register` → `/`；失败显示错误；底部「已有账号？去登录」。
- `src/pages/ChatPage.tsx`（最小版）：显示「DeepSeek 聊天页面」+ 当前用户名 + 退出按钮（调用 `auth.logout()`）。
- `src/App.tsx`：`<BrowserRouter>` + 路由 `/login`、`/register`（已登录则 `<Navigate to="/" replace />`）、`/`（`initializing` 时显示 loading；未登录 `<Navigate to="/login" replace />`；已登录渲染 `ChatPage`）、`*` → `/`。
- `src/main.tsx`：`<AuthProvider><ToastProvider><App /></ToastProvider></AuthProvider>`。

- [ ] **步骤 6：验证**

`cd frontend && npm test`（1 passed）与 `npm run build`（成功，无 TS 错误）。

- [ ] **步骤 7：Commit / push / merge dev**（`feat(frontend): 搭建 React 前端与登录注册页面`）。

---

### 任务 10：聊天页骨架与会话管理

**分支：** `feature/frontend-chat-shell`

**文件：**
- 创建：`frontend/src/api/conversations.ts`、`frontend/src/api/user.ts`（`getBalance`）、`frontend/src/utils/format.ts`、`frontend/src/components/Sidebar.tsx`、`ConversationItem.tsx`、`ConfirmDialog.tsx`
- 修改：`frontend/src/pages/ChatPage.tsx`（布局：Sidebar + 主区空状态 + 消息列表占位渲染 + 加载历史）
- 测试：`frontend/src/utils/__tests__/format.test.ts`

- [ ] **步骤 1：写失败的测试**

```ts
// src/utils/__tests__/format.test.ts
import { formatBalanceText } from "../format";
test("formatBalanceText", () => {
  expect(formatBalanceText(null)).toBe("未设置 API Key");
  expect(formatBalanceText({ has_api_key: true, valid: false, masked_key: "sk-****abcd" })).toBe("获取失败");
  expect(formatBalanceText({ has_api_key: true, valid: true, currency: "CNY", total_balance: "11.87", masked_key: "sk-****abcd" })).toBe("CNY 11.87");
});
```

- [ ] **步骤 2：运行 `npm test` 验证失败**。

- [ ] **步骤 3：实现**

- `src/utils/format.ts`：`formatBalanceText(b: BalanceInfo | null) -> string`（无/`!has_api_key` → `"未设置 API Key"`；`!valid` → `"获取失败"`；否则 `"${b.currency} ${b.total_balance}"`）。
- `src/api/conversations.ts`：`listConversations()` → `GET /conversations`；`createConversation(model?)` → `POST /conversations`；`renameConversation(id, title)` → `PATCH /conversations/{id}`；`deleteConversation(id)` → `DELETE`；`getConversationMessages(id)` → `GET /conversations/{id}/messages`。返回已解析的 TS 类型。
- `src/api/user.ts`：`getBalance(): Promise<BalanceInfo>` → `GET /user/balance`。
- `Sidebar.tsx` props：`conversations, activeId, onSelect(id), onNew(), onRename(id, title), onDelete(id), balance, onLogout(), username`。布局：宽 260px、`bg-[#f9fafb]`、右边框；顶部「＋ 新建对话」按钮（全宽圆角边框）；中间 `flex-1 overflow-y-auto` 会话列表；底部：余额行 `余额：{formatBalanceText(balance)}`、用户名 + 「退出」按钮（`更换 API Key` 入口在任务 13 加入）。
- `ConversationItem.tsx`：标题截断；悬停显示编辑/删除图标（lucide `Pencil`/`Trash2`）；编辑态为 `<input>`（Enter 提交 `onRename`、Esc 取消、失焦提交非空值）；点击整行 `onSelect`；选中项 `bg-gray-200/70`。
- `ConfirmDialog.tsx`：通用弹窗（title、message、取消/确认按钮）；遮罩点击取消。
- `ChatPage.tsx`（本任务版）：
  - 状态：`conversations`、`activeId: number | null`、`messages: Message[]`、`balance: BalanceInfo | null`、`loadingMessages`、`renamingId`（由 ConversationItem 内部处理即可）。
  - 挂载时 `listConversations()` 与 `getBalance()`（失败静默→ null）。
  - `selectConversation(id)`：`getConversationMessages(id)` → 设 `messages`、`activeId`。
  - `newChat()`：若当前有会话且 `messages.length === 0 && activeConversation.title === "新对话"` → 不重复创建；否则 `createConversation()` → 插入列表头、选中、清空消息。
  - `handleRename`：调用 API 成功后更新列表项；失败 toast。
  - `handleDelete`：打开确认框；确认后 `deleteConversation` → 移除列表项；若删的是当前会话 → `activeId=null; messages=[]`。
  - 主区：白色背景；空状态居中（"我是 DeepSeek，很高兴见到你！" + 副标题）；有消息时 `max-w-[820px] mx-auto px-4 py-6` 列表：user 靠右气泡、assistant 左对齐纯文本 `whitespace-pre-wrap`（任务 11 将替换为 Markdown 渲染）。底部暂时留空占位区（任务 11 加入 Composer）。
  - 退出：`auth.logout()`。
  - 窄屏适配（<768px）：侧栏默认隐藏，主区顶栏显示汉堡按钮（`Menu` 图标）切换侧栏显示（`fixed inset-y-0 left-0 z-30` + 半透明遮罩）。
  - 提供 `refreshBalance()` helper：`getBalance()` 成功 → `setBalance(b)`；失败 → `setBalance({ has_api_key: user.has_api_key, valid: false, masked_key: user.api_key_masked })`（任务 11/13 复用）。
- `App.tsx` 无需改路由（`/` 仍渲染 ChatPage）。

- [ ] **步骤 4：验证** `npm test`、`npm run build` 通过。

- [ ] **步骤 5：Commit / push / merge dev**（`feat(frontend): 实现聊天页布局与会话管理界面`）。

---

### 任务 11：流式聊天、Markdown 渲染与深度思考

**分支：** `feature/frontend-streaming`

**文件：**
- 创建：`frontend/src/utils/sse.ts`、`frontend/src/api/chat.ts`、`frontend/src/components/ChatMessage.tsx`、`MarkdownRenderer.tsx`、`ReasoningPanel.tsx`、`Composer.tsx`
- 修改：`frontend/src/pages/ChatPage.tsx`（发送 / 停止 / 重新生成 / 复制 / 自动滚动 / 标题更新）
- 测试：`frontend/src/utils/__tests__/sse.test.ts`

- [ ] **步骤 1：写失败的测试**

```ts
// src/utils/__tests__/sse.test.ts
import { createSSEParser } from "../sse";

test("parses events split across chunks and multiple events per chunk", () => {
  const out: Array<{ event: string; data: any }> = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: content\ndata: {"del');
  p.push('ta":"你"}\n\nevent: content\ndata: {"delta":"好"}\n\n');
  expect(out).toEqual([
    { event: "content", data: { delta: "你" } },
    { event: "content", data: { delta: "好" } },
  ]);
});

test("handles CRLF, multi-line data, and ignores malformed JSON", () => {
  const out: any[] = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: done\r\ndata: {"a":\r\ndata: 1}\r\n\r\nevent: content\ndata: {bad}\n\n');
  expect(out).toEqual([{ event: "done", data: { a: 1 } }]);
});

test("flush handles trailing event without blank line", () => {
  const out: any[] = [];
  const p = createSSEParser((e) => out.push(e));
  p.push('event: error\ndata: {"message":"x"}');
  p.flush();
  expect(out).toEqual([{ event: "error", data: { message: "x" } }]);
});
```

- [ ] **步骤 2：运行 `npm test` 验证失败**。

- [ ] **步骤 3：实现**

- `src/utils/sse.ts`：`export interface SSEEvent { event: string; data: any }`；`export function createSSEParser(onEvent: (ev: SSEEvent) => void): { push(chunk: string): void; flush(): void }`：内部 `buffer`，push 时把 `\r\n` 替换为 `\n`，循环按 `\n\n` 切块；每块按行解析 `event:` 与多个 `data:` 行（`join("\n")`），JSON.parse 失败则忽略该事件；`flush()` 若 buffer 剩余非空按同一逻辑解析一次后清空。
- `src/api/chat.ts`：
  - 类型 `ChatStreamRequest { conversation_id: number; content?: string; model?: ModelId; thinking?: boolean; web_search?: boolean; regenerate?: boolean }`。
  - `ChatStreamHandlers { onMeta?(d); onReasoning?(d: {delta: string}); onContent?(d: {delta: string}); onSearch?(d: SearchEvent); onDone?(d: {assistant_message_id: number; conversation_id: number; title: string | null; finish_reason: string | null; annotations: Citation[] | null; usage: any}); onError?(d: {code: string; message: string; assistant_message_id?: number}) }`。
  - `export async function streamChat(body: ChatStreamRequest, handlers: ChatStreamHandlers, signal?: AbortSignal): Promise<void>`：`fetch("/api/chat/stream", { method: "POST", headers: { "Content-Type": "application/json", ...(token ? { Authorization: "Bearer " + token } : {}) }, body: JSON.stringify(body), signal })`；`!res.ok` → `throw parseErrorResponse(res.status, await res.json().catch(() => null))`；用 `res.body.getReader()` + `TextDecoder` + `createSSEParser`；按 `ev.event` 分发到 handlers；`reader.read()` 完成后 `parser.push(decoder.decode())` 与 `parser.flush()`；中止时抛出 `AbortError`（调用方识别 `err.name === "AbortError"`）。
- `src/components/MarkdownRenderer.tsx`：`react-markdown` + `remark-gfm` + `rehype-highlight`；`components` 覆盖：`a` 加 `target="_blank" rel="noreferrer"`；`pre` 用内部 `CodeBlock` 包一层（右上角显示语言标签 + 复制按钮，点击从 `ref.current.innerText` 复制）；`code` 行内样式；`table` 外包 `overflow-x-auto`。`className="md-content"` 配合 `index.css` 中自定义 Markdown 样式（h1–h4、p、ul/ol、li、blockquote、code、pre、table、a、hr、strong、img 等）。props：`content: string`、`annotations?: Citation[] | null`（任务 12 使用，本任务可先忽略）。
- `src/components/ReasoningPanel.tsx`：props `{ content: string; streaming: boolean; seconds: number }`；本地 `expanded` 状态；`useEffect`：`streaming && !hasContent?` 由父组件传 `hasAnswer` 或直接：在 ChatMessage 中控制默认——思考中自动展开、正文开始后自动收起（用 `useEffect` 监听 `streaming` 与 `content`）；标题：`streaming` → `"思考中…"`，否则 `` `已深度思考（用时 ${seconds || 1} 秒）` ``；右侧 ChevronDown/Right 图标；内容区 `MarkdownRenderer`（灰色小字 `text-sm text-gray-500 border-l-2 border-gray-200 pl-3`）。
- `src/components/Composer.tsx`：props：
  ```ts
  interface ComposerProps {
    value: string; onChange(v: string): void;
    onSend(): void; onStop(): void; streaming: boolean;
    thinking: boolean; onThinkingChange(v: boolean): void;
    disabled?: boolean;
    centerSlot?: React.ReactNode;   // 任务 12/13 注入联网搜索开关与模型选择
    hint?: string | null;          // 例如「联网搜索仅支持 DeepSeek-V4.1-Flash 模型」
  }
  ```
  布局：外层 `max-w-[820px] w-full mx-auto`；卡片 `rounded-3xl border border-gray-200 bg-white shadow-sm px-4 pt-3 pb-2`；`<textarea>` 自动增高（`rows=1`，`style.height="auto"` → `scrollHeight`，最大 160px），placeholder「给 DeepSeek 发送消息」；Enter 发送（`!e.shiftKey && !e.nativeEvent.isComposing`）→ `preventDefault(); onSend()`；Shift+Enter 换行。底部行：左侧「深度思考」胶囊开关（`active: bg-blue-50 text-blue-600 border-blue-200`，`inactive: border-gray-200 text-gray-500`）；`centerSlot`；右侧发送按钮（`w-9 h-9 rounded-full bg-[#4d6bfe] text-white`，空闲显示 `ArrowUp`；`streaming` 时显示 `Square` 停止图标且点击 `onStop()`；输入为空且非流式时禁用）；`hint` 显示为小字提示。Composer 本任务渲染时若没有 `centerSlot` 则渲染一个静态模型标签「DeepSeek-V4.1-Flash」占位？——不：模型选择器在任务 13 加入，本任务可在 Composer 默认右侧只放发送按钮；任务 13 用 `centerSlot` 注入 `ModelSelector`。
- `ChatMessage.tsx`：props `{ message: Message; isLastAssistant: boolean; onRegenerate(): void; streaming: boolean }`。
  - `reasoningContent` 非空或 `message.thinking_enabled` 且流式中 → 先渲染 `ReasoningPanel`；`reasoningSeconds` 计算：从 `message.reasoningStartedAt`/`reasoningEndedAt`? 简化：ChatPage 在消息对象上维护 `meta?: { reasoningSeconds: number; reasoningExpanded?: boolean }`；ChatMessage 用 `message.reasoningSeconds ?? 1`。在流式对象上：收到首个 reasoning 事件时记录 `reasoningStartedAt = Date.now()`；收到首个 content 事件或 `done` 时记录 `reasoningSeconds = Math.max(1, Math.round((Date.now() - startedAt) / 1000))`。
  - 正文：`<MarkdownRenderer content={message.content} annotations={message.annotations} />`；流式且无内容无思考时显示「正在思考…」脉冲小点。
  - `message.status === "error"` 且 `message.error` → 错误提示块（红色/灰底）：「生成失败：{error}」+「重新生成」按钮（若 `isLastAssistant`）。
  - `message.status === "stopped"` → 内容下方小字「已停止生成」。
  - `finish_reason === "length"` → 「回答已达长度上限」；`content_filter` → 「内容被安全策略拦截」。
  - 操作行（`!streaming && message.status === "done" && message.content`）：`复制`（`navigator.clipboard.writeText(message.content)`，短暂显示「已复制」）与 `重新生成`（仅 `isLastAssistant` 时显示）。流式中不显示操作行。
  - 用户消息：`flex justify-end`，气泡 `bg-[#eff6ff] text-gray-900 rounded-2xl px-4 py-2.5 max-w-[75%] whitespace-pre-wrap break-words`。助手消息：整行左对齐无气泡。
- `ChatPage.tsx` 集成：
  - 新增状态：`input`、`thinking`、`model`（`"deepseek-flash"`）、`webSearch`（`false`）、`streaming: boolean`、`controllerRef = useRef<AbortController | null>(null)`、`pendingRef = useRef<Promise<void> | null>(null)`、`scrollRef`、`nearBottomRef`（滚动监听：距底 <80px 视为在底部）。
  - 消息对象在流式期间附加字段（扩展 `Message` 可选字段）：`streaming?: boolean; error?: string; searchEvents?: SearchEvent[]; reasoningStartedAt?: number; reasoningSeconds?: number; meta?: { ... }`。
  - `send()`：
    1. `const text = input.trim()`；空或 `streaming` → 返回。若无 `user.has_api_key` → `toast.show("请先设置 DeepSeek API Key", "error")` 并打开 API Key 弹窗入口回调（任务 13 接上，本任务先 toast 即可）。
    2. 若 `activeId == null` → 先 `createConversation(model)` → 加入列表并设为当前。记 `cid`。
    3. 清空输入；追加 user 消息（临时 `id: null`）与 assistant 占位消息（`id: null, role: "assistant", content: "", reasoning_content: "", streaming: true, status: "streaming", model, thinking_enabled: thinking, web_search_enabled: webSearch, searchEvents: []`）；设置 `streaming = true`。
    4. `const ctrl = new AbortController(); controllerRef.current = ctrl`；`pendingRef.current = streamChat({...}, handlers, ctrl.signal).catch(...)`。
    5. handlers 用函数式 `setMessages(prev => prev.map(...))` 按占位消息在数组中的下标（发送时捕获 `const idx = prev.length`）更新：
       - `onMeta`: 设置对应 user 临时消息的 `id = user_message_id`。
       - `onReasoning`: 追加 `reasoning_content`；若首次则记录 `reasoningStartedAt = Date.now()`。
       - `onContent`: 追加 `content`；若首次 content 且存在 `reasoningStartedAt` 则计算 `reasoningSeconds`。
       - `onSearch`: `searchEvents = [...(searchEvents ?? []), ev]`。
       - `onDone`: 写 `id = assistant_message_id`、`status = "done"`、`streaming = false`、`annotations`、`finish_reason`、`title` 更新会话列表（若 `title` 非空则更新该会话标题并把该会话移到列表最前，同时 `updated_at` 用当前时间）；计算 `reasoningSeconds`（若尚未）；之后 `refreshBalance()`（任务 10 的 `getBalance`）。
       - `onError`: 写 `error = message`、`status = "error"`、`streaming = false`。
    6. `await pendingRef.current`；若因 `AbortError`：占位消息 `status = "stopped"`、`streaming = false`；若它既无内容也无思考也无搜索事件且无错误 → 从 `messages` 中移除该占位（`setMessages` 过滤 `id == null && streaming` 的那条）。其它非 Abort 异常（如请求前校验返回 400）：移除占位、恢复输入为 `text`、`toast.show(err.message, "error")`。最后 `streaming = false; controllerRef.current = null; pendingRef.current = null`。
  - `stop()`：`controllerRef.current?.abort()`。
  - `regenerate()`：要求最后一条是 assistant 且 `!streaming`；将最后一条替换为占位（保留其 `model/thinking_enabled/web_search_enabled`），`streamChat({ conversation_id: activeId, regenerate: true }, handlers, signal)`，处理逻辑同上（`onDone` 用新 id/annotations 等覆盖）。
  - `switchConversation` / `newChat` / `deleteConversation` 等：若正在流式，先 `stop()` 并 `await pendingRef.current.catch(() => {})`，再执行切换动作。
  - 加载历史消息（`getConversationMessages`）时消息直接映射为 `Message`，并将 `model` 设为 `conversation.model`。
  - 自动滚动：`useEffect` 依赖 `messages`：若 `nearBottomRef.current` 则 `scrollRef.current.scrollTo({ top: scrollHeight })`；`onScroll` 更新 `nearBottomRef`。
  - 布局：侧栏（任务 10）不变；主区 `flex-1 flex flex-col min-w-0`：可滚动消息区 `flex-1 overflow-y-auto` + 底部 `<Composer ... />`（`onSend={send}`, `onStop={stop}`, `thinking`, `onThinkingChange={setThinking}`）。
  - ChatMessage 传入 `streaming={streaming && idx === lastAssistantIndex}`，`isLastAssistant={idx === lastAssistantIndex}`。

- [ ] **步骤 4：验证** `npm test`、`npm run build` 通过；启动后端（uvicorn）与 `npm run dev`，在浏览器手测：发送消息流式出现、Markdown 渲染、深度思考面板、停止、重新生成、复制。

- [ ] **步骤 5：Commit / push / merge dev**（`feat(chat-ui): 实现 SSE 流式聊天、Markdown 渲染与深度思考`）。

---

### 任务 12：联网搜索前端

**分支：** `feature/frontend-search`

**文件：**
- 创建：`frontend/src/utils/searchEvents.ts`、`frontend/src/utils/citations.ts`、`frontend/src/components/SearchPanel.tsx`
- 修改：`frontend/src/components/ChatMessage.tsx`、`Composer.tsx`、`frontend/src/pages/ChatPage.tsx`、`frontend/src/types.ts`（如缺）
- 测试：`frontend/src/utils/__tests__/searchEvents.test.ts`、`citations.test.ts`

- [ ] **步骤 1：写失败的测试**

```ts
// searchEvents.test.ts
import { collectSources, searchEventsFromServerToolCalls } from "../searchEvents";

const toolCalls = [{ index: 0, reasoning_content: "", calls: [
  { index: 0, id: "c1", type: "deepseek_web_search", kind: "search", action: { type: "search", queries: ["昆明天气"] }, status: "completed",
    sources: [{ url: "https://a.com", title: "A", site_name: "A站" }, { url: "https://b.com", title: "B" }] },
  { index: 1, id: "c2", type: "deepseek_web_search", kind: "search", action: { type: "search", queries: ["昆明 明天"] }, status: "completed",
    sources: [{ url: "https://a.com", title: "A" }] },
]}];
test("searchEventsFromServerToolCalls flattens steps into started/completed events", () => {
  const evs = searchEventsFromServerToolCalls(toolCalls);
  expect(evs.map((e) => `${e.type}:${e.call!.id}`)).toEqual(["call_started:c1", "call_completed:c1", "call_started:c2", "call_completed:c2"]);
});
test("collectSources dedupes by url and includes page", () => {
  const evs = searchEventsFromServerToolCalls(toolCalls);
  expect(collectSources(evs).map((s) => s.url)).toEqual(["https://a.com", "https://b.com"]);
});
```

```ts
// citations.test.ts
import { insertCitationMarkers } from "../citations";
const anno = (url: string, start: number, end: number) => ({ type: "url_citation", url_citation: { url, title: url, start_index: start, end_index: end } });

test("inserts superscript-style markdown links at code point positions", () => {
  expect(insertCitationMarkers("你好世界", [anno("https://a.com", 0, 2)])).toBe("你好[1](https://a.com)世界");
});
test("handles emoji code points and multiple annotations in any order", () => {
  expect(insertCitationMarkers("😀hi", [anno("https://b.com", 2, 4), anno("https://a.com", 0, 1)])).toBe("😀[1](https://a.com)hi[2](https://b.com)");
});
test("ignores out-of-range annotations", () => {
  expect(insertCitationMarkers("abc", [anno("https://a.com", 0, 99)])).toBe("abc");
});
```

- [ ] **步骤 2：运行 `npm test` 验证失败**。

- [ ] **步骤 3：实现**

- `searchEvents.ts`：
  - `searchEventsFromServerToolCalls(toolCalls: any[] | null | undefined): SearchEvent[]`：遍历每个 step，对每个 call 产出 `{ type: "call_started", step: step.index, call }` 与 `{ type: "call_completed", step: step.index, call }`（call 原样）。
  - `collectSources(events: SearchEvent[]): Source[]`：按 `call_completed` 的 `call.sources` 收集；`call.page` 若有也应收集（转成 `{url, title}`）；按 url 去重（保序）。
  - `getSourcesForMessage(message: Message): Source[]`：优先用 `message.searchEvents` 中 `call_completed` 的 sources；若没有但有 `message.server_tool_calls` → 用 `searchEventsFromServerToolCalls` → `collectSources`。
- `citations.ts`：
  - `insertCitationMarkers(content: string, annotations: Citation[] | null | undefined): string`：只用 `type === "url_citation"` 且 `0 <= start_index < end_index <= 码点长度` 的项；把 content 按 `Array.from(content)` 拆成码点数组；按 `end_index` 分组；从尾部往前插入 `[\${n}](\${escapedUrl})`（`n` 为按 `start_index` 升序编号 1..k）；url 中的 `(` `)` 空格做 `%28/29/20` 转义。
  - `citationLinks(annotations): {n, url, title}[]`（供来源列表展示；title 缺失用 url）。
- `SearchPanel.tsx`：props `{ events: SearchEvent[]; serverToolCalls?: any[] | null }`；若 `events` 为空但 `serverToolCalls` 存在 → 内部用 `searchEventsFromServerToolCalls` 生成；收集 `sources = collectSources(events)`；渲染：
  - 每个 `call_started`：按 `call.action.type` 渲染行：
    - `search`：`正在搜索：${queries.join("、")}`，图标 `Search`；
    - `open_page`：`正在打开网页：${title || url}`，图标 `Globe`；
    - `find_in_page`：`页内查找：${pattern}`；
    - `read_link`：`阅读链接：${url}`。
  - `call_completed` 更新对应 `call.id` 行的状态：`status === "failed"` → `搜索失败`；`search` 完成 → `已搜索：${queries.join("、")}`；附带 sources 数量。
  - 来源卡片：`sources.slice(0, 8)` 渲染为小卡片网格/列表（`<a target="_blank" rel="noreferrer">`，显示 `title || url` 与 `site_name`），超过 8 个时「展开全部」。
  - 面板样式：浅灰边框圆角卡片、`text-sm text-gray-600`、放在回答正文上方。
- `ChatMessage.tsx`：在正文之前渲染 `SearchPanel`（条件：`message.searchEvents?.length || message.server_tool_calls?.length`）；正文传给 `MarkdownRenderer` 的 `annotations={message.annotations}`；回答下方若 `annotations` 非空渲染「参考来源」列表（`citationLinks(annotations)` → 编号链接 + title）；`bodyContent = insertCitationMarkers(message.content, message.annotations)` 传入 `MarkdownRenderer`（流式中无 annotations 时原样）。
- `Composer.tsx`：增加 props `webSearch: boolean; onWebSearchChange(v: boolean): void; webSearchDisabled?: boolean`；左侧在「深度思考」后渲染「联网搜索」开关胶囊；`webSearchDisabled` 时禁用（`opacity-50 cursor-not-allowed`）并设置 `title="联网搜索仅支持 DeepSeek-V4.1-Flash 模型"`。
- `ChatPage.tsx`：状态 `webSearch`；`streamChat({..., web_search: webSearch})`；`onSearch` handler 已收集 `searchEvents`（任务 11 已做）；加载历史消息时 `searchEvents` 留空由 `server_tool_calls` 驱动 `SearchPanel`；当 `model === "deepseek-v4-pro"` 时强制 `setWebSearch(false)`（同时传给 Composer `webSearchDisabled`）。

- [ ] **步骤 4：验证** `npm test`、`npm run build` 通过；浏览器手测：开启联网搜索提问，出现搜索过程/来源/引用；切换 v4 Pro 时联网开关禁用并自动关闭。

- [ ] **步骤 5：Commit / push / merge dev**（`feat(search-ui): 实现联网搜索过程展示、引用与开关`）。

---

### 任务 13：模型切换、余额与更换 API Key 弹窗

**分支：** `feature/frontend-model-apikey`

**文件：**
- 修改：`frontend/src/api/user.ts`（追加 `updateApiKey`）、`frontend/src/components/Sidebar.tsx`、`Composer.tsx`、`ChatPage.tsx`
- 创建：`frontend/src/components/ModelSelector.tsx`、`frontend/src/components/ApiKeyDialog.tsx`

- [ ] **步骤 1：实现**

- `src/api/user.ts` 追加：`updateApiKey(apiKey: string): Promise<BalanceInfo>` → `PUT /user/api-key` `{ api_key }`。
- `src/components/ModelSelector.tsx`：
  - 导出常量 `MODELS = [{ id: "deepseek-flash", name: "DeepSeek-V4.1-Flash", description: "响应更快，适合日常对话" }, { id: "deepseek-v4-pro", name: "DeepSeek-V4-Pro", description: "能力更强，适合复杂任务" }] as const`。
  - props `{ value: ModelId; onChange(id: ModelId): void; disabled?: boolean }`；按钮显示当前 `name` + `ChevronDown`；点击展开向上弹出菜单（`absolute bottom-full right-0 mb-2 w-64 rounded-xl border bg-white shadow-lg p-1.5 z-20`）；每项显示 name、description、当前项 `Check` 图标；点击项 → `onChange(id)` 并关闭；点击外部关闭（`useEffect` 监听 `mousedown`）。
- `src/components/ApiKeyDialog.tsx`：props `{ open: boolean; onClose(): void; onSaved(balance: BalanceInfo): void }`。
  - 标题：`user.has_api_key ? "更换 API Key" : "设置 API Key"`；显示当前掩码（如有）；密码型输入框（带显示/隐藏）；提示：「API Key 仅保存在服务端，用于调用 DeepSeek API」「在 platform.deepseek.com 获取 API Key」；错误内联显示；`保存` 按钮 loading；提交 `updateApiKey(key)` → `auth.updateUser({ has_api_key: true, api_key_masked: res.masked_key })` → `onSaved(res)` → toast「API Key 已保存」→ 关闭；取消/遮罩关闭。空输入禁用保存。
- `Sidebar.tsx`：底部追加「更换 API Key」按钮（`onOpenApiKey` prop）；余额刷新由父组件传入。
- `Composer.tsx`：复用任务 11 预留的 `centerSlot` prop，无需新增 props；由 ChatPage 传入 `<ModelSelector value={model} onChange={handleModelChange} disabled={streaming} />`。
- `ChatPage.tsx`：
  - 状态 `apiKeyDialogOpen`；`openApiKeyDialog()`；发送前无 `user.has_api_key` → `toast.show("请先设置 DeepSeek API Key", "error")` + `setApiKeyDialogOpen(true)`（替代任务 11 的仅 toast）。
  - `onApiKeySaved(balance)`：`setBalance(balance)`；输入框内容保持不变，用户再次点击发送即可。
  - `handleModelChange(id)`：`setModel(id)`；若 `id === "deepseek-v4-pro"` 则 `setWebSearch(false)` 并 `toast.show("联网搜索仅支持 DeepSeek-V4.1-Flash 模型", "error")`（仅在之前 webSearch 为 true 时提示）；模型选择随下一条消息由后端保存到会话。
  - 切换会话时 `setModel(conv.model)`；新建会话时保持当前 `model` 或默认 flash。
  - 复用任务 10 的 `refreshBalance()`：在 `onDone`（任务 11 已挂）与 `onApiKeySaved` 后调用。
  - 给 `Composer` 传 `centerSlot={<ModelSelector value={model} onChange={handleModelChange} disabled={streaming} />}`、`webSearch={webSearch}`、`onWebSearchChange={setWebSearch}`、`webSearchDisabled={model === "deepseek-v4-pro"}`（后三项任务 12 已加）。
  - 传 `onOpenApiKey={() => setApiKeyDialogOpen(true)}` 给 `Sidebar`。
- `LoginPage` 的 API Key 登录已在任务 9 实现；无需改动。

- [ ] **步骤 2：验证** `npm run build` 通过；浏览器手测：切换模型后发送，确认后端收到对应 model；余额显示；设置/更换 API Key（无效 key 报错、有效 key 保存并刷新余额）；退出后 API Key 登录。

- [ ] **步骤 3：Commit / push / merge dev**（`feat(frontend): 实现模型切换、余额展示与 API Key 弹窗`）。

---

### 任务 14：Docker 容器化、compose 与 README

**分支：** `feature/docker`

**文件：**
- 创建：`backend/Dockerfile`、`backend/.dockerignore`、`frontend/Dockerfile`、`frontend/nginx.conf`、`frontend/.dockerignore`、`docker-compose.yml`、`.env.example`
- 修改：`README.md`（完整重写）

- [ ] **步骤 1：实现容器文件**

- `backend/Dockerfile`：
  ```dockerfile
  FROM python:3.11-slim
  WORKDIR /app
  ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
  COPY requirements.txt .
  RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
  COPY app ./app
  EXPOSE 8000
  CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
  ```
- `backend/.dockerignore`：`.venv`、`__pycache__`、`*.pyc`、`tests`、`.pytest_cache`、`.env`、`scripts`。
- `frontend/Dockerfile`：
  ```dockerfile
  FROM node:20-alpine AS build
  WORKDIR /app
  COPY package*.json ./
  RUN npm config set registry https://registry.npmmirror.com && npm ci
  COPY . .
  RUN npm run build

  FROM nginx:alpine
  COPY --from=build /app/dist /usr/share/nginx/html
  COPY nginx.conf /etc/nginx/conf.d/default.conf
  EXPOSE 80
  ```
- `frontend/nginx.conf`：`server { listen 80; root /usr/share/nginx/html; index index.html; location /api/ { proxy_pass http://backend:8000; proxy_http_version 1.1; proxy_set_header Host $host; proxy_set_header X-Real-IP $remote_addr; proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; proxy_buffering off; proxy_cache off; proxy_read_timeout 600s; proxy_send_timeout 600s; } location / { try_files $uri $uri/ /index.html; } }`
- `frontend/.dockerignore`：`node_modules`、`dist`、`.vite`。
- `docker-compose.yml`：
  ```yaml
  services:
    mysql:
      image: mysql:8.0
      container_name: deepseek-mysql
      environment:
        MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD:-root}
        MYSQL_DATABASE: deepseek_chat
        MYSQL_USER: deepseek
        MYSQL_PASSWORD: ${MYSQL_PASSWORD:-deepseek123}
      command: --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci
      volumes:
        - mysql_data:/var/lib/mysql
      healthcheck:
        test: ["CMD-SHELL", "mysqladmin ping -h localhost -uroot -p$$MYSQL_ROOT_PASSWORD"]
        interval: 5s
        timeout: 5s
        retries: 30
    backend:
      build: ./backend
      container_name: deepseek-backend
      environment:
        DATABASE_URL: mysql+pymysql://deepseek:${MYSQL_PASSWORD:-deepseek123}@mysql:3306/deepseek_chat?charset=utf8mb4
        JWT_SECRET: ${JWT_SECRET:-change-me-in-production}
        DEEPSEEK_BASE_URL: https://api.deepseek.com
      depends_on:
        mysql:
          condition: service_healthy
      healthcheck:
        test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]
        interval: 10s
        timeout: 5s
        retries: 12
        start_period: 10s
    frontend:
      build: ./frontend
      container_name: deepseek-frontend
      ports:
        - "3000:80"
      depends_on:
        backend:
          condition: service_healthy
  volumes:
    mysql_data:
  ```
- `.env.example`（仓库根）：`MYSQL_ROOT_PASSWORD=root`、`MYSQL_PASSWORD=deepseek123`、`JWT_SECRET=change-me-in-production`。

- [ ] **步骤 2：重写 README.md**

内容：项目名称与一句话介绍；功能清单（7 项）；技术栈；架构图（文本）；目录结构；**本地开发**（1. 启动 MySQL 并建库 `deepseek_chat`；2. `cd backend && python -m venv .venv && pip install -r requirements.txt -r requirements-dev.txt`，复制 `.env.example` 为 `.env`；3. `uvicorn app.main:app --reload --port 8000`；4. `cd frontend && npm install && npm run dev`，访问 `http://localhost:5173`）；**Docker Compose**（复制 `.env.example` 为 `.env`，`docker compose up -d --build`，访问 `http://localhost:3000`，`docker compose ps` / `docker compose logs -f`）；环境变量表；API Key 使用说明（用户登录后填写，或 API Key 登录）；gitflow 说明（链接 `docs/GITFLOW.md`）；**验收对照表**（把设计文档 §15 的评分点逐条列成表格，标明实现位置/验证方法）。

- [ ] **步骤 3：容器验证（需要 Docker Desktop 与 WSL2 已就绪——首次需重启电脑）**

```bash
docker compose config -q
docker compose up -d --build
docker compose ps          # 三个容器 mysql/backend/frontend 均为 running/healthy
curl -s http://localhost:3000/api/health   # {"status":"ok","database":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/   # 200
```
再用 curl 走一遍注册 + 设置 API Key（如已有真实 Key）+ 聊天 SSE（验证 nginx 不缓冲、事件逐条到达）：
```bash
curl -N -X POST http://localhost:3000/api/chat/stream -H "Authorization: Bearer <token>" -H "Content-Type: application/json" -d '{"conversation_id": 1, "content": "你好"}'
```
预期：SSE 事件逐条输出。若 Docker 尚未就绪（未重启），记录到任务 15 验证流程，不阻塞提交。

- [ ] **步骤 4：Commit / push / merge dev**（`chore(docker): 添加前后端 Dockerfile、nginx 与 compose 三容器编排`）。

---

### 任务 15：验收走查、缺陷修复与 PR 合并

**分支：** 每个缺陷 `feature/fix-<topic>`（从 dev 切出并合回 dev）；无缺陷时本任务不新建分支。

- [ ] **步骤 1：完整回归**

1. 后端：`cd backend && .venv/Scripts/python.exe -m pytest -q` → 全部通过。
2. 前端：`cd frontend && npm test && npm run build` → 通过。
3. 启动本地后端（uvicorn，连本机 MySQL）与前端（Vite dev 或预览），按设计文档 §15 逐项手动验证：注册 → 自动登录 → 密码登录 → API Key 登录（新 Key 自动建号 / 已绑定直接登录）→ 填写/更换 API Key → 余额显示 → 新建会话 → 发送消息（Markdown 流式渲染）→ 深度思考开关 → 联网搜索开关（搜索过程/来源/引用）→ 模型切换（Flash / V4-Pro）→ 重命名 / 删除 / 切换会话 → 复制 / 重新生成 / 停止生成 → 刷新后历史恢复与角标/引用保留。
4. 记录缺陷清单；每个缺陷新建 `feature/fix-<topic>` 分支修复（TDD：先补测试再修），合回 dev 并 push。

- [ ] **步骤 2：Docker 联调（重启电脑后）**

启动 Docker Desktop，执行任务 14 步骤 3 的命令；`docker compose ps` 三容器正常、`http://localhost:3000` 全流程可用。

- [ ] **步骤 3：推送 dev 并创建 PR（GitHub API）**

```bash
git checkout dev && git push origin dev
```
用本机 GitHub 凭证取 token（`printf "protocol=https\nhost=github.com\n\n" | git credential fill`），调用：
`POST https://api.github.com/repos/3512603595-oss/zk1/pulls`，body：
```json
{
  "title": "feat: DeepSeek 聊天页面（dev → main）",
  "head": "dev",
  "base": "main",
  "body": "## 功能\n- 登录 / 注册 / API Key 登录\n- SSE 流式对话 + Markdown 流式渲染\n- 深度思考、联网搜索、模型切换\n- 会话管理（列表 / 新建 / 重命名 / 删除）\n- 余额与更换 API Key\n- Docker Compose 三容器\n\n## 验证\n- 后端 pytest 全部通过\n- 前端 vitest / build 通过\n- docker compose 三容器运行正常（如已验证）\n- 验收对照表见 README"
}
```
确认返回 `201` 且 PR 编号存在；随后 `PUT /repos/3512603595-oss/zk1/pulls/{number}/merge`，body `{"merge_method": "merge"}` → 返回 `200 merged: true`。

- [ ] **步骤 4：核对 main 保护与远程状态**

- `GET /repos/3512603595-oss/zk1/branches/main/protection`：若返回 404（用户尚未在网页设置），提醒用户按说明设置（Settings → Branches → Add branch protection rule → `main` → Require a pull request before merging + Do not allow bypassing + 关闭 Allow deletions / Allow force pushes）。
- 确认远程存在 `main`、`dev`、`feature/*` 分支；`main` 最新提交为 PR 的 merge commit；`git log --oneline --graph` 可见 main ← dev ← feature 历史。

- [ ] **步骤 5：最终交付说明**

给用户一份简短报告：已完成项、验收对照结果、如何本地启动 / Docker 启动、**待办事项**（如：真实 Key 的上游实测结果、main 保护是否已由用户在网页设置、是否需要重启后验证 Docker）。

- [ ] **步骤 6：提交并合并所有修复分支，推送 dev**（若步骤 1-2 产生过改动）。

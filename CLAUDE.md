# CLAUDE.md

DeepSeek 聊天页面（周考技能题）——React + FastAPI + MySQL + Docker Compose。

## 开始任何任务之前（Agent 必须遵守）

1. 阅读 `docs/GITFLOW.md` 与 `docs/superpowers/specs/2026-12-23-deepseek-chat-design.md`。
2. 确认当前分支是 `feature/<topic>`，且它从最新 `dev` 切出。
3. **绝不在 `main` 上 commit 或 push**；不在 `dev` 上直接开发功能。
4. 一个任务完成后：`git push -u origin feature/<topic>` → 切回 `dev` → `git merge --no-ff feature/<topic>` → `git push origin dev`。

## 目录

- `frontend/` — React（Vite + TypeScript + Tailwind）
- `backend/` — FastAPI（SQLAlchemy + MySQL + JWT）
- `docs/superpowers/specs/` — 设计文档
- `docs/superpowers/plans/` — 计划文档
- `docs/GITFLOW.md` — gitflow 规范
- `docker-compose.yml` — mysql / backend / frontend 三容器编排

## 约定

- 密钥只放本地 `.env`（已被 `.gitignore` 忽略），`.env.example` 只放占位值。
- 服务端不设默认 DeepSeek API Key；API Key 由用户登录后自行填写。
- 提交信息：Conventional Commits + 中文描述。
- 前端统一通过 `/api` 访问后端；开发时由 Vite proxy 转发到 `http://localhost:8000`。

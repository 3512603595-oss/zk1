# Gitflow 规范

本项目严格执行以下 gitflow 规则（周考评分项）。所有协作者与 AI Agent 必须遵守。

## 分支说明

| 分支 | 用途 | 规则 |
|---|---|---|
| `main` | 稳定可交付分支 | **禁止直接 commit / push / force push / 删除**；只接受来自 `dev` 的 Pull Request 合并 |
| `dev` | 集成分支 | 只接受 `feature/*` 分支以 `--no-ff` 方式合并；不在 `dev` 上直接开发功能 |
| `feature/<topic>` | 单个任务的开发分支 | 必须从最新 `dev` 切出；完成后合回 `dev` |

## 标准流程

```bash
# 1. 从最新 dev 切出 feature 分支
git checkout dev
git pull origin dev
git checkout -b feature/<topic>

# 2. 开发并小步提交（Conventional Commits）
git add <files>
git commit -m "feat(scope): 中文描述"

# 3. 推送到远程（保留分支历史作为过程证据）
git push -u origin feature/<topic>

# 4. 合并回 dev（保留 merge commit）
git checkout dev
git merge --no-ff feature/<topic> -m "Merge branch 'feature/<topic>' into dev"
git push origin dev
```

全部功能完成并验证通过后：

1. 推送 `dev` 到远程；
2. 在 GitHub 创建 `dev → main` 的 Pull Request，正文列出功能清单与验证结果；
3. 通过 PR 合并到 `main`（合并后不得删除或推送 main）。

## 禁止事项

- 在 `main` 上直接提交、推送、强推、删除（本地与远程）。
- 在 `dev` 上直接开发新功能。
- 跳过 feature 分支直接在 `dev` 开发。
- 把 `.env`、API Key、数据库密码等密钥提交进仓库。
- `.env.example` 只放占位示例值。

## 提交信息格式（Conventional Commits）

```
<type>(<scope>): <中文描述>
```

- type：`feat` / `fix` / `docs` / `test` / `refactor` / `chore` / `style`
- scope：`auth` / `chat` / `conversation` / `frontend` / `docker` / `docs` 等
- 示例：`feat(auth): 实现注册登录与 API Key 登录`、`chore(docker): 添加 compose 三容器编排`

## 远程仓库保护（main）

- 要求通过 Pull Request 合并（Enforce for administrators）；
- 禁止删除（Allow deletions 关闭）；
- 禁止强推（Allow force pushes 关闭）。

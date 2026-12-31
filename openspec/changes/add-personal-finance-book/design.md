## Context

仓库目前只有 README、LICENSE、openspec 目录和配色参考稿 `personalbook-styles.html`。目标是从零搭建一个个人记账 Web 应用：FastAPI 后端 + Vue 3/Vite 前端，后端同源托管前端静态产物，SQLite 单文件存储，多用户隔离，部署在 Windows 本机并通过 Cloudflare 隧道对外提供 HTTPS 访问。本机环境：Python 3.12、Node 22 / npm 10.9，无 `uv`。

## Goals / Non-Goals

**Goals:**

- 单进程 `python run.py` 启动，开发与生产同源，无需额外反代配置
- 多用户完全数据隔离，公网暴露下有基础防护（密码哈希、会话、登录锁定）
- 记账记录字段完整（类型、金额、分类、支付方式、日期、商家、标签、备注），支持筛选与增删改
- 费用类型 / 支付方式 / 标签可自定义，已使用项采用停用而非删除
- 月统计与年统计基于 SQL 聚合，前端纯 CSS 条形展示
- 三套配色主题从参考稿提取为 CSS 变量，手动切换并本地持久化
- 移动优先单列布局（内容区 ≤480px 居中）

**Non-Goals:**

- 不做公开自助注册（仅首个用户注册，其余由管理员创建）
- 不做多币种、账户余额/转账、预算提醒、导入导出、数据同步
- 不做 Docker、Windows 服务安装、自动化 HTTPS 证书管理（由 cloudflared 负责）
- 不做前端自动化测试，不引 UI 组件库 / 图表库 / 状态管理库 / ORM

## Decisions

### 1. 整体架构

```
┌──────────────┐   HTTPS (Cloudflare Tunnel) 或 http://127.0.0.1:8000
│  Browser     │──────────────────────────────────────────────┐
│  Vue 3 SPA   │                                              ▼
└──────────────┘                                     ┌──────────────────┐
                                                     │ FastAPI (uvicorn)│
                                                     │  /api/*  → 业务  │
                                                     │  其余路径 → dist │
                                                     └────────┬─────────┘
                                                              │ sqlite3 (stdlib)
                                                              ▼
                                                     data/finance.db (WAL)
```

- `run.py` 调用 `uvicorn` 启动 `backend.app:app`，默认 `127.0.0.1:8000`，支持 `HOST`/`PORT` 环境变量；开启 `--proxy-headers`（仅信任 `127.0.0.1`）以识别 cloudflared 传入的 `X-Forwarded-Proto`
- 后端路由：`/api/*` 为 JSON 接口；其余路径优先匹配 `frontend/dist` 静态文件，未命中且非 `/api` 时回退 `index.html`（支持 vue-router history 模式）
- 构建产物 `frontend/dist` 存在才挂载静态托管；未构建时 `/api` 仍可用

### 2. 数据存储

- 直接用 Python 标准库 `sqlite3`，不引 SQLAlchemy；每次请求打开连接（或按请求依赖注入），开启 `PRAGMA foreign_keys=ON`、`journal_mode=WAL`
- 表结构：

| 表 | 关键列 | 说明 |
|---|---|---|
| `users` | `id`, `username UNIQUE`, `password_hash`, `is_admin`, `is_active`, `created_at` | 软停用通过 `is_active` |
| `sessions` | `token_hash PK`, `user_id`, `expires_at` | 只存 token 的 sha256，30 天过期 |
| `login_attempts` | `username PK`, `fail_count`, `locked_until` | 登录失败计数，5 次锁 15 分钟 |
| `categories` | `id`, `user_id`, `name`, `direction('income'/'expense')`, `is_active`, `UNIQUE(user_id, name, direction)` | 费用类型带收支方向 |
| `payment_methods` | `id`, `user_id`, `name`, `is_active`, `UNIQUE(user_id, name)` | 收支通用 |
| `tags` | `id`, `user_id`, `name`, `is_active`, `UNIQUE(user_id, name)` | |
| `records` | `id`, `user_id`, `type`, `amount_cents`, `category_id`, `payment_method_id`, `date`, `merchant`, `note`, `created_at`, `updated_at` | 金额存整数分，`CHECK(amount_cents > 0 AND amount_cents <= 999999999)`；`date` 为 `YYYY-MM-DD` 文本 |
| `record_tags` | `record_id`, `tag_id` | 多对多，均带外键 |

- 所有业务表查询都必须带 `user_id = 当前用户` 条件；跨用户引用（如把分类指向别人的）在接口层校验并返回 404
- 用户之间无共享数据：新用户注册时复制默认模板（见规格）

### 3. 认证与会话

- 密码：`hashlib.scrypt`（n=2^14, r=8, p=1）+ 每用户 16 字节随机盐，存 `salt$hash` 十六进制
- 会话：`secrets.token_urlsafe(32)`，DB 存 sha256；Cookie `session`，`HttpOnly`、`SameSite=Lax`、`Path=/`、`Max-Age=30 天`，`Secure` 当且仅当请求 scheme 为 `https`（依赖 uvicorn `--proxy-headers` 信任本机代理头）
- 首次引导：`GET /api/auth/setup-status` 返回是否存在用户；用户数为 0 时允许 `POST /api/auth/register` 创建首个管理员，此后注册接口返回 403
- 登录锁定：按用户名计数，连续失败 5 次锁定 15 分钟（成功登录清零）；锁定期间返回 429 与剩余时间
- 管理员接口：创建账号、重置密码、启停账号；管理员接口不返回也不修改他人账本数据，不提供删号
- 依赖注入 `current_user` 从 Cookie 取 token 查 session，过期/停用用户视为未登录（401）
- CSRF：写操作均为同源 JSON `fetch`，依赖 `SameSite=Lax` Cookie + 自定义请求头；不引 token 方案

### 4. 前端

- Vue 3 `<script setup>` + Vite + vue-router 4（history 模式）
- 页面路由：`/login`（含首次注册切换）、`/`（记账首页）、`/stats`（月/年统计）、`/settings`（分类/支付方式/标签/主题；管理员可见账号管理）
- 状态用组合式函数（`useAuth`/`useTheme`/`useToast` 之类），不引 Pinia；请求封装 `fetch` 统一处理 401 跳登录、错误提示
- 主题：在 `:root` 定义三套变量（`data-theme="teal" | "cream" | "dark"`），颜色取自 `personalbook-styles.html`；`index.html` 内联脚本在挂载前读 `localStorage['pb-theme']` 设置属性防闪烁，默认 `teal`；设置页提供三选一
- 样式：手写 CSS，移动优先单列，`max-width: 480px` 居中；底部固定「+ 记一笔」按钮；汇总卡与列表风格参照参考稿
- 统计条形图用 div 宽度百分比实现
- 筛选条件（类型、分类、支付方式、标签、商家关键词）作用于当前月份流水，单选下拉 + 关键词输入；筛选下拉包含停用项（便于查历史），记账表单仅展示启用项
- 商家输入框用 `<datalist>` 绑定该用户历史商家接口（去重，最多 50 条）

### 5. API 约定（草案）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/auth/setup-status` | `{needs_setup}` |
| POST | `/api/auth/register` | 仅首个用户，创建管理员并自动登录 |
| POST | `/api/auth/login` / `logout` | |
| GET | `/api/auth/me` | 当前用户 |
| GET/POST | `/api/records` | GET 支持 `month=YYYY-MM`、`type`、`category_id`、`payment_method_id`、`tag_id`、`merchant` |
| PUT/DELETE | `/api/records/{id}` | |
| GET/POST/PATCH/DELETE | `/api/categories` | PATCH 改名/启停；已引用时 DELETE 返回 409 |
| GET/POST/PATCH/DELETE | `/api/payment-methods` | 同上 |
| GET/POST/PATCH/DELETE | `/api/tags` | 同上 |
| GET | `/api/merchants/suggestions` | 历史商家去重列表 |
| GET | `/api/stats/monthly?month=YYYY-MM` | `{income_cents, expense_cents, balance_cents, by_category[], by_payment_method[], by_tag[]}` |
| GET | `/api/stats/yearly?year=YYYY` | `{months[12], by_category[]}` |
| GET/POST/PATCH | `/api/admin/users` | 仅管理员：列表（不含密码哈希）、新建、启停 |
| POST | `/api/admin/users/{id}/reset-password` | 仅管理员 |

- 统计口径：`by_category` 按方向分组返回（收入分类、支出分类分别列出，金额与占比）；`by_payment_method` 与 `by_tag` 仅统计支出记录。占比分母为该组总额（费用类型按方向各自合计；支付方式/标签按支出合计）

### 6. 测试与校验

- 后端 `pytest` + `TestClient`，每个测试用临时 SQLite 文件，覆盖：首个用户注册/管理员权限、登录失败锁定、会话过期与停用、跨用户隔离、记录 CRUD 与校验、分类停用/删除规则、月/年统计口径
- 前端以 `npm run build` 通过为准，手动过一遍主要页面
- 依赖：`fastapi`、`uvicorn`、`pytest`、`httpx`（TestClient 需要）；前端 `vue`、`vue-router`、`vite`、`@vitejs/plugin-vue`

## Risks / Trade-offs

- [首个注册者成为管理员] → 部署后立即完成首次注册；文档与 README 提示；若被抢占只能手动清库
- [Cloudflare 隧道下 cookie Secure 判断依赖 `X-Forwarded-Proto`] → `run.py` 固定开启 `--proxy-headers` 且只信任本机代理；分别验证本机 http 与隧道 https 登录
- [SQLite 并发写] → 家庭/小团体量级足够；WAL + 单 worker（uvicorn 默认），不做多 worker 部署
- [无自动备份] → 数据即 `data/finance.db` 单文件，README 说明停服复制备份即可
- [缺少找回密码流程] → 管理员重置密码作为兜底；管理员自身忘记密码需手动操作数据库（已接受）
- [商家历史提示的查询开销] → 数据量小，直接 `SELECT DISTINCT merchant` 限制 50 条

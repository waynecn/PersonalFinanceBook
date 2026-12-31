## ADDED Requirements

### Requirement: 单进程启动与环境变量
系统 SHALL 通过 `python run.py` 启动单个 FastAPI 进程（uvicorn），默认监听 `127.0.0.1:8000`，主机与端口 SHALL 可通过环境变量 `HOST`、`PORT` 覆盖；启动时 SHALL 开启代理头支持并仅信任本机代理。

#### Scenario: 默认启动
- **WHEN** 用户执行 `python run.py` 且未设置环境变量
- **THEN** 服务监听 `127.0.0.1:8000`，可访问后端与页面

#### Scenario: 自定义端口
- **WHEN** 设置 `PORT=9000` 后执行 `python run.py`
- **THEN** 服务监听 `127.0.0.1:9000`

### Requirement: 静态托管与 SPA 回退
后端 SHALL 将 `frontend/dist` 作为静态资源目录托管；`/api/*` 以外的路径在找不到对应静态文件时 SHALL 返回 `index.html`，以支持前端 history 路由；`/api/*` 未匹配的路径 SHALL 返回 JSON 404，不返回 index.html。

#### Scenario: 访问前端路由
- **WHEN** 浏览器直接访问 `/stats` 或 `/settings`
- **THEN** 返回 `index.html`，前端路由渲染对应页面

#### Scenario: 不存在的 API 路径
- **WHEN** 请求 `/api/not-exist`
- **THEN** 返回 404 JSON，而非 `index.html`

### Requirement: 移动优先布局
前端 MUST 采用移动优先的单列布局，内容区最大宽度约 480px 并居中；首页底部 SHALL 固定「+ 记一笔」按钮；页面风格与配色层级参照 `personalbook-styles.html`。

#### Scenario: 手机窄屏浏览
- **WHEN** 用户在手机宽度视口打开首页
- **THEN** 内容单列铺满，底部「+ 记一笔」按钮固定可见

#### Scenario: 桌面宽屏浏览
- **WHEN** 用户在桌面浏览器打开首页
- **THEN** 内容列保持最大约 480px 居中显示，两侧留白

### Requirement: 本机与 Cloudflare 隧道访问
后端 SHALL 同时支持本机 http 访问与经 Cloudflare 隧道的 https 访问；会话 cookie 的 `Secure` 属性 SHALL 根据请求是否为 https 自动设置；后端 MUST NOT 依赖硬编码的外部域名。

#### Scenario: 本机 http 登录
- **WHEN** 用户通过 `http://127.0.0.1:8000` 登录
- **THEN** 登录成功，cookie 正常生效

#### Scenario: 隧道 https 登录
- **WHEN** 用户经 Cloudflare https 域名登录（代理头携带 `X-Forwarded-Proto: https`）
- **THEN** 登录成功，cookie 带 `Secure` 属性并正常生效

### Requirement: 依赖与构建产物
仓库 SHALL 提供后端依赖清单（`requirements.txt`，含 fastapi、uvicorn）与前端工程（Vue 3 + Vite + vue-router），`npm run build` 产出 `frontend/dist`；SQLite 数据文件位于 `data/finance.db` 且 MUST 被 `.gitignore` 忽略。

#### Scenario: 前端构建
- **WHEN** 在 `frontend/` 执行 `npm install && npm run build`
- **THEN** 生成 `frontend/dist/index.html` 及资源文件，后端启动后可访问页面

#### Scenario: 数据库文件不入库
- **WHEN** 运行应用生成 `data/finance.db`
- **THEN** git 状态中不出现该数据文件

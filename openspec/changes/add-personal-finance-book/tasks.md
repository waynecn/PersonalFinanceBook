## 1. 后端基础与数据库

- [x] 1.1 创建 `backend/` 目录、`requirements.txt`（fastapi、uvicorn、pytest、httpx）与 `run.py` 启动入口（读 `HOST`/`PORT`，默认 `127.0.0.1:8000`，开启 `--proxy-headers` 仅信任本机）
- [x] 1.2 实现 `backend/db.py`：SQLite 连接（`data/` 自动创建、`PRAGMA foreign_keys=ON`、WAL）与建表逻辑（users、sessions、login_attempts、categories、payment_methods、tags、records、record_tags）
- [x] 1.3 在 `.gitignore` 中加入 `data/`，确认 `data/finance.db` 不被 git 跟踪

## 2. 认证与账号

- [x] 2.1 实现密码 scrypt 加盐哈希/校验工具与用户名（3–32 位字母数字下划线）、密码（≥8 位）校验
- [x] 2.2 实现 `GET /api/auth/setup-status`、`POST /api/auth/register`（仅首个用户，自动设为管理员并登录，其后 403）
- [x] 2.3 实现 `POST /api/auth/login`、`POST /api/auth/logout`、`GET /api/auth/me`，会话存 SQLite（存 token 哈希，30 天过期），cookie 为 HttpOnly + SameSite=Lax，Secure 按请求 scheme 设置
- [x] 2.4 实现按用户名登录失败计数：连续 5 次锁定 15 分钟返回 429，成功后清零
- [x] 2.5 实现 `current_user` 依赖（含停用账号 401）与管理员权限依赖
- [x] 2.6 实现管理员接口：用户列表、创建用户（按默认模板初始化分类/支付方式）、启停用户（停用时使会话失效）、重置密码；不返回他人账本数据

## 3. 分类维护与默认模板

- [x] 3.1 实现默认模板初始化函数：支出类（餐饮、交通、购物、日用、其他）、收入类（工资、奖金、其他）、支付方式（现金、微信、支付宝、银行卡）、标签为空
- [x] 3.2 实现费用类型 CRUD：`GET/POST/PATCH/DELETE /api/categories`（名称+方向唯一、启停、已引用时 DELETE 返回 409）
- [x] 3.3 实现支付方式 CRUD：`GET/POST/PATCH/DELETE /api/payment-methods`（名称唯一、启停、已引用时 409）
- [x] 3.4 实现标签 CRUD：`GET/POST/PATCH/DELETE /api/tags`（名称唯一、启停、已引用时 409）
- [x] 3.5 所有分类接口按当前用户隔离，跨用户访问返回 404

## 4. 记账记录接口

- [x] 4.1 实现记录校验：金额转整数分（>0、≤999,999,999、最多两位小数）、日期 `YYYY-MM-DD`、类型与费用类型方向一致、分类/支付方式/标签归属当前用户
- [x] 4.2 实现 `GET /api/records`（`month`、`type`、`category_id`、`payment_method_id`、`tag_id`、`merchant` 筛选，日期倒序 + 创建时间倒序，返回记录含分类/支付方式/标签名称）与 `POST /api/records`
- [x] 4.3 实现 `PUT /api/records/{id}`、`DELETE /api/records/{id}`（同步清理 record_tags，跨用户 404）
- [x] 4.4 实现 `GET /api/merchants/suggestions`（当前用户历史商家去重，最多 50 条）

## 5. 统计接口

- [x] 5.1 实现 `GET /api/stats/monthly?month=YYYY-MM`：收支结余合计、按费用类型（按方向分组，含占比）、按支付方式（仅支出）、按标签（仅支出，多标签分别计入），含已停用项
- [x] 5.2 实现 `GET /api/stats/yearly?year=YYYY`：12 个月逐月收入/支出、全年按费用类型（按方向分组）
- [x] 5.3 校验非法月份/年份参数返回 400，统计只聚合当前用户数据

## 6. 后端测试

- [x] 6.1 搭建 pytest 测试夹具（临时 SQLite、TestClient）并编写认证测试：首次注册/管理员、禁止二次注册、登录失败锁定、登出、会话过期、停用账号、跨用户 403/404
- [x] 6.2 编写分类测试：默认模板、增改删、重名、方向过滤、停用/删除规则（已引用 409、停用后表单不出现但历史保留）
- [x] 6.3 编写记录测试：金额/日期/方向校验、CRUD、筛选、商家提示、跨用户隔离
- [x] 6.4 编写统计测试：月合计、分类占比、支付方式/标签仅支出、空月份、年统计逐月与分类、非法参数
- [x] 6.5 运行 `pytest` 全部通过

## 7. 前端工程、主题与布局

- [x] 7.1 创建 `frontend/` Vite + Vue 3 工程（vue、vue-router 4、@vitejs/plugin-vue），配置 `base: '/'` 与构建输出 `dist`
- [x] 7.2 实现三套主题 CSS 变量（teal 默认 / cream / dark，配色取自参考稿）、`data-theme` 切换、localStorage 键 `pb-theme`、`index.html` 内联防闪烁脚本
- [x] 7.3 实现全局移动优先单列样式（内容区 ≤480px 居中、底部固定按钮、卡片/列表/表单风格）与 `fetch` 封装（401 跳登录、错误提示）
- [x] 7.4 配置路由与布局壳：`/login`、`/`、`/stats`、`/settings`，底部导航；登录页含首次注册形态

## 8. 前端业务页面

- [x] 8.1 记账首页：顶栏、汇总卡（本月收入/支出/结余）、月份切换、流水列表、筛选条件（类型/分类/支付方式/标签/商家）、底部「+ 记一笔」
- [x] 8.2 记一笔表单页（新增与编辑共用）：类型切换、金额、费用类型（按方向过滤、仅启用）、支付方式（仅启用）、日期默认当天可改、商家（datalist 历史提示）、标签多选、备注；保存与删除（二次确认）
- [x] 8.3 统计页：月统计（月份选择、合计、按费用类型/支付方式/标签汇总的 CSS 横条与百分比）与年统计（年份选择、12 个月逐月收支、全年分类汇总）
- [x] 8.4 设置页：费用类型（含方向）维护、支付方式维护、标签维护，支持新增/改名/停用启用/删除及错误提示（重名、已使用不可删）；主题三选一
- [x] 8.5 管理员在设置页的账号管理：新建账号、重置密码、启停账号（普通用户不可见）

## 9. 前后端联调与部署

- [x] 9.1 后端挂载 `frontend/dist` 静态托管与 SPA fallback（非 `/api` 未命中回退 `index.html`，`/api` 未命中返回 JSON 404）
- [x] 9.2 `npm run build` 通过，`python run.py` 本机 http 访问完成一次完整流程（注册 → 记一笔 → 列表筛选 → 统计 → 设置 → 主题切换）
- [x] 9.3 用 `X-Forwarded-Proto: https` 验证 cookie 带 Secure 且登录流程正常
- [x] 9.4 更新 README：启动方式、环境变量、构建步骤、首次注册提醒、数据备份说明

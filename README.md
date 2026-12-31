# PersonalFinanceBook

个人记账 Web 应用：FastAPI 后端 + Vue 3 / Vite 前端，后端同源托管前端静态页面；SQLite 单文件存储；多用户数据隔离；支持自定义费用类型、支付方式、标签，月统计与年统计，三套配色主题。

## 技术栈

- 后端：Python 3.12、FastAPI、uvicorn、标准库 `sqlite3`
- 前端：Vue 3、Vite、vue-router（无 UI 组件库 / 图表库）
- 测试：pytest

## 快速开始

```bash
# 1. 创建虚拟环境并安装后端依赖
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt

# 2. 构建前端
cd frontend
npm install
npm run build
cd ..

# 3. 启动（默认 http://127.0.0.1:8000）
.venv/Scripts/python run.py
```

浏览器打开 <http://127.0.0.1:8000>。

### 首次使用

系统中还没有用户时，登录页会显示「首次使用 · 创建管理员账号」。**第一个注册的用户自动成为管理员**，部署完成后请尽快完成首次注册。之后公开注册关闭，其他账号由管理员在「设置 → 账号管理」中创建、重置密码或停用。

### 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `HOST` | `127.0.0.1` | 监听地址 |
| `PORT` | `8000` | 监听端口 |
| `PB_DB_PATH` | `data/finance.db` | SQLite 数据文件路径 |

启动时会开启 `--proxy-headers` 且只信任本机代理，用于识别 Cloudflare 隧道传来的 `X-Forwarded-Proto`，从而在 https 下自动给会话 cookie 加上 `Secure`。

## 通过 Cloudflare 隧道对外访问

本机保持 `python run.py` 运行，自行用 `cloudflared` 把本地 `http://127.0.0.1:8000` 映射到你的域名即可，无需修改应用配置。本机 http 与隧道 https 均可正常登录。

## 开发

- 后端测试：`.venv/Scripts/python -m pytest backend/tests`
- 前端热更新开发：保持后端运行在 8000 端口，在 `frontend/` 执行 `npm run dev`（`/api` 已代理到 `127.0.0.1:8000`）

## 数据备份

所有数据都在 `data/finance.db`（运行时同目录会有 `-wal` / `-shm` 文件）。停掉服务后复制整个 `data/` 目录即可完成备份。`data/` 已被 `.gitignore` 忽略。

## 配色参考

`personalbook-styles.html` 是界面三套主题（清爽蓝绿 / 暖调米白 / 深色）的原始配色稿，实际主题在设置页手动切换并保存在浏览器 `localStorage` 的 `pb-theme` 键中。

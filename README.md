# AI 充值卡网（FastAPI + Vue 3 + SQLite + 微信推送）

面向个人代充/AI 充值业务的轻量卡网系统：支持商品上架、自定义充值账号表单、支付宝/微信收款码切换、付款截图压缩上传、转账单号防重、实时前方排队单数与预计时间估算、客服微信二维码展示，以及新订单微信实时推送。

## 目录结构

- `backend/`：Python FastAPI 后端（SQLite + SQLAlchemy + JWT 鉴权 + 图片安全重编码 + WxPusher/企微/Server酱推送）
- `frontend/`：Vue 3 + Vite + Tailwind CSS 前端（移动优先 H5 前台 + 商家后台）
- `data/`：运行时数据库 `app.db` 与上传图片目录（代码与数据彻底分离，方便迁移至云服务器）

## 一、本地测试运行指南（Windows PowerShell）

### 1. 修改管理员密码与推送配置
首次运行前请检查 `backend\.env`（已从 `.env.example` 复制）：
- 修改 `ADMIN_USERNAME`、`ADMIN_PASSWORD` 与 `JWT_SECRET`

### 2. 启动后端（端口 8000）
```powershell
cd E:\project\tool_myself\ai-recharge-shop\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000
```
后端接口文档：`http://127.0.0.1:8000/docs`

### 3. 启动前端（端口 5173）
另开一个终端：
```powershell
cd E:\project\tool_myself\ai-recharge-shop\frontend
npm run dev
```
- 客户前台：`http://localhost:5173/`
- 商家后台：`http://localhost:5173/admin`

## 二、手机真机测试（无需云服务器）

如想用手机微信/浏览器直接测试扫码下单与传截图流程，可使用内网穿透工具将本地 `5173` 端口映射为临时 HTTPS 链接：
- **Cloudflare Tunnel**：`cloudflared tunnel --url http://localhost:5173`
- 或使用 **cpolar / frp** 映射到公网域名即可在手机端实测。

## 三、微信新订单推送配置

登录商家后台 `/admin` → **「店铺与微信推送」**，推荐按以下顺序尝试：
1. **WxPusher（推荐）**：前往 [wxpusher.zjiecode.com](https://wxpusher.zjiecode.com/) 创建应用拿 `AppToken`，微信扫码关注应用获得 `UID`，填入后台并点击 **「发送测试微信推送」**。
2. **企业微信群机器人**：在自己群内添加群机器人复制 Webhook URL 填入即可，个人微信关联企业微信插件后可直接收提醒。

## 四、后续迁移到云服务器（VPS）

1. 在云服务器安装 Docker 与 Docker Compose。
2. 将本项目及本地测试配置好的 `data/` 目录（含商品、收款码）和修改好正式密码的 `backend/.env` 上传至服务器。
3. 执行：`docker compose up -d --build`
4. 配合 Nginx / Caddy 为 `8000` 端口配置域名与免费 Let's Encrypt HTTPS 证书即可正式营业。

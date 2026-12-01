# AI 充值卡网（FastAPI + Vue 3 + SQLite + 微信推送）

面向个人代充/AI 充值业务的轻量卡网系统：支持商品上架、自定义充值账号表单、支付宝/微信收款码切换、付款截图压缩上传、转账单号防重、实时前方排队单数与预计时间估算、客服微信二维码展示，以及新订单微信实时推送。

## 目录结构

- `backend/`：Python FastAPI 后端（SQLite + SQLAlchemy + JWT 鉴权 + 图片安全重编码 + WxPusher/企微/Server酱推送）
- `frontend/`：Vue 3 + Vite + Tailwind CSS 前端（移动优先 H5 前台 + 商家后台）
- `data/`：运行时数据库 `app.db` 与上传图片目录（代码与数据彻底分离，方便迁移至云服务器）
- `setup.bat` / `setup.ps1` / `setup.sh`：一键安装 Python 虚拟环境、前端依赖与初始化 `.env`
- `start-dev.bat` / `start-dev.ps1` / `start-dev.sh`：一键启动前后端开发服务（缺少依赖时会自动触发安装）

## 一、一键安装环境与本地运行（Windows / macOS / Linux）

### 方式 A：一键安装并启动（推荐）
- **Windows**：
  - 双击 `setup.bat`（或在 PowerShell 中运行 `.\setup.ps1`）自动完成：检测 Python 3.10+ 与 Node.js 18+、创建 `backend\.venv` 虚拟环境、安装 Python 依赖与前端 `npm` 依赖、生成 `backend\.env`（自动生成随机 `JWT_SECRET`）并运行后端测试。
  - 若国内网络拉取依赖较慢，可执行：`.\setup.ps1 -CnMirror`（或 `setup.bat -CnMirror`）。
  - 安装完成后，双击 `start-dev.bat` 或运行 `.\start-dev.ps1` 即可同时启动前后端开发服务。
- **Linux / macOS / Git Bash**：
  ```bash
  chmod +x setup.sh start-dev.sh
  ./setup.sh        # 国内镜像可加 --cn-mirror
  ./start-dev.sh
  ```

### 默认访问地址与后台账号
- 客户直营前台：`http://localhost:5173/`
- 代理分站前台：`http://localhost:5173/s/<代理分站标识>`
- 代理申请入驻：`http://localhost:5173/agent/register`
- 代理工作台登录：`http://localhost:5173/agent/login`
- 订单进度查询：`http://localhost:5173/track`
- 总站管理后台：`http://localhost:5173/admin`（默认账号密码配置于 `backend/.env`：`admin` / `admin123456`，上线前请务必修改）
- 后端 Swagger 接口文档：`http://127.0.0.1:8000/docs`

### 使用流程说明（含代理分销体系）
1. **总站初始化与成本设定**：登录 `/admin` → 在「商品管理」设置商品售价（即代理拿货的**固定成本价**；新建商品未填初始销量时会自动随机生成 50~100 的已售出数量，下单后自动累加、驳回自动回退）；在「店铺与微信推送」配置总站收款码与微信通知。
2. **代理入驻与预充额度（方案 A）**：
   - 代理前往 `/agent/register` 提交入驻申请（自定义分站标识 `slug`、店铺名称与微信号），总站管理员在 `/admin/agents` 审核通过并为其充值预存成本余额。
   - 代理登录 `/agent/login` 后可在工作台自由设定分站售价（高于或低于成本均可）、上传自己的支付宝/微信收款码与客服二维码，复制专属分站链接 `/s/<slug>` 开始推广。
3. **分站下单与统一发货**：
   - 客户打开代理分站后直接扫代理自己的收款码付款并提交订单（支持点击上传 / 拖拽 / `Ctrl+V` 直接粘贴付款截图）；系统自动从代理余额扣减总站成本并将订单汇入总站「订单排队台」，总站驳回订单则自动退还成本给代理。
   - 代理工作台仅展示订单号、商品、状态、成本/售价/利润及总站处理回执，充分隔离买家账号密码隐私。

### 方式 B：手动启动（PowerShell）

#### 1. 修改管理员密码与推送配置
首次运行前请检查 `backend\.env`（若不存在可从 `.env.example` 复制）：
- 修改 `ADMIN_USERNAME`、`ADMIN_PASSWORD` 与 `JWT_SECRET`

#### 2. 启动后端（端口 8000）
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000
```
后端接口文档：`http://127.0.0.1:8000/docs`

#### 3. 启动前端（端口 5173）
另开一个终端：
```powershell
cd frontend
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

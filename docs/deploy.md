# 部署展示（v2.0 chat app）

目标链路：

```
手机（Expo Go / 浏览器）
   │  HTTPS + SSE
   ▼
公网 API（域名 + Caddy 自动 HTTPS 反代）
   │
   ▼
云服务器（docker compose：agent + 3 MCP Server + Redis）
   │
   ▼
Agent 后端（FastAPI /chat/stream → LLM / MCP 工具）
```

## 0. 前置条件

| 项 | 说明 |
|---|---|
| 云服务器 | 1 核 2G 以上，Ubuntu 22.04+，开放 80/443 端口 |
| 域名 | 一个域名（如 `api.example.com`），DNS A 记录指向服务器 IP |
| Docker | 服务器安装 docker + docker compose 插件 |
| 手机 | 安装 Expo Go（App Store / 应用商店） |
| DeepSeek | API Key（`.env` 中配置，已有） |

## 1. 服务器部署（docker compose）

```bash
# 1. 上传代码
git clone <你的仓库> customer-agent && cd customer-agent

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env：填入 DEEPSEEK_API_KEY，其余保持默认
#   REDIS_HOST=redis          # compose 内部用服务名，勿改
#   MCP_SERVERS_JSON=...      # 保持默认（容器间服务名互访）

# 3. 启动（首次需下载 bge 模型约 100MB，耐心等待）
docker compose up --build -d

# 4. 验证（服务器本机）
curl http://127.0.0.1:8765/health          # 应显示 mcp_servers 全 connected
curl -N -X POST http://127.0.0.1:8765/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"user_id":"demo","session_id":"s_demo","message":"你好"}'
```

**常见问题**：
- `knowledge-server` 首次启动下载 bge 模型失败 → 挂代理或手动 `hf download` 后重试（模型缓存卷 `hf_cache` 已持久化）
- 内存不足 → 用 `docker compose up -d --scale` 不需要；单机 2G 够跑（bge-small ~130MB）
- 端口占用 → 改 `.env` 或 compose 的 `ports` 映射

## 2. 公网反代（Caddy，自动 HTTPS）

Caddy 对 SSE 天然不缓冲（默认流式透传），配置最简单：

```bash
# 安装 Caddy（或直接用 docker 跑）
docker run -d --name caddy --restart=always \
  -p 80:80 -p 443:443 \
  -v /var/lib/caddy:/data \
  -v $PWD/Caddyfile:/etc/caddy/Caddyfile \
  caddy:2
```

`Caddyfile`：

```caddy
api.example.com {
    reverse_proxy 127.0.0.1:8765 {
        # SSE 无需额外配置，Caddy 默认不缓冲响应体
    }
    header {
        # 生产收紧 CORS（改为你的前端域名；手机原生 App 无 Origin，不校验）
        Access-Control-Allow-Origin *
    }
}
```

> 用 nginx 时需显式关缓冲：`proxy_buffering off; proxy_cache off;`
> （否则 SSE 流会被 nginx 攒着整段吐给客户端，流式体验丢失）

```bash
docker exec caddy caddy reload --config /etc/caddy/Caddyfile
```

验证公网：`curl -N https://api.example.com/chat/stream ...` 应能逐段看到 `data:` 事件。

## 3. 手机访问（Expo Go）

```bash
cd mobile
# 配置公网 API 地址（写入 .env，Expo 自动加载 EXPO_PUBLIC_* 变量）
echo "EXPO_PUBLIC_API_URL=https://api.example.com" > .env
npx expo start
```

- **真机**：手机与电脑同一 Wi-Fi → Expo Go 扫码。App 内登录、聊天全部走公网 API
- **无电脑**：`npx expo start --tunnel`（Expo 隧道，需登录 expo 账号）
- **网页演示**：`npx expo start --web` 后访问 `http://localhost:8081`，浏览器访问公网 API

> 手机端 `src/api/http.ts` 的解析优先级：
> `EXPO_PUBLIC_API_URL`（生产）> Expo dev server 局域网 IP + :8765（本地开发）> 127.0.0.1

## 4. 演示验证清单

| 步骤 | 操作 | 预期 |
|---|---|---|
| 1 | 打开 App → 输入昵称 | 进入会话列表 |
| 2 | 点 ＋ 新建会话 | 进入聊天页 |
| 3 | 发「江浙沪包邮吗」 | 回答逐字出现（SSE 流式），引用知识库 |
| 4 | 发「帮我查一下订单10001」 | 先出现「正在调用 get_order_status…」，再流式输出结果 |
| 5 | 杀掉 App 重开 | 登录态恢复，历史会话与消息都在（Redis 持久化） |
| 6 | 浏览器访问 `https://api.example.com/health` | 各服务 connected |

## 5. 安全提示（演示项目）

- 登录为**展示型无认证**（`/login` 仅按昵称生成 user_id），任何人可冒充任意用户 —— 仅限演示，上线前必须接入真实认证（建议登录态签名 + HTTPS-only）
- CORS 当前为 `*`：演示够用；生产应收紧为你的前端域名
- 建议服务器安全组只开放 80/443（Docker 端口无需公网暴露，Caddy 反代即可）
- 演示结束及时清理：`docker compose down` + 回收服务器

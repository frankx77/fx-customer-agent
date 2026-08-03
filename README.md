# 客服 Agent（Customer Service Agent）

基于 **DeepSeek + RAG + 多轮记忆 + MCP 工具化** 的客服智能体，展示从 LLM 应用到多服务工具系统的完整工程化实现。

## 功能特性

- **多轮对话记忆**：四层记忆（最近窗口 / LLM 滚动摘要 / 用户画像 / token 安全阀），Redis 持久化
- **RAG 知识问答**：本地 bge-small-zh 向量化 + Chroma 两阶段检索（粗排召回 → 问题句精排 → 阈值门控），资料缺失明确拒答、不编造
- **意图路由**：确定性决策「何时调用 RAG」——规则关键词 + 向量兜底，四分支调度（闲聊直答 / 政策注入 / 订单工具 / 未知兜底），支持多轮追问改写
- **MCP 工具化**：3 个独立 MCP Server（知识检索 / 订单查询退款 / 用户画像），Streamable HTTP 协议，启动时动态发现工具
- **工程化**：健康检查、一键启动、统一工具输出规范、8 个测试文件 79 个用例

## 架构

```
/chat (FastAPI :8765)
  │ 记忆层(Redis) → 意图路由 → 分支调度 → 生成回答
  │
  └─ MCP Client（动态发现 + 按名路由 + 失败重连）
       ├── knowledge-server (:8766)  RAG 检索（bge + Chroma）
       ├── order-server     (:8767)  订单查询 / 退款
       └── customer-server  (:8768)  用户画像（直连 Redis 只读）
```

## 快速开始

前置依赖：Python 3.13+、Redis（localhost:6379）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置密钥
cp .env.example .env   # 填入 DEEPSEEK_API_KEY

# 3. 构建向量库（首次）
python test_rag.py

# 4. 一键启动全部服务（3 个 MCP Server + Agent）
python run_all.py --agent-port 8001 --reload

# 5. 网页调试
# http://127.0.0.1:8001/docs
```

## 测试

```bash
# 单元/回归（无需服务）
python test_router.py        # 意图路由 27 用例
python test_memory.py        # 记忆系统 7 用例
python test_tools.py         # 工具标准化 14 用例
python test_rag.py           # RAG pipeline（建库/检索/生成）

# MCP 协议层（需 3 个 MCP Server 运行中）
python test_mcp_knowledge.py
python test_mcp_order.py
python test_mcp_customer.py

# 端到端（需全部服务运行中）
python e2e_rag_test.py
```

## 目录结构

```
app.py                 Agent 主入口（/chat、/health、/memory 调试）
router.py              意图路由（何时调用 RAG）
rag.py                 RAG pipeline（切分/向量化/两阶段检索）
memory.py              四层记忆（Redis）
llm.py                 DeepSeek 封装
tools/                 工具标准化（schema/registry + knowledge/order/customer 域）
mcp_servers/           3 个 MCP Server（knowledge/order/customer）
mcp_client/            MCP Client（多 Server 注册表）
knowledge/             FAQ 知识库（markdown）
config.py              全部配置与阈值集中管理
run_all.py             一键启动脚本
```

## 配置说明

| 配置 | 位置 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | `.env` | DeepSeek API 密钥（**不要上传**，已被 .gitignore 忽略） |
| 模型/阈值/端口 | `config.py` | 记忆窗口、token 阈值、RAG 参数、MCP Server 地址全部集中于此 |

更多能力规划见 [docs/agent-capabilities.md](docs/agent-capabilities.md)。

## License

MIT（待补充版权信息）

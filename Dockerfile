# 客服 Agent 镜像（单镜像多命令：3 个 MCP Server + Agent 共用一个镜像）
# 注意：sentence-transformers/torch 体积较大，首次 build 较慢；
# bge 模型在容器首次启动时从 HuggingFace 下载（建议挂载 HF 缓存卷）
FROM python:3.13-slim

WORKDIR /app

# 先装依赖（利用 Docker 层缓存）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 端口：agent 8765 / knowledge 8766 / order 8767 / customer 8768
EXPOSE 8765 8766 8767 8768

# 默认启动 agent（compose 中按服务覆盖 command）
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8765"]

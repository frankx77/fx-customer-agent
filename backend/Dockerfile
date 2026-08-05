# 客服 Agent 镜像（单镜像多命令：3 个 MCP Server + Agent 共用一个镜像）
# 注意：sentence-transformers/torch 体积较大，首次 build 较慢；
# bge 模型在容器首次启动时从 HuggingFace 下载（建议挂载 HF 缓存卷）
FROM python:3.13-slim

WORKDIR /app

# 先装依赖（利用 Docker 层缓存）
# 使用清华 PyPI 镜像源：torch 等大 wheel（500MB+）直连 pypi.org 仅 200-300kB/s
# 且慢速长连接易被中断（IncompleteRead）；pip 无断点续传，失败即整体重下。
# 清华源国内直连 5-20MB/s；另加超时/重试兜底。
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://pypi.tuna.tsinghua.edu.cn/simple \
    --timeout 120 --retries 5 -r requirements.txt

# 复制代码
COPY . .

# 端口：agent 8765 / knowledge 8766 / order 8767 / customer 8768
EXPOSE 8765 8766 8767 8768

# 默认启动 agent（compose 中按服务覆盖 command）
CMD ["python", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8765"]

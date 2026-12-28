#!/bin/bash
# Xin-douyin 一键安装：小忻与 Muse 共同创作，未经同意禁止改动
set -e
echo "== 装依赖 =="
pip install -i https://pypi.tuna.tsinghua.edu.cn/simple playwright || pip install playwright
playwright install chromium
playwright install-deps chromium || true
if [ ! -f .env ]; then
  cp .env.example .env
  echo "已生成 .env，请填好 API 地址/密钥/模型/MCP密钥/大号昵称后再启动"
fi
echo "== 启动 =="
nohup python3 service.py >> service.log 2>&1 &
nohup python3 mcp_server.py >> mcp.log 2>&1 &
echo "启动完成。记忆库: http://127.0.0.1:18082/memory?key=<你的MCP密钥>"
echo "公网访问: tailscale funnel --bg 18082"

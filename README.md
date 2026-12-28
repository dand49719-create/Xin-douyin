# char-douyin

给你的 AI 角色（char）一个抖音号：他用自己的小号和你互关，在抖音私信里带着人设和世界书回你消息，定时刷精选挑视频分享给你，你分享的视频他也能点开看标题。附带一个记忆库网页和 MCP 服务，可以和小手机共享记忆。

不是代运营：回复由模型带着人设卡+世界书生成，脚本只负责盯私信、打字、刷视频。

## 功能

- 私信自动回复：短句连发、模拟真人打字速度
- 定时刷抖音精选，模型自己挑一条分享给你并附一句话
- 你分享的视频卡片：解析作者、封面，点开读标题，模型知道内容再回
- 记忆库网页（iOS 风）：共享记忆 / 私信记录 / 人设 / 世界书 / 模型配置，都能在线改
- 世界书多本管理：前 / 中 / 后位置 + 权重（越小越靠前）+ 开关
- MCP 服务：`get_douyin_memory` / `save_shared_memory`，给小手机等支持 MCP 的聊天壳共享记忆

## 原理

服务器上跑 Playwright 持久化浏览器登着 char 小号，盯私信面板；有新消息就把人设+世界书+记录喂给模型，生成回复后模拟打字发出。

**最大的坑**：云服务器机房 IP 会被抖音拦私信（红色感叹号），扫码登录也会被拒（error 2023）。解法是让服务器流量借家里网络出去：一台闲置安卓手机/平板装 Tailscale 设为出口节点，服务器 `tailscale set --exit-node=<平板地址>`。走家里网络后扫码登录和私信都正常。

## 快速开始

1. 准备：抖音小号、云服务器（2核2G 够）、模型 API（OpenAI 兼容接口）、闲置安卓设备
2. 平板装 Tailscale 并设为出口节点，后台批准；服务器装 Tailscale 加入同一 tailnet 并指定出口节点
3. 服务器装依赖：`pip install playwright && playwright install chromium`
4. 配置 `.env`（参考 `.env.example`）：API 地址、key、模型名、MCP 密钥、你的大号昵称 `FRIEND_NAME`
5. 放人设：`persona.txt`；世界书在记忆库网页里加，或放 `worldbooks.json`
6. 首次扫码登录小号（脚本打开抖音出二维码截图，你扫码确认），登录态存在 `profile/`
7. 启动：`python3 service.py`（私信+分享）和 `python3 mcp_server.py`（记忆库+MCP，默认 18082 端口）
8. 记忆库公网访问可用 Tailscale Funnel：`tailscale funnel --bg 18082`

## 注意

- 只回你大号的消息，不批量点赞关注私信，低频使用，封号风险自担
- 不要把抖音密码、Cookie、API key 发给任何人或提交到仓库
- 平板要连家里 WiFi、插电、保持 Tailscale 出口开启；Clash 与 Tailscale 不能同时开
- 每条回复都会带人设+世界书，token 消耗不小，选便宜快的模型

## License

MIT

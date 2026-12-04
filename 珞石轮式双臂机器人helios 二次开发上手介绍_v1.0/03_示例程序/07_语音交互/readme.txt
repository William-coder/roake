采用科大讯飞 AIUI 方案（推荐）。使用前需在讯飞开放平台注册账户并创建 AIUI 应用。

平台地址：https://aiui.xfyun.cn/app
平台使用文档：https://aiui-doc.xf-yun.com/project-1/doc-584/

本目录 Demo：aiui_demo.py
依赖：pip3 install websocket-client

运行前请填写脚本中的 APPID / API_KEY / API_SECRET，
并按手册第 8 章确认麦克风与扬声器后配置 ALSA_DEVICE（推荐 plughw:CARD=名称,DEV=0）。

详细步骤见《珞石机器人SDK上手使用手册》第 9 章。

# msgstreamer

🚀 一个基于 Flask 和 Server-Sent Events (SSE) 实现的轻量级局域网消息推送系统。支持浏览器实时接收推送消息，适合局域网内消息提醒、调试信息广播等场景。

## ✨ 功能特点

- 浏览器客户端实时接收推送
- 支持卡密验证
- 自动识别新客户端连接并切换推送目标
- 支持前端断线重连
- 支持保存有效卡密到文件

## 📦 安装运行

```bash
git clone https://github.com/yourusername/msgstreamer.git
cd msgstreamer
pip install flask
python app.py


📺 使用说明
1. 浏览器访问客户端页面
http://<你的局域网IP>:8002/wecomsee
输入卡密并点击“接收推送”。

2. 推送消息接口
POST /wecomsend
{
  "key": "你的卡密",
  "msg": "推送的消息内容"
}
{ "status": "ok" }
无客户端监听时返回：
{ "status": "fail", "reason": "Key 没有可推送的对应客户端" }

3. 保存当前卡密
GET /wecomconnsavekey
会将当前有效卡密保存到本地 key.txt 文件。

🧠 原理说明
使用 Flask 提供 HTTP 接口

消息通过线程安全队列分发

客户端使用 EventSource 建立 SSE 长连接

每个卡密对应一个消息队列

客户端断开自动清理资源

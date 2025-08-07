import json
import os.path

from flask import Flask, request, Response, stream_with_context, render_template_string
import queue
import threading

app = Flask(__name__)

# 卡密有效列表
valid_keys = set()
# 每个卡密的队列
clients = {}
lock = threading.Lock()


@app.route("/wecomsee")
def index():
    return render_template_string("""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>消息推送客户端</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet" />
<style>
  html, body {
    height: 100%;
    margin: 0;
  }
  #app-container {
    display: flex;
    flex-direction: column;
    height: 100vh;
    padding: 20px;
    gap: 20px;
    box-sizing: border-box;
  }
  #left-panel {
    height: 200px;
    min-height: 200px;
    max-height: 200px;
    width: 100%;
    box-sizing: border-box;
  }
  #messages {
    flex: 1 1 auto;
    width: 100%;
    overflow-y: auto;
    background: #f8f9fa;
    border: 1px solid #ccc;
    padding: 10px;
    font-family: Consolas, monospace;
    font-size: 14px;
    display: flex;
    flex-direction: column; /* 最新消息最上面 */
    box-sizing: border-box;
  }
</style>
</head>
<body>
<div id="app-container">
  <div id="left-panel" class="card shadow-sm">
    <div class="card-header text-center bg-primary text-white">
      🖥️ 消息客户端
    </div>
    <div class="card-body d-flex flex-column justify-content-center" style="height: 100%;">
      <div id="status" class="mb-3 text-secondary text-center">请先输入卡密并点击接收推送</div>
      <div class="input-group">
        <input type="text" id="key" class="form-control" placeholder="输入卡密" />
        <button class="btn btn-primary" onclick="connect()">接收推送</button>
        <div class="input-group-text">
    <input class="form-check-input mt-0" type="checkbox" id="remember" />
    <label class="ms-1 mb-0 small" for="remember">记住</label>
  </div>
      </div>
    </div>
  </div>
  <div id="messages"></div>
</div>

<script>
window.addEventListener("DOMContentLoaded", () => {
    const savedKey = localStorage.getItem("savedKey");
    if (savedKey) {
        document.getElementById("key").value = savedKey;
        document.getElementById("remember").checked = true;
    }
});
let evtSource = null;

function connect() {
    const key = document.getElementById("key").value.trim();
    const remember = document.getElementById("remember").checked;
    if (remember) {
        localStorage.setItem("savedKey", key);
    } else {
        localStorage.removeItem("savedKey");
    }
    const statusDiv = document.getElementById("status");
    
    const messagesDiv = document.getElementById("messages");

    if (!key) {
        statusDiv.textContent = '❌ 请输入有效的卡密';
        statusDiv.classList.remove('text-success', 'text-secondary');
        statusDiv.classList.add('text-danger');
        return;
    }

    if (evtSource) {
        evtSource.close();
    }

    statusDiv.textContent = '🔗 正在连接...';
    statusDiv.classList.remove('text-success', 'text-danger');
    statusDiv.classList.add('text-secondary');

    evtSource = new EventSource(`/wecomstream/${key}`);
    evtSource.onopen = () => {
        statusDiv.textContent = '✅ 已连接';
        statusDiv.classList.remove('text-secondary', 'text-danger');
        statusDiv.classList.add('text-success');
        document.title = "消息提醒";
    };
let hasNewMessage = false;
evtSource.onmessage = (event) => {
    const msg = document.createElement("div");
    msg.innerHTML = `
        <div class="alert alert-info py-1 px-2 mb-1 d-flex align-items-center" style="font-size:13px;">
            <span class="me-1">🖥️</span>
            <strong>[${new Date().toLocaleTimeString()}]</strong>
            <span class="ms-1 text-primary">${event.data}</span>
        </div>`;
    messagesDiv.prepend(msg);
    document.title = "【您有新消息!】";
};


// 点击日志区域，重置标题
messagesDiv.addEventListener("click", () => {
    document.title = "消息提醒";
    hasNewMessage = false;
});
    evtSource.onerror = () => {
        statusDiv.textContent = '❌ 连接中断';
        statusDiv.classList.remove('text-success', 'text-secondary');
        statusDiv.classList.add('text-danger');
        evtSource.close();
        document.title = "消息推送客户端";
    };
}
</script>
</body>
</html>

""")


if os.path.exists('./key.txt'):
    with open('./key.txt',mode='r')as f2:
        lockey = f2.read().splitlines()
        for k in lockey:
            valid_keys.add(k)


@app.route("/wecomconnsavekey", methods=["GET"])
def wecomconnsavekey():
    if valid_keys:
        with open('./key.txt',mode='w')as f:
            for i in valid_keys:
                f.write(i + '\n')
    return {"status":'ok'}


@app.route("/wecomsend", methods=["POST"])
def send():
    data = request.json
    key = data["key"]
    msg = data["msg"]
    if key not in valid_keys:
        valid_keys.add(key)
    with lock:
        if key in clients:
            q = clients[key]
            q['queue'].put(msg)
            return {"status": "ok"}
        else:
            return {"status": "fail", "reason": "Key 没有可推送的对应客户端"}, 404


@app.route("/wecomstream/<key>")
def stream(key):
    if key not in valid_keys:
        valid_keys.add(key)
    q = queue.Queue()
    stop_event = threading.Event()

    with lock:
        old = clients.get(key)
        if old:
            old['stop'].set()
        clients[key] = {'queue': q, 'stop': stop_event}
        print(f"客户端接入：{key}，当前连接数：{len(clients)}")

    def event_stream():
        yield "retry: 3000\n\n"
        try:
            while not stop_event.is_set():
                try:
                    msg = q.get(timeout=1)
                    yield f"data: {msg}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        finally:
            with lock:
                if clients.get(key, {}).get('stop') == stop_event:
                    clients.pop(key, None)
                    print(f"客户端断开：{key}，当前连接数：{len(clients)}")

    return Response(event_stream(), mimetype="text/event-stream")


if __name__ == "__main__":
    app.run(host='0.0.0.0', port=8002,threaded=True)

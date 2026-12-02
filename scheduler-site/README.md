# 调度演示网站

基础 / 进阶统一网站，运行于 Python 标准库，无第三方依赖。进阶页从本目录 `assets/v0.3多资源版/` 读取场景和 A 的随机事件生成器。

本地运行：

```powershell
python app.py --port 8765
```

Render Blueprint 位于仓库根目录 `render.yaml`。它将本目录作为 Web Service 根目录，并通过平台提供的 `PORT` 启动服务。

`/` 为统一网站，`/#advanced` 直接进入进阶页；`/basic-resources.html` 与 `/advanced-resources.html` 是资源和任务清单。

所有资源和场景均为教学模拟数据，不代表真实航空维修放行建议。

<h1 align="center">Codex Observer · 观察窗</h1>

<p align="center"><strong>Codex 桌面端的 Windows 挂件，随手查看额度、上下文和本轮用量。</strong></p>
<p align="center">
  <a href="#快速开始">快速开始</a>　·　
  <a href="#龙娘的五种表情">五种表情</a>　·　
  <a href="#常用操作">常用操作</a>　·　
  <a href="#聊天记录">聊天记录</a>　·　
  <a href="#数据与隐私">隐私</a>　·　
  <a href="#参考来源与致谢">致谢</a>　·　
  <a href="./LICENSE">MIT License</a>
</p>

<p align="center">
  <a href="./hud.png"><img src="./hud.png" width="52%" alt="白发龙娘、用量气泡和输入框统计条"></a>
  <a href="./preview.png"><img src="./preview.png" width="40%" alt="右键详情窗，包括额度进度、Token 统计和最近对话"></a>
</p>

<p align="center"><sub>左键看额度，右键看会话。点击图片可放大，所有预览均为模拟数据。</sub></p>

在 Codex 写代码时，统计条会显示在权限与模型按钮之间。点一下龙娘，就能看到 **5 小时和每周额度还剩多少、何时重置、上下文用了多少**。想找回前几轮的讨论，可以直接在详情窗中搜索。

第三方个人项目，与 OpenAI 无隶属关系。读取本机 Codex 记录，无需填写 API Key。Windows 挂件由你手动启动，关闭挂载的窗口后随之退出。

## 快速开始

需要 Windows 10 或 11、Codex 桌面客户端和 Python 3.11。打开 Codex，完成一次对话。然后在 PowerShell 中运行下面的命令。已下载 ZIP 的用户可解压并进入项目根目录，跳过前两行。

```powershell
git clone https://github.com/ZhangDaing/codex-observer.git
Set-Location codex-observer
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe embedded.py
```

以后只需在项目根目录运行最后一行。已启动时，再次运行会打开详情。挂件不修改客户端文件，不注册开机启动，也不依赖 Codex++。

## 龙娘的五种表情

| 待机 | 思考中 | 等待确认 | 已完成 | 点击互动 |
| :---: | :---: | :---: | :---: | :---: |
| <img src="./assets/gpt-q/idle.webp" width="118" alt="待机"> | <img src="./assets/gpt-q/eat.webp" width="118" alt="思考中"> | <img src="./assets/gpt-q/wait.webp" width="118" alt="等待确认"> | <img src="./assets/gpt-q/grin.webp" width="118" alt="已完成"> | <img src="./assets/gpt-q/xd.webp" width="118" alt="点击互动"> |

挂件内置五张表情，首次启动无需另装皮肤。

<details>
<summary>如何使用自己的图片</summary>

Windows 详情窗的「设置」支持选择一张本机图片。若要保留五种表情，请将有权使用的透明 WebP 放在 `%LOCALAPPDATA%\CodexObserver\skins\gpt-q\`。建议每张 360 × 360 像素，单张不超过 128 KiB。

按上表顺序命名为 `idle.webp`、`eat.webp`、`wait.webp`、`grin.webp`、`xd.webp`。重启后会优先使用完整的本机套图。要恢复默认，请清除单图设置，并将自定义套图移出该目录。

</details>

## 常用操作

| 操作 | 效果 |
| --- | --- |
| 左键点龙娘 | 依次显示用量卡片、随机台词、收起气泡 |
| 右键点龙娘 | 展开或收起详情窗。点「全部对话」可搜索所选会话 |
| 拖动龙娘 | 靠近窗口底边松手可贴底，沿底边拖动可调整横向位置。往上拖离底边松手可回到左右两侧，跨过中线时翻面 |
| 拖动详情窗标题栏 | 记住相对位置，双击标题栏恢复自动贴边 |
| 点击统计条 | 查看上下文估算、工具及文件引用、请求历史 |
| 打开「每日统计」 | 在 18 周热力图中选一天，查看近 7、14 或 30 天用量 |
| 选择「退出挂件」 | 结束挂件进程，也可以从系统托盘退出 |

挂件会记住停靠边和相对位置。若龙娘挡住输入框或统计条，可以沿底边把她挪到空白处。

## 聊天记录

右键打开详情，点「全部对话」即可搜索所选会话。展开后显示你的消息、Codex 回复和执行进度，图片用占位符表示。

<p align="center">
  <a href="./chat.png"><img src="./chat.png" width="400" alt="选中会话的聊天记录和搜索框"></a>
</p>

## 常见问题

<details>
<summary>启动后没有显示，或统计条变窄了</summary>

在项目根目录运行 `.\.venv\Scripts\python.exe embedded.py` 查看启动错误。挂件依赖 Windows UI Automation 定位权限和模型按钮，正常情况下约每 140 毫秒复核一次。客户端布局、界面语言、缩放和无障碍支持都会影响识别。

请进入对话页并适当加宽窗口。空间持续不足时，统计条会减少列数或暂时隐藏。挂件无法为输入框预留空间，可在设置中关闭统计条。

</details>

<details>
<summary>为什么看到的会话和当前标签不同</summary>

默认跟随挂件所在窗口的聊天。切换会话时，上下文、累计 Token、聊天和完成提示一起切换。后台任务继续写日志不会抢走统计。右键龙娘，顶部「自动」后面会显示正在跟随的会话名。手动选中某条会话后会锁定到它，选回第一项即可恢复跟随。

挂件只读查询 `.codex-global-state.sqlite` 中的本地页面记录，用 Windows 辅助功能读取聊天工具栏标题，并与 `session_index.jsonl` 中的会话名核对。多个窗口打开同名聊天时，页面记录可能指向另一窗口。遇到同名、无法匹配或客户端界面变化时，可在详情窗顶部手动选择。订阅额度仍取账户快照，每日统计仍汇总本机会话。

</details>

## 数据与隐私

| 范围 | 数据如何使用 |
| --- | --- |
| 读取来源 | 读取 `CODEX_HOME`，默认是用户目录下的 `.codex`。统计来源包括 `sessions`、`archived_sessions` 中的 JSONL 和 `state_*.sqlite` 中的会话标题 |
| Windows 详情窗 | 展开后在内存中加载选中会话的可见聊天事件，收起后清空聊天缓存。标题、最近对话和文件名可能出现在截图中 |
| Windows 挂件 | 读取客户端按钮名称和位置，取统计条旁的背景色以匹配主题。配置及诊断日志保存在 `%LOCALAPPDATA%\CodexObserver`，可能含本机路径。不要公开该目录 |

统计取自本地已记录的请求。**额度条表示剩余，上下文条表示已用。** 额度取最近有效的账户快照，切换会话不会切换账户额度。缺失或过期时显示「—」。切换账号后，旧快照可能暂时保留。

上下文占比按最近一次请求的 Token 总量除以模型窗口估算。分类按日志字符数近似统计。缓存命中率按缓存输入除以总输入计算，平均输出速度含工具等待。每日统计按本机日期累计正向差值，分支和日志缺口可能影响结果。计费和操作审批请以客户端及服务端实际记录为准。

## 参考来源与致谢

| 来源 | 参考内容 |
| --- | --- |
| [yunjuanyunshu114-byte / Antigravity Observer（反重力观察窗）](https://github.com/yunjuanyunshu114-byte/antigravity-observer) | 主要交互参考。输入框附近的统计条、五种表情、用量与台词切换、右键详情和每日热力图。上游标识为 `gemini-neko-cockpit` |
| [Minghou-Lei / Codex Context Used Meter](https://github.com/Minghou-Lei/codex-context-used-meter) | 在 Codex 输入区附近显示上下文占用的思路 |
| [T7moris / GPT-Niang](https://github.com/T7moris/GPT-Niang) | GPT 娘额度挂件、窗口跟随和点击反馈的交互参考 |
| [ZipZipPipe（胖次狐）](https://space.bilibili.com/4168597) | GPT 娘角色形象的创作来源，为默认龙娘提供角色设计参考 |
| [lmy414 / ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets) · [HABAI182 / ai-girls-atlas](https://github.com/HABAI182/ai-girls-atlas) | 角色设定、表情资料和出处核对 |

默认的 [GPT-Q 五张表情](./assets/gpt-q) 由 GPT Image 根据用户提供的角色和表情参考生成，再转换为透明 WebP。感谢以上项目与创作者。仓库没有附带上游项目的原始立绘、皮肤包或音效。

## 开发与反馈

```powershell
.\.venv\Scripts\python.exe -m unittest
.\.venv\Scripts\python.exe preview.py
```

[preview.py](./preview.py) 用示例数据生成挂件、概览和聊天页截图，不读取本机会话或自定义皮肤。

在项目根目录运行 `.\build.cmd` 可构建同一款 Windows 挂件。脚本先运行测试，再从 `embedded.py` 打包，输出到 `dist\CodexObserver.exe`。构建前请先激活安装了依赖的虚拟环境。分发时请一并附上 `dist\LICENSE`，并遵守打包依赖各自的分发要求。

反馈问题时，请附上 Windows 版本、Codex 版本、显示缩放和复现步骤。请使用模拟数据，遮盖账号、会话标题、聊天内容和文件路径。不要直接附上会话文件、配置目录或完整日志。

## 许可证

Copyright (c) 2026 ZhangDaing

本项目采用 [MIT License](./LICENSE)。你可以使用、修改、分发和商用本项目。分发软件副本或其实质性部分时，请保留原版权声明和完整许可文本。

授权涵盖本项目有权许可的代码、文档和 GPT-Q 素材中的原创部分。第三方依赖沿用各自的许可。角色设定、参考美术和图中标识的第三方权利不随本项目授予，请根据用途另行核实授权。

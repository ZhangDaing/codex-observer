<h1 align="center">Codex Observer · 观察窗</h1>

<p align="center"><strong>让白发龙娘陪你写代码，随时看清额度、上下文和本轮用量。</strong></p>
<p align="center">
  <a href="#快速开始">快速开始</a>　·　
  <a href="#龙娘的五种表情">五种表情</a>　·　
  <a href="#常用操作">常用操作</a>　·　
  <a href="#本地插件">本地插件</a>　·　
  <a href="#数据与隐私">隐私</a>　·　
  <a href="#参考来源与致谢">致谢</a>
</p>

<p align="center">
  <a href="./hud.png"><img src="./hud.png" width="52%" alt="白发龙娘、用量气泡和输入框统计条"></a>
  <a href="./preview.png"><img src="./preview.png" width="40%" alt="右键详情窗，包括额度进度、Token 统计和最近对话"></a>
</p>

<p align="center"><sub>左键看额度，右键看会话。点击图片可放大，所有预览均为模拟数据。</sub></p>

在 Codex 写代码时，统计条会显示在权限与模型按钮之间。点一下龙娘，就能看到 **5 小时和每周额度还剩多少、何时重置、上下文用了多少**。想找回前几轮的讨论，可以直接在详情窗中搜索。

第三方个人项目，与 OpenAI 无隶属关系。读取本机 Codex 记录，无需填写 API Key。Windows 挂件由你手动启动，关闭挂载的窗口后随之退出。

## 快速开始

| 想做什么 | 选择哪个入口 | 运行条件 |
| --- | --- | --- |
| 在 Codex 窗口看到龙娘、统计条和聊天详情 | [Windows 挂件](#windows-挂件) | Windows 10/11、Codex 桌面端、Python 3.11 |
| 在对话中请求用量摘要或交互面板 | [本地插件](#本地插件) | 支持插件的 Codex CLI、Python 3.11+ |
| 在独立浮窗中看统计 | [独立窗口](#独立窗口) | 与 Windows 挂件共用依赖 |

三个入口都能单独运行。只想用桌宠，完成下一节即可。

### Windows 挂件

打开 Codex，完成一次对话。然后在 PowerShell 中运行下面的命令。已下载 ZIP 的用户可解压并进入项目根目录，跳过前两行。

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
| <img src="./plugins/codex-observer/assets/gpt-q/idle.webp" width="118" alt="待机"> | <img src="./plugins/codex-observer/assets/gpt-q/eat.webp" width="118" alt="思考中"> | <img src="./plugins/codex-observer/assets/gpt-q/wait.webp" width="118" alt="等待确认"> | <img src="./plugins/codex-observer/assets/gpt-q/grin.webp" width="118" alt="已完成"> | <img src="./plugins/codex-observer/assets/gpt-q/xd.webp" width="118" alt="点击互动"> |

Windows 挂件、独立窗口和插件面板共用这一套内置表情。首次启动无需另装皮肤。

<details>
<summary>如何使用自己的图片</summary>

Windows 详情窗的「设置」支持选择一张本机图片。若要保留五种表情，请将有权使用的透明 WebP 放在 `%LOCALAPPDATA%\CodexObserver\skins\gpt-q\`。建议每张 360 × 360 像素，单张不超过 128 KiB。

按上表顺序命名为 `idle.webp`、`eat.webp`、`wait.webp`、`grin.webp`、`xd.webp`。重启后会优先使用完整的本机套图。要恢复默认，请清除单图设置，并将自定义套图移出该目录。

插件会把选中的套图嵌入面板和导出文件。分享前请检查是否包含个人图片。

</details>

## 常用操作

| 操作 | 效果 |
| --- | --- |
| 左键点龙娘 | 依次显示用量卡片、随机台词、收起气泡 |
| 右键点龙娘 | 展开或收起详情窗。点「全部对话」可搜索所选会话 |
| 左右拖动龙娘 | 贴在窗口两侧，跨过中线时翻面 |
| 拖动详情窗标题栏 | 记住相对位置，双击标题栏恢复自动贴边 |
| 点击统计条 | 查看上下文估算、工具及文件引用、请求历史 |
| 打开「每日统计」 | 在 18 周热力图中选一天，查看近 7、14 或 30 天用量 |
| 选择「退出挂件」 | 结束挂件进程，也可以从系统托盘退出 |

### 会话与插件预览

| Windows · 聊天搜索 | MCP Apps · 用量面板 |
| :---: | :---: |
| [![聊天页中的消息、进度和回复](./chat.png)](./chat.png) | [![插件面板中的额度和会话统计](./dashboard.png)](./dashboard.png) |

<details>
<summary>启动后没有显示，或统计条变窄了</summary>

在项目根目录运行 `.\.venv\Scripts\python.exe embedded.py` 查看启动错误。挂件依赖 Windows UI Automation 定位权限和模型按钮，正常情况下约每 140 毫秒复核一次。客户端布局、界面语言、缩放和无障碍支持都会影响识别。

请进入对话页并适当加宽窗口。空间持续不足时，统计条会减少列数或暂时隐藏。挂件无法为输入框预留空间，可在设置中关闭统计条。

</details>

<details>
<summary>为什么看到的会话和当前标签不同</summary>

自动模式选择最近写入的本地会话，排除自动审查。并行任务或多个窗口同时使用时，请在详情窗顶部指定会话。统计和聊天会同时切换，订阅额度仍取最近的账户快照。

</details>

## 本地插件

本入口只使用 Python 标准库。先确认 `python --version` 可用，再从项目根目录运行下面的命令。

```powershell
codex plugin marketplace add .
codex plugin add codex-observer@observer-local
```

在新会话输入「打开 Codex 观察窗」或「查看本周用量」。插件通过 `show_observer` 返回摘要。交互面板需要宿主支持 MCP Apps。安装插件不会启动 Windows 桌宠。

<details>
<summary>命令行摘要、离线快照与卸载</summary>

无需安装插件，也能在仓库根目录查看摘要或生成本机 HTML 快照。导出文件名必须尚未存在。

```powershell
python plugins/codex-observer/server.py --summary
python plugins/codex-observer/server.py --export observer.html
```

卸载插件可运行 `codex plugin remove codex-observer@observer-local`。

</details>

## 独立窗口

安装好 Windows 依赖后，运行 `.\.venv\Scripts\pythonw.exe observer.py`。独立版使用单独的浮窗，统计条沿窗口边缘摆放，可在设置中关闭跟随。

如需自行构建，在已激活项目虚拟环境的终端运行 `.\build.cmd`。脚本先执行测试，再把独立版和五张默认表情打包为 `dist\CodexObserver.exe`。

## 数据与隐私

| 范围 | 数据如何使用 |
| --- | --- |
| 读取来源 | 读取 `CODEX_HOME`，默认是用户目录下的 `.codex`。统计来源包括 `sessions`、`archived_sessions` 中的 JSONL 和 `state_*.sqlite` 中的会话标题 |
| Windows 详情窗 | 展开后在内存中加载选中会话的可见聊天事件，收起后清空聊天缓存。聊天正文不加入插件结果。标题、最近对话和文件名可能出现在截图中 |
| Windows 挂件 | 读取客户端按钮名称和位置，取统计条旁的背景色以匹配主题。配置及诊断日志保存在 `%LOCALAPPDATA%\CodexObserver`，可能含本机路径。不要公开该目录 |
| 插件调用 | 宿主接收摘要及结构化数据，包括模型、时间、用量和会话短 ID。面板的 `_meta` 还包含会话列表、工具名、文件名及用量历史。请只在可信宿主中使用 |
| HTML 快照 | 包含真实用量、时间、会话短 ID 和可能的本机皮肤，省略会话列表、工具名及文件名。可离线查看，不会自动刷新 |

统计取自本地已记录的请求。**额度条表示剩余，上下文条表示已用。** 额度取最近有效的账户快照，切换会话不会切换账户额度。缺失或过期时显示「—」。切换账号后，旧快照可能暂时保留。

上下文占比按最近一次请求的 Token 总量除以模型窗口估算。分类按日志字符数近似统计。缓存命中率按缓存输入除以总输入计算，平均输出速度含工具等待。每日统计按本机日期累计正向差值，分支和日志缺口可能影响结果。计费和操作审批请以客户端及服务端实际记录为准。

## 参考来源与致谢

| 来源 | 参考内容 |
| --- | --- |
| [yunjuanyunshu114-byte / Antigravity Observer（反重力观察窗）](https://github.com/yunjuanyunshu114-byte/antigravity-observer) | 主要交互参考。输入框附近的统计条、五种表情、用量与台词切换、右键详情和每日热力图。其插件标识为 `gemini-neko-cockpit` |
| [Minghou-Lei / Codex Context Used Meter](https://github.com/Minghou-Lei/codex-context-used-meter) | 在 Codex 输入区附近显示上下文占用的思路 |
| [T7moris / GPT-Niang](https://github.com/T7moris/GPT-Niang) | GPT 娘额度挂件、窗口跟随和点击反馈的交互参考 |
| [ZipZipPipe（胖次狐）](https://space.bilibili.com/4168597) | GPT 娘角色形象的创作来源，为默认龙娘提供角色设计参考 |
| [lmy414 / ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets) · [HABAI182 / ai-girls-atlas](https://github.com/HABAI182/ai-girls-atlas) | 角色设定、表情资料和出处核对 |

默认的 [GPT-Q 五张表情](./plugins/codex-observer/assets/gpt-q) 由 GPT Image 根据用户提供的角色和表情参考生成，再转换为透明 WebP。感谢以上项目与创作者。仓库没有附带上游项目的原始立绘、皮肤包或音效。

**角色与代码的授权范围分开。** 角色设定、参考美术及图中标识的相关权利归各自权利人所有。分发或商用前请单独核实素材授权。更换默认角色时，也请同步替换图标和文档截图。

## 开发与反馈

```powershell
.\.venv\Scripts\python.exe -m unittest
.\.venv\Scripts\python.exe preview.py
```

[preview.py](./preview.py) 可重新生成 Windows 挂件、概览及聊天页截图。已安装 Microsoft Edge 的 Windows 用户可以加上 `--dashboard`，同时生成插件面板截图。预览脚本使用独立的示例数据，不读取本机会话或自定义皮肤。

反馈问题时请附上 Windows 版本、Codex 版本、显示缩放、使用的入口和复现步骤。请使用模拟数据，遮盖账号、会话标题、聊天内容和文件路径。不要直接附上会话文件、配置目录、完整日志或导出快照。

本仓库目前未指定开源许可证。第三方依赖及素材沿用各自的许可条款。

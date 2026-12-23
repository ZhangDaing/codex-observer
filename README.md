# Codex Observer · Codex 观察窗

在 Codex 窗口里看 **5 小时和每周还剩多少额度、上下文已经用了多少、本轮消耗了多少 Token**。点击小龙查看用量，右键打开详情，还可以按关键词找回当前会话中的对话。

第三方个人项目，与 OpenAI 无隶属关系。默认从本机 Codex 记录估算用量，无需填写 API Key。

<p align="center">
  <img src="./hud.png" width="432" alt="Windows 桌宠、三条额度与上下文进度条，以及底部统计条">
</p>

*所有截图均使用虚构会话和内置角色。上图单独展示挂件，实际统计条位于权限和模型按钮之间。*

## 选择运行方式

| 想使用的功能 | 入口 | 运行条件 |
| --- | --- | --- |
| 桌宠、输入框旁的统计条、聊天记录和用量详情 | [Windows 挂件](#windows-挂件) | Windows 10/11、Codex 桌面客户端、Python 3.11 |
| 在对话中请求用量摘要，或在支持 MCP Apps 的宿主中打开面板 | [本地插件](#本地插件) | 支持插件的 Codex CLI、PATH 中的 Python 3.11+ |
| 单独打开可跟随窗口的桌宠和统计窗 | [独立窗口](#独立窗口) | Windows 和与挂件相同的 Python 依赖 |

三个入口可以单独使用。只想在输入框旁看统计条，按下面的 Windows 挂件步骤操作即可。

## Windows 挂件

先打开 Codex 桌面客户端，完成一次对话。然后在 PowerShell 中运行以下命令。已下载 ZIP 的用户可解压并进入项目根目录，跳过前两行。

```powershell
git clone https://github.com/ZhangDaing/codex-observer.git
Set-Location codex-observer
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe embedded.py
```

以后只需在项目根目录重复最后一行。再次启动会打开已有挂件的详情。启动失败时，改用 `.\.venv\Scripts\python.exe embedded.py` 查看错误。

挂件是手动启动的 Python 进程。它把桌宠和统计条挂在一个 Codex 窗口上，详情窗由该窗口管理。关闭所挂载的窗口后挂件会退出。项目不修改客户端文件，不注册开机启动，也不依赖 Codex++。

### 详情窗与聊天记录

右键点击小龙查看用量和最近对话，点「全部对话」进入聊天页。两页跟随同一个会话选择器。

| 概览 | 聊天 |
| :---: | :---: |
| [![会话用量、额度和最近对话](./preview.png)](./preview.png) | [![可搜索的用户消息、进度及回复](./chat.png)](./chat.png) |

### 常用操作

| 操作 | 效果 |
| --- | --- |
| 左键点击小龙 | 依次显示用量卡片、随机台词、收起。前两张卡片共用同一位置 |
| 拖动小龙 | 靠左或靠右停放，跨过窗口中线时翻面 |
| 右键点击小龙 | 展开或收起详情。收起后桌宠继续运行 |
| 拖动详情窗顶部的标题栏 | 记住相对 Codex 窗口的位置。双击标题栏恢复自动贴边 |
| 点击统计条 | 查看上下文估算、工具和文件引用及请求历史 |
| 在概览中点击「全部对话」 | 搜索选中会话中的用户消息、Codex 回复和进度，图片显示占位符 |
| 打开「每日统计」 | 查看最近 18 周的用量，选择日期及 7、14、30 天的统计范围 |
| 选择「退出挂件」或托盘中的「退出」 | 结束挂件进程 |

**统计条找不到或显示不全**　先进入对话页，展开输入框所在窗口。挂件通过 Windows UI Automation 识别权限和模型按钮，正常情况下约每 140 毫秒复核一次坐标。输入框仍在时会尽量保留上次确认的位置。空间持续不足时会减少列数或隐藏。客户端布局、界面语言、显示缩放及无障碍支持都会影响定位。统计条无法为原生输入框预留空间，可在设置中关闭。

**会话与当前标签不一致**　自动模式选择最近写入的本地会话，排除自动审查。并行任务或多个窗口同时打开时，请用详情窗顶部的下拉框指定会话。首次载入大量历史记录可能需要一些时间。

### 更换表情

默认使用 [pet.py](./pet.py) 绘制的小龙。也可以在设置中选择一张本机图片，或把有权使用的五张透明 WebP 放在 `%LOCALAPPDATA%\CodexObserver\skins\gpt-q\` 下。建议每张 360 × 360 像素，单张不超过 128 KiB。五张齐全时启用整套表情。

| 待机 | 思考 | 等待确认 | 完成 | 点击 |
| --- | --- | --- | --- | --- |
| `idle.webp` | `eat.webp` | `wait.webp` | `grin.webp` | `xd.webp` |

Windows 挂件和下方的插件面板共用此路径。**启用插件面板或导出快照时，符合条件的皮肤会随 HTML 一起提供给宿主或写入导出文件。** 不要把含个人皮肤的快照当作演示文件分享。

## 本地插件

本入口只使用 Python 标准库。先确认 `python --version` 可用，再从仓库根目录安装本地市场和插件。

```powershell
codex plugin marketplace add .
codex plugin add codex-observer@observer-local
```

打开新会话，输入「打开 Codex 观察窗」或「查看本周用量」。插件通过 `show_observer` 返回摘要。是否显示交互面板取决于宿主对 MCP Apps 的支持。这个入口不会启动 Windows 桌宠。

<p align="center">
  <img src="./dashboard.png" width="590" alt="MCP Apps 插件面板的统计条、挂件设置、额度卡片及会话统计">
</p>

无需安装插件也可以在项目根目录查看摘要，或生成一次性的本机 HTML 快照。导出文件名必须尚未存在。

```powershell
python plugins/codex-observer/server.py --summary
python plugins/codex-observer/server.py --export observer.html
```

卸载插件可运行 `codex plugin remove codex-observer@observer-local`。

## 独立窗口

完成 Windows 依赖安装后，运行 `.\.venv\Scripts\pythonw.exe observer.py`。独立版使用单独的浮窗，统计条沿窗口边缘摆放，可在设置中关闭跟随。

如需自行构建独立版，在已激活项目虚拟环境的终端运行 `.\build.cmd`。脚本会先执行测试，然后生成 `dist\CodexObserver.exe`。此构建入口只打包独立版。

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
| [ZipZipPipe（胖次狐）](https://space.bilibili.com/4168597) | GPT 娘角色形象的创作来源，供个人皮肤设计参考 |
| [lmy414 / ai-chan-sheets](https://github.com/lmy414/ai-chan-sheets) · [HABAI182 / ai-girls-atlas](https://github.com/HABAI182/ai-girls-atlas) | 角色设定、表情资料和出处核对 |

仓库随附的 Windows 角色由 [pet.py](./pet.py) 生成，插件面板的角色由 [panel.html](./plugins/codex-observer/panel.html) 中的 SVG 绘制。仓库未打包上述项目的角色图集、个人 WebP 皮肤或音效。引用链接仅用于说明来源，使用第三方素材前请核对对应作者的授权范围。

## 开发与反馈

```powershell
.\.venv\Scripts\python.exe -m unittest
.\.venv\Scripts\python.exe preview.py
```

[preview.py](./preview.py) 可重新生成 Windows 挂件、概览及聊天页截图。已安装 Microsoft Edge 的 Windows 用户可以加上 `--dashboard`，同时生成插件面板截图。预览脚本使用独立的示例数据，不读取本机会话或自定义皮肤。

反馈问题时请附上 Windows 版本、Codex 版本、显示缩放、使用的入口和复现步骤。请使用模拟数据，遮盖账号、会话标题、聊天内容和文件路径。不要直接附上会话文件、配置目录、完整日志或导出快照。

本仓库目前未指定开源许可证。第三方依赖及素材沿用各自的许可条款。

# 技术实习调研与面经地图

这个项目整理 BOSS 直聘和企业招聘官网的实习岗位，并收录小红书、牛客等平台的面经。覆盖基础模型、后训练、视觉算法、Agent 开发、Agentic RL、技术美术、图形渲染、AI Infra 和高性能计算。

## 查岗位和面经

- [下载 HTML 面经地图](reports/interview-map.html) · 在 GitHub 文件页点 **Download raw file**，下载后用浏览器打开。按岗位选面经，再按轮次展开题目和参考回答。当前收录 2,438 道题，保留面经来源及校招近岗标记。
- [岗位详表（2026 年 9 月 1 日至 12 月 7 日）](reports/2026-09-01_to_2026-12-07-jobs.md) · 岗位职责、任职要求和申请入口。
- [面经总览（2026 年 9 月 1 日至 12 月 7 日）](reports/2026-09-01_to_2026-12-07-interviews.md) · 按岗位查来源与考察范围。
- [首轮岗位表](reports/2026-12-07.md)和[首轮面经](reports/2026-12-07-interviews.md)

面经地图可以离线阅读。若要打开原帖、技术资料或岗位申请页，需要联网，部分站点要求登录。岗位表是核对时的快照，申请时以原招聘页为准。

## 在 Codex 继续调研

在 Codex 打开项目目录后，可以说“更新实习调研，重点查 Agentic RL 和 AI Infra”，也可以指定公司、地点或起始日期。默认不限城市、到岗日期和实习季。[调研流程](AGENTS.md)说明如何核对 BOSS 直聘、企业官网和面经。

### 连接小红书

下面以 Windows 为例。需要 Python 3.13 和 Chrome。克隆仓库后，在项目目录运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .codex/config.example.toml .codex/config.toml
```

在 `.codex/config.toml` 中，把两处 `C:/path/to/jobs` 改成项目的实际绝对路径。双击 `login-xiaohongshu.cmd`，在打开的 Chrome 中完成小红书官网登录，然后关闭该窗口。登录资料保存在本机的 `.local/xiaohongshu-profile`。

在 Codex 信任该项目后，新开一个项目聊天加载配置。小红书 MCP 提供 `search_notes`、`read_note` 和 `list_author_notes` 三个只读工具。搜索返回首屏可见笔记，图片题目可打开原帖核对。出现站点验证时，按浏览器里的官网提示处理。

## 重新生成 HTML

HTML 生成器、题目快照和参考回答素材位于 [`tools/interview_map`](tools/interview_map)。在项目根目录运行以下命令即可重建 `reports/interview-map.html`，重建过程使用 Python 标准库。

```powershell
python tools/interview_map/build.py
```

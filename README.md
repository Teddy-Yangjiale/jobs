# 实习调研与面经地图

这个项目整理企业官网和招聘平台的实习岗位，并收录小红书、牛客等平台的面经。A 类覆盖基础模型、后训练、视觉算法、Agent 开发、Agentic RL、技术美术、图形渲染、AI Infra 和高性能计算。B 类覆盖产品、分析、运营、用研、市场、电商、供应链及采购。

## 在线使用

**[打开实习准备站](https://teddy-yangjiale.github.io/jobs/)**，浏览器直接使用。

- [面经与简历精读](https://teddy-yangjiale.github.io/jobs/#focus) · 2026-12-21 核读。64 篇面经与题单整理为 530 组问答，18 份匿名简历各附 3 组模拟题及追问。紧密相关的问题会合并，原帖转述与本站示例分开展示。[另有 4 篇历史参考](https://teddy-yangjiale.github.io/jobs/#focus-history)，面试时间早于 9 月。
  - [后训练](https://teddy-yangjiale.github.io/jobs/#focus-post) · [多模态与视觉](https://teddy-yangjiale.github.io/jobs/#focus-vision) · [Agent 开发](https://teddy-yangjiale.github.io/jobs/#focus-agent) · [只看简历](https://teddy-yangjiale.github.io/jobs/#focus-resumes)
- [A 类上一批 100 篇](https://teddy-yangjiale.github.io/jobs/#updates) · 2026-12-21 核读，含 60 篇招聘线索、29 篇面经的 41 道代表题和 11 份匿名求职项目。支持按后训练、多模态和 Agent 开发筛选。原题按帖意转述，工程回答和模拟练习由本站整理。
  - [后训练](https://teddy-yangjiale.github.io/jobs/#updates-post) · [多模态与视觉](https://teddy-yangjiale.github.io/jobs/#updates-vision) · [Agent 开发](https://teddy-yangjiale.github.io/jobs/#updates-agent)
- [A 类近期招聘](https://teddy-yangjiale.github.io/jobs/#openings) · 可按方向筛选，附近岗面经和匿名项目。实际名额请以团队和企业招聘系统为准。

- [A 类面经地图](https://teddy-yangjiale.github.io/jobs/interview-map.html) · 从岗位总览进入，按公司和轮次查看题目、参考回答和快速练习。
- [A 类简历项目库](https://teddy-yangjiale.github.io/jobs/resume-projects.html) · 浏览 100 份 OCR 试点简历和后续人工核读的简历。每份带匿名项目拆解和岗位模拟题。
- [Agent 开发面经](https://teddy-yangjiale.github.io/jobs/interview-map.html#role=Agent%20%E5%BC%80%E5%8F%91)和 [Agent 开发简历项目](https://teddy-yangjiale.github.io/jobs/resume-projects.html#role=Agent%20%E5%BC%80%E5%8F%91)可直接打开。

- [B 类岗位、面经与项目练习](https://teddy-yangjiale.github.io/jobs/business-roles.html) · 按岗位查看 JD、分轮面经、原帖摘记和简历项目。简历材料标注图中项目、本人公开复盘或模拟练习。原帖对应关系保留在本地。

## 查阅资料

- [岗位详表（2026 年 9 月 1 日至 12 月 7 日）](reports/2026-09-01_to_2026-12-07-jobs.md) · 岗位职责、任职要求和申请入口。
- [面经总览（2026 年 9 月 1 日至 12 月 7 日）](reports/2026-09-01_to_2026-12-07-interviews.md) · 按岗位查来源与考察范围。
- [首轮岗位表](reports/2026-12-07.md)和[首轮面经](reports/2026-12-07-interviews.md)

离线使用时，可将 [面经地图 HTML](reports/interview-map.html) 和 [简历项目库 HTML](reports/resume-projects.html) 下载到同一个目录。[B 类资料 HTML](reports/business-roles.html) 是独立网页。原图、原帖对应关系和完整 OCR 保存在本地。

- **快速练习** · 在 HTML 选岗位，点「快速练习」。先口答再展开解析，标记「不会／不熟／会了」，按到期时间复习。浏览器支持时会保存进度。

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

### 更新简历项目库

用小红书 `search_notes` 按岗位找候选帖，候选列表写入本地的 `.local/resume-library/candidates.json`。每条包含原帖 `url` 和搜索命中的候选 `roles`，正式匹配方向由核对项目后确定。采集窗口单独保存小红书登录状态。完成官网登录后关闭窗口，再采集图片。

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r tools/resume_library/requirements.txt
.\.venv\Scripts\python.exe -X utf8 xiaohongshu_mcp.py login --resume-profile
.\.venv\Scripts\python.exe -X utf8 -m tools.resume_library.collect --limit 12
.\.venv\Scripts\python.exe -X utf8 -m tools.resume_library.library ocr
.\.venv\Scripts\python.exe -X utf8 -m tools.resume_library.library draft
~~~

装有中文 OCR 语言包的 Windows 也可用 `python -m tools.resume_library.library ocr --engine windows`。两个识别引擎都在本机处理图片。

已有图片时，用 `python -m tools.resume_library.library stage 第一页.png 第二页.png` 按一份简历导入多页。原帖链接、图片、OCR 明细和审核稿保存在 `.local/resume-library`。

在本地 `review.json` 逐份对照图片和 `ocr.json`，从项目或经历提取职责、流程和明示结果。每段经历标注 OCR 证据的 `page` 和 `line`，均从 1 起算。给技术选型标明 `explicit`、`inferred` 或 `unknown`，说明替代方案及验证方法。`simulations` 按目标岗位填写，每个岗位至少三道模拟题，每道包含 `project`（所属项目序号）、`question`、`answer`、`followUp` 和 `followUpAnswer`。

检查项目描述的匿名化后，将 `anonymous_reviewed` 设为 `true`，将状态设为 `reviewed`。执行 `python -m tools.resume_library.library build`，已核对的项目和题目才会出现在 `reports/resume-projects.html`。

网页中人工核读的增补案例写入 `tools/resume_library/image-reviews.json`，使用相同的项目选型、验证和模拟题字段，公开记录标注「网页人工核读」。原帖链接和图中依据保存在本地。完整构建时，这些增补与 OCR 试点一同展示。

## 重新生成 HTML

公共界面样式、顶部导航与首页生成器位于 [`tools/site_ui`](tools/site_ui)，各子页生成器分别位于 [`tools/interview_map`](tools/interview_map)、[`tools/resume_library`](tools/resume_library) 与 [`tools/business_roles`](tools/business_roles)。安装依赖后，可一键重建全部四个可离线阅读的静态页（`reports/index.html`、`interview-map.html`、`resume-projects.html`、`business-roles.html`）：

```powershell
python -m pip install -r requirements.txt
python tools/build_all.py
```

如需单独重建某一页面，也可直接运行 `python tools/interview_map/build.py`、`python -m tools.resume_library.library build` 或 `python tools/business_roles/build.py`。

从本地来源版更新公开题目快照时，使用 `tools/interview_map/anonymize.py` 导出到单独的发布目录。用 `--key-file` 指向 `.local` 下的本机密钥，后续导出可保留公开条目的编号。

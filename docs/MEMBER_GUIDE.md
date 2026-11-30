# 组员第一次使用 NutriCampus

**只需要浏览器和能读文字的 AI。** 打开 https://github.com/hiur2233/NutriCampus ，查看文件列表上方的分支。初始化 PR 合并前，可在分支选择框选 init/TASK-001-ai-ready 预览。合并后日常选择 main。公开仓库可以直接阅读；提交变更需要登录 GitHub 并获得写权限或通过 fork 提交 PR。

1. **获取资料。** 点击 AI_CONTEXT.md 阅读摘要。进入文件页可下载原始文件；下载全套可用绿色 Code → Download ZIP。上一次下载的 ZIP 不会自动更新，每次接新任务重新下载最新版本。
2. **告诉 AI 背景。** 上传 AI_CONTEXT.md、AGENTS.md、TASKS.md 和任务需要的文档。打开 prompts/AI_INITIALIZATION.md，复制文字，把括号替换成分支、提交号和任务编号。能读仓库的 AI 可以直接给链接。
3. **领取任务。** 在 TASKS.md 找依赖已满足且待开始的一行，按 CONTRIBUTING.md 提交领取请求，等登记合并后执行。组长确认下一阶段前，先熟悉资料。
4. **做任务。** 将 prompts/TASK_EXECUTION.md 连同编号和验收条件发给 AI。不会编程也可以做已领取的数据核验或文档任务。先确认 AI 引用的是仓库里实际存在的文件。
5. **记过程。** 用 prompts/DEVELOPMENT_LOG.md 整理任务日志，写清你本人核对了什么、AI 用了什么、哪些检查还没做。将日志与成果一起提交。
6. **提交成果。** 网页选择自己的任务分支（可在分支选择框输入新分支名创建）。编辑文件可点铅笔；添加文件选 Add file → Upload files。把成果放入规定目录，填带任务编号的提交说明。检查页面没有密钥或个人照片。
7. **请组长审核。** 在 Pull requests 点 New pull request，base 选 main，compare 选任务分支。填写改了什么、怎么验证、日志在哪里。PR 是“请别人检查这次修改”，审核意见可在同一分支继续修正。没有写权限时可请组长邀请为协作者，或从自己的 fork 提交 PR。

可直接发给 AI 的第一句话：“请读附件里的 AI_CONTEXT.md、AGENTS.md 和 TASKS.md，告诉我膳知现在处于哪个阶段、我的任务允许做什么、还缺哪些资料。我的任务编号是【填写】。”

---
name: wallhaven-gallery
description: 在 spider 仓库维护 Wallhaven Gallery 时使用，涵盖图库与设置界面、下载和标签、本地库与轮放、更新、手册及打包发布。跳过独立的 Danbooru、Bilibili 任务和通用爬虫咨询。
---

# Wallhaven Gallery · Codex

使用仓库内的[项目指南](../../../.dsh/skills/wallhaven-gallery/SKILL.md)作为共享规则。直接读取该文件，无需启动 DSH 或递归调用同名技能。指南中的相对链接从它所在的目录解析。

- 从用户操作定位到源码。设置弹窗从 `src/wallhaven/web/download.js` 和 `download.css` 查起，图库主页面从 `src/wallhaven/build_index.py` 查起。
- 按任务只读相关参考。现有用户级规则负责授权、测试和交付。保护已有改动和真实图库，提交、推送、发布分别按授权执行。
- 共享文件缺失时说明缺口，按当前仓库源码与测试核查。维护技能时统一修改共享指南和参考，触发范围变化时同步两边的描述。

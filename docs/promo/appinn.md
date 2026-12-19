# 小众软件 · 发现频道自助提交

提交地址：https://meta.appinn.net/c/faxian/10
说明：https://www.appinn.com/contact/ （官网当前把「分享、提交自己的软件」指向发现频道；contact@appinn.com 是网站问题/建议邮箱）

标题：

[开源自荐] wallhaven 壁纸批量下载 + 自动归档 + 本地图库（Windows 免安装，MIT 开源）

正文：

之前用各种脚本爬 wallhaven，最后都变成一个塞满几千张图的文件夹，找图全靠翻。

所以这次先把目录结构定死：

    anime_girl/全年龄/ratio_16_9/4K/wh_xxxx_3840x2160.jpg

分级 → 真实比例 → 分辨率，三层都是真目录，资源管理器 / Everything / 任何看图软件直接能用；A4 那种
0.70、1.40 的比例也会单独开 ratio_0_70 目录，而不是全塞进 ratio_other。

下载完自带本地图库（只监听 127.0.0.1，无遥测）：
- 瀑布流 + 悬停放大 + 分类/分级/比例/分辨率多选筛选 + 全屏灯箱（本地库显示原始文件名；Wallhaven 下载文件名隐藏）
- 收藏夹与轮放库分开，轮放库交给 Windows 自带桌面幻灯片，关掉窗口仍继续换
- 删除改为移入 Windows 回收站，可还原
- **0.7.0 新增本地图库**：可以添加任意已有图片文件夹，路径输入框旁的文件夹图标可以弹系统选择框；
  原图不搬家。大文件夹首次扫描用多线程并行生成缩略图（内存限流），状态栏有进度，缓存后会直接复用
- 收藏夹/轮放库/轮放间隔在默认库和所有本地库之间共用

Windows x64：免安装包约 16MB（内置精简 Python），解压双击 run-serve.exe；已有 Python 可用约 0.8MB 的轻量版。
MIT 开源，源码和下载都在这里：
https://github.com/Zaltana86/wallhaven-gallery
https://github.com/Zaltana86/wallhaven-gallery/releases/latest

欢迎提 issue 或说说你希望增加什么整理/筛选方式。

补充说明（放在帖子末尾或开头均可）：
- 完全免费、MIT 开源：https://github.com/Zaltana86/wallhaven-gallery ，可自由使用/修改/分发（保留版权与许可声明）。第三方组件许可见仓库 THIRD_PARTY_NOTICES.md。
- 平台：Windows x64；免安装包约 16MB（自带精简 Python），轻量版约 0.8MB（需 Python 3.10+）。
- 隐私：本地程序，无遥测；图库只监听 127.0.0.1，只访问 wallhaven API 和你自己的配置。
- 当前限制：仅 Windows；macOS/Linux 未支持。演示 GIF 只使用全年龄示例图，不含个人路径或账号。
- 截图建议（3 张）：① 资源管理器里的自动归档目录树；② 本地图库面板 + 扫描进度/瀑布流界面；③ 本地库灯箱底部显示原始文件名和收藏/轮放按钮。演示 GIF 见仓库 docs/demo.gif（1152×648）。
- 发帖前先读发现频道的提交规则；不要重复发帖或群发邮件。

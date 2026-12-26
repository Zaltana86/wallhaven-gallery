# 下载、图库与本地服务

源码位于 `src/wallhaven/`。先沿用户实际使用的入口查找状态归属，再选择隔离验证范围。

## 配置与下载

- 图库走 `wall_serve.py` 的 `/api/download/*` → `download_api.DownloadAPI.handle` → `config_manager.py` 和 `download_manager.py`。独立脚本从 `wallpaper.py` 的 `Config`、`load_user_config` 和 `query_groups` 查起。登录入口为 `wallhaven_login.py`，不得回显账号文件、凭据或请求令牌。
- `read` 仅返回可编辑值和 `revision`。保存与启动都要检查版本冲突。`save` 按差异原子写入，保留注释、自定义字段和私密值。`snapshot` 只生成当前任务快照。相对配置路径按配置文件所在目录解析，下载目录或索引路径与运行实例不一致时先保存并重启。
- `web/tag_categories.json` 是离线分类来源。`tag_browser.category_queries` 只接受不重复的二级分类编号并映射为关键词。精确标签使用 `id:<编号>`。手填关键词仅在选择合并时加入标签批次。测试分类、旧标签、重复选择及关键词保留。
- `DownloadManager` 管理单个任务及进度。通过 `checkpoint` 协作暂停、恢复和停止，暂停仍占用任务。重建索引时避免持有任务条件锁。区分文件已保存、任务终态和索引更新结果。
- 相关测试在 `tests/test_config.py`、`test_download.py`、`test_download_api.py` 和 `test_tag_browser.py`。改保存逻辑时覆盖外部编辑冲突、取消、写入中断和重新读取。

## 多图库与文件操作

- `wall_serve.py` 用 `ctx_for` 解析图库。默认页在 `/wall.html`，外部库在 `/local/<id>/wall.html`。外部索引与轮放目录位于 `.local_libraries/<id>/`，缩略图仍会写入源图片集合的 `_thumbs/`。选择文件夹只填路径，添加或重扫才建索引。系统选择器用 COM，免安装运行时裁掉了 Tcl/Tk。
- `app_state.json` 顶层保存全局收藏、轮放列表与间隔，`local_libraries` 保存注册信息。收藏和轮放分别维护。条目以 `(lib, href)` 标识，旧条目缺省为 `default`。前端 `itemKey` 去重，`itemUrl` 生成链接，灯箱操作使用 `lbItem` 的来源库。回归时在两个库放同名样本。
- `safe_image` 解析后检查所属根目录、存在性和扩展名。删除先由 `recycle_file` 将原图送入 Windows 回收站，失败须保留原图、缓存和状态。成功后清理关联缩略图、公共列表及轮放链接并重建所属索引。移除图库只解除登记和关联，保留源图，拒绝移除正在轮放的库。
- `sync_slideshow` 跨库取原图，建立硬链接，失败时复制。无可用源时直接返回，不能清空目标目录。间隔调整、停止和运行中同步按 `running_lib` 定位。`set_slideshow.ps1` 保持 ASCII，使用系统 `csc.exe` 编译，避免 PowerShell 5.1 的 CodeDom 临时目录权限问题。保留 `_run_ps` 的多编码回退。
- 缩略图沿用 `thumb_name_for` 和 `ensure_thumbs_many`，跨集合批处理，保留内存限制、损坏缓存检测、临时文件原子替换及进度回调。删除测试使用临时图和模拟回收站，同时验证失败分支。轮放测试隔离系统调用。

## 生命周期与更新

- 服务仅监听回环地址。普通 API 写入校验 `X-Token`。页面离开时 `pagehide` 通过信标通知 `/api/quit`，切换图库跳过通知。连续刷新时仅最新一代退出计时器有效。页面请求及 `/api/state` 会续活，验证关窗请检查端口。
- 新界面遇到旧接口时，核对实际监听端口、进程和源码版本。用隔离进程复验，避免中断在用图库。重建索引会写缓存，仅在目标范围内执行。
- 更新请求走 `/api/update/*` → `update_manager.py` → 独立更新器。活动请求、缩略图生成、登录和未结束下载会影响安装。保留启动健康检查与中断恢复。签名、安装测试和补发流程见[发布参考](release.md)。

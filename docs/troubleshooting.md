# 排错与技术备注

从主 README 移出来的内容，开发和排障时看这里。

## Civitai 发布

### 认证

只能用 Civitai API Key，不能复用浏览器里已登录的会话——MCP 的每个请求都要带 `Authorization: Bearer <key>`。

1. <https://civitai.com/user/account> → **API Keys** → 新建 **Full access** Key（需要 `MediaWrite`）；
2. 第一次右键发布时粘进窗口，点「测试连接」，再发布。

Key 存在 `<ComfyUI>/user/default/comfyui-waxa-tools/civitai.json`（明文本地文件，不要提交到 git），也可用环境变量 `CIVITAI_API_KEY` 兜底。

```json
{
  "api_key": "粘贴在这里",
  "mcp_url": "https://mcp.civitai.com/mcp",
  "proxy": "",
  "default_tags": ["comfyui"],
  "publish_immediately": true,
  "embed_metadata": true,
  "embed_prompt": true,
  "embed_workflow": false
}
```

`proxy` 留空时跟随系统 `HTTP(S)_PROXY`，代理连不上会自动再试一次直连；`none` 强制直连；填 `http://127.0.0.1:7890` 则固定走该代理不再回退。发布窗口的「高级 → 代理」可直接改。

「测试连接」分两段：先用 5 秒检查本机后端（`/waxa/civitai/settings`），再给 Civitai 21 秒硬超时，界面上每秒显示「正在连接 Civitai… N 秒」。若 Civitai 的 `whoami` 自身报 `user.getSelfStatus: Please use the public API instead`，窗口显示黄色警告而非「Key 无效」——那是 Civitai 侧接口下线。

账号需完成 onboarding 且未被静音，否则会拒绝发帖。

### 限制

| 项 | 说明 |
|---|---|
| 内容 | 只支持图片帖子；MCP 没有「上传模型文件」的工具 |
| 格式 | PNG / JPEG / GIF / WebP / AVIF；超 10 MB 或非这几种时自动转 JPEG（动图超限拒绝），转码后不写元数据 |
| 数量 | 一次一张；右键任务分组卡片时发的是代表图 |
| 关联模型 | 高级里可填 model version id，把帖子挂到某个 LoRA / 底模版本下 |
| 快速发布 | 请求在页面后台执行，上传完成前不要关闭或刷新页面；成功链接在 Console |
| 网络 | 默认系统代理 → 失败直连 |

### 排错

| 现象 | 处理 |
|---|---|
| 右键没有「发布到 Civitai」 | 确认 `WEB_DIRECTORY` 生效、Console 无 JS 报错；列表视图解析不到时切网格视图 |
| 401 Key 无效 | 重新生成 Full access Key，确认没有多余空格 |
| 403 / onboarding / muted | 到 Civitai 网页完成 onboarding 或解除静音 |
| 413 / 太大 | 超过 10 MB 且压缩后仍超限，先手动导出小图 |
| 测试连接一直转圈 | 看 5 秒预检结果：「本机后端没有响应」= 路由没加载，重启 ComfyUI；「版本不一致」= 前端缓存或后端旧代码 |
| 连接超时 / 系统代理失败 | 「高级 → 代理」填固定代理，或 `none` 强制直连 |
| 发帖成功但图不显示 | Civitai 正在扫描，处理完才会公开 |

### 实现方式

ComfyUI 的资产右键菜单硬编码在 `AssetsSidebarTab.vue` 里，没有扩展钩子。这里不改 ComfyUI 源码：

1. 捕获资产卡片上的 `contextmenu` / `…` 点击，解析预览图的 `/view?filename=…&type=…&subfolder=…`；
2. 等原生菜单出现，在顶部插入一项「发布到 Civitai」；
3. 点击后打开自绘窗口，调本机 `/waxa/civitai/*` 路由；
4. Python 侧用 `folder_paths` 校验路径、读文件，再用 `aiohttp` 调 Civitai MCP。

升级前端后原生菜单结构若变化，这一项可能失效；`web/civitai_publish_v025.js` 的 `findAssetRow` / `looksLikeAssetMenu` 是主要适配点。

## 资产查询

ComfyUI 的 `GET /api/assets` 只支持 `name / created_at / updated_at / size / last_access_time` 排序，`metadata_filter` 已标记 unsupported，也没有按星级排序。`assets_query.py` 因此用只读连接直接查同一个 SQLite 库：

- 生成时间取 `asset_contents.mtime_ns`（`assets.created_at` 是入库时间）；
- 星级读 `json_extract(user_metadata, '$.waxa_rating')`；
- 来源用 `asset_contents.path` 的目录前缀范围比较，比 `EXISTS(tag)` 快一倍；
- 查询都在 `asyncio.to_thread` 里跑，10 万行约 1~3 秒，不阻塞事件循环。

写评分时同时写 `user_metadata.waxa_rating` 和标签 `waxa:rating:N`：前者给卡片显示，后者给筛选用。`PUT /api/assets/{id}` 的 `user_metadata` 是整份替换，所以先读、合并、再提交。

索引与侧车文件都在 `<用户目录>/`：`waxa_asset_flags.db`（工作流 / 提示词标记）、`waxa_organize.json`（整理配置）。

## 局域网 / 手机访问

ComfyUI 原生支持，插件不做任何事：`--listen`（不带参数 = `0.0.0.0,::`）之后端口仍是 8188，前端所有请求都走 `api.apiURL()` 相对路径，换台机器访问天然跟着走。唯一一处绝对地址是 PicList 的默认占位 `http://127.0.0.1:36677`——那个请求由后端在本机发出，手机访问时也必须保持本机地址。

常见坑按出现频率排：

1. **地址被升级成 `https://`**。手机浏览器、部分输入法和 IM 内置浏览器会自作主张把裸地址补成 HTTPS，而本地没有证书，表现为白屏 / 「无法建立安全连接」/ 一直转圈。手动改回 `http://` 即可。
2. **Windows 防火墙**。第一次 `--listen` 启动要允许「专用网络」，否则路由器通、端口不通。
3. **手机和电脑不在同一网段**（访客 Wi-Fi、AP 隔离、公司网络常见）。
4. **`localhost` 在手机上指的是手机自己**，必须填电脑的内网 IP。

## 接口

| 路由 | 作用 |
|---|---|
| `GET /waxa/assets` | 资产管理器页面 |
| `GET /waxa/assets/query` | 排序 / 过滤 / 分页查询（`q` 同时匹配文件名、标签、标题、描述） |
| `GET /waxa/assets/meta?id=` | 单个资产的生成数据（图片 + 视频）；`&light=1` 去掉 workflow 图，只留 `has_workflow` |
| `GET /waxa/assets/folders?root=&path=` | 目录树的下一层 |
| `POST /waxa/assets/index` | 建立工作流 / 提示词侧车索引 |
| `GET /waxa/assets/index/status` | 索引进度 |
| `POST /waxa/assets/delete` | 删资产记录，可选 `delete_file` |
| `GET/POST /waxa/organize/config` | 读取 / 保存整理配置 |
| `POST /waxa/organize/preview` / `run` / `file` | 单文件 dry-run / 批量整理 / 单文件整理 |

## 开发约定

**每个节点都必须 i18n。** 新加节点没有 `locales/en` + `locales/zh` 翻译不算完成：节点名、描述、每个输入标签与 tooltip、combo 选项、输出标签、分类名都要翻。`inputs` 用 input id 作键，`outputs` 用索引 `"0"`/`"1"` 作键——两者不对称。

提交前必跑（用 venv 解释器，普通 python 拿不到真 `comfy_api`，会报假错）：

```powershell
cd <ComfyUI>/custom_nodes/comfyui-waxa-tools
& "<ComfyUI>/venv/Scripts/python.exe" -X utf8 check_i18n.py
python test_model_name.py        # 模型名解析
python test_civitai_publish.py   # Civitai 解析 / 压缩 / 元数据
python test_organize.py          # 模板渲染 / 序号 / 幂等 / 路径校验
python test_assets_query.py      # 筛选 SQL / 分隔符 / 日期边界
```

改完 locale 必须重启 ComfyUI——`build_translations()` 带 `@lru_cache(maxsize=1)`。

加节点：在 `nodes/` 下照 `model_name.py` 写一个模块（`node_id` 以 `Waxa` 开头），在 `nodes/__init__.py` 的 `MODULES` 里登记，补两个 locale 文件，重启即可。下拉必须用 `io.Combo.Input`，不要用 `io.String.Input` 假装 combo。

前端脚本按版本号命名（`waxa_assets_v026.js`）以绕开浏览器缓存，改名时要同步 `assets_query.py` 里的 `STANDALONE_PAGE`、JS 内的 CSS `import.meta.url`。`web/` 顶层每个 `.js` 都会被 ComfyUI 当扩展自动加载，新增入口脚本必须自带「不在目标页面就什么都不做」的守卫。

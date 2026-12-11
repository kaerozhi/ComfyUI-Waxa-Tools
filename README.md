# ComfyUI Waxa Tools

一些自用的小节点。每个功能都太小，不值得单独开一个包，所以集中在 `Waxa Tools` 分类下。

## 功能

- **Model Name Extractor**：从 UNet 路径生成 `底模/日期/模型名` 保存前缀，直接接 SaveImage。
- **Civitai 发布**：在 ComfyUI 资产视图右键发图到 Civitai（官方 MCP），支持编辑窗口和「快速发布」。
- **PNG 元数据开关**：发布时可选择嵌入生成参数 / 提示词 / ComfyUI 工作流，默认参数开、提示词开、工作流关。
- **资产评分 / 标签**：给内置资产管理器的每张图打 1~5 星、加自定义标签，并按评分 / 标签跨会话检索全库（需要 `--enable-assets`）。
- **Waxa 资产浏览器**：顶栏按钮打开独立页面 `/waxa/assets`（不重新加载 ComfyUI，刷新很快），瀑布流（行优先）+ 灯箱 + 右侧「生成数据」面板；支持搜索 / 排序 / 评分 / 范围 / 类型 / 日期 / 元数据筛选和右侧文件夹树，右键可复制提示词、在 ComfyUI 中加载工作流、导出、发布、删除。
- **批量操作**：卡片勾选框 + `Shift` 连选 + 框选（`Shift` 追加 / `Ctrl` 反选 / `Alt` 重选），选中后批量评分、加标签、移除记录或连磁盘文件一起删除。
- **灯箱快捷键**：`0`–`5` 评分、`D` 删除文件、`A` 归档、`P` 发布、`E` 编辑标题 / 描述 / 标签；这三项会自动带进 CivitAI 发布窗口。
- **视频元数据**：灯箱对 MP4 / WebM 读取容器里 ComfyUI 写入的 `prompt` / `workflow`，和图片一样显示资源、参数与提示词。
- **自动整理输出目录**：按模板把图片 / 视频移动到 `<底模>/<日期>/...`，可保护指定目录或只整理输出根目录；服务端定时扫描，不依赖浏览器开着。
- **i18n**：自带 en / zh 翻译，`check_i18n.py` 作为验收闸门。

## 安装

```bash
cd <ComfyUI>/custom_nodes
git clone https://github.com/kaerozhi/ComfyUI-Waxa-Tools.git comfyui-waxa-tools
```

重启 ComfyUI，节点出现在 `Waxa Tools` 分类下。无需额外 pip 依赖（Civitai 发布使用 ComfyUI 自带的 `aiohttp` 和 Pillow）。

> Civitai 发布需要带「资产 / Assets」侧栏的新版 ComfyUI 前端。

## 目录结构

```
custom_nodes/comfyui-waxa-tools/
├── __init__.py           # 注册入口
├── civitai_publish.py    # Civitai MCP 发布路由（HTTP，不是节点）
├── assets_query.py       # 资产排序 / 过滤查询 + 工作流索引（HTTP，不是节点）
├── organize.py           # 输出目录自动整理（模板 / 保护目录 / 定时扫描）
├── web/
│   ├── civitai_publish_v025.js # 资产视图右键菜单 + 发布窗口
│   ├── civitai_v025.css
│   ├── waxa_assets_v026.js     # 资产浏览器：瀑布流 / 灯箱 / 文件夹树 / 整理设置
│   ├── waxa_assets_v026.css
│   └── waxa_assets_page_v026.js # /waxa/assets 页面的入口（在 ComfyUI 里自动加载时不做任何事）
├── nodes/
│   ├── __init__.py       # MODULES 列表，加节点改这里
│   └── model_name.py     # Model Name Extractor
├── locales/
│   ├── en/{main,nodeDefs}.json
│   └── zh/{main,nodeDefs}.json
├── check_i18n.py         # i18n 验收闸门（必须通过）
├── test_model_name.py    # 逻辑自测
├── test_civitai_publish.py # Civitai 发布逻辑自测
└── README.md
```

## 🔴 硬性规则：每个节点都必须 i18n

**新加节点没有 `locales/en` + `locales/zh` 翻译，不算完成。**

必须翻译：节点名、描述、每个输入标签与 tooltip、每个 combo 选项、每个输出标签与 tooltip、分类名。

`inputs` 用 **input id** 作键，`outputs` 用**索引** `"0"`/`"1"` 作键——两者不对称。

**提交前必跑**：

> 下文的 `D:\AI\ComfyUI` 请替换成你的实际安装路径。

```powershell
cd D:\AI\ComfyUI\custom_nodes\comfyui-waxa-tools
& "D:\AI\ComfyUI\venv\Scripts\python.exe" -X utf8 check_i18n.py
```

必须用 venv 解释器（普通 python 拿不到真 `comfy_api`，会报一堆假错）。退出码 0 才算通过。

改完 locale 后**必须重启 ComfyUI**——`build_translations()` 带 `@lru_cache(maxsize=1)`。

## 已收录节点

### Model Name Extractor

根据载入的模型，直接生成一个**完整的保存前缀**，接 SaveImage 即可，不需要任何拼接节点。

```
Krea2\pornmasterv31_Krea2_Turbo.safetensors
    →  Krea2/2026-10-17/pornmasterv31

MinimaxH3\minimax_h3_fl2va_pruned_int8_convrot.safetensors      (shorten=no)
    →  MinimaxH3/2026-10-17/fl2va_pruned

QwenImage21\qwen_image_2.1_bf16.safetensors
    →  QwenImage21/2026-10-17/base

SeedVR2\seedvr2_3b_int8_convrot.safetensors
    →  SeedVR2/2026-10-17/3b
```

分类：`Waxa Tools` · 搜索：`Model Name Extractor`

#### 接线

```
UNet loader with Name (Image Saver)
├── MODEL ────→ 采样器
└── filename ─→ Model Name Extractor ──→ SaveImage.filename_prefix
```

SaveImage 会把前缀里的斜杠变成子文件夹并自动创建，最后补上 `_00001_`：

```
output\Krea2\2026-10-17\pornmasterv31_00001_.png
```

**只有 `filename_prefix` 一个输出**，不再拆成 model_name / folder / date_path 三个片段。

#### 输入

| 输入 | 默认 | 说明 |
|---|---|---|
| `model_path` | `""` | UNet 路径。接 `UNet loader with Name (Image Saver)` 的 `filename` 输出，或 `WASWidgetToString` 读到的值 |
| `shorten` | `yes` | `yes` 只留第一个词；`no` 保留全部幸存词 |
| `fallback_name` | `base` | 剥完什么都不剩时用的名字 |
| `date` | `""` | 前缀中间那层。留空 = 运行当天 `2026-10-17`；可填 strftime（`%Y-%m` → `2026-10`，`%Y-%m-%d_%H%M` → 带时间）；填无 `%` 的固定字符串则每次都进同一文件夹 |

#### 输出

| 输出 | 说明 |
|---|---|
| `filename_prefix` | 完整前缀 `底模/日期/模型名`，末尾不带分隔符 |

#### 规则

1. **剥扩展名** —— 只剥已知扩展名（`.safetensors`/`.ckpt`/`.pt`/`.gguf`…），可重复剥（`x.safetensors.safetensors` 真实存在）
2. **剥尾部量化段** —— `int8`/`int4`/`fp8`/`bf16`/`convrot`/`conv`/`clean`/`ema`/`gguf` 等，剥到底
3. **剥与文件夹重复的前缀** —— 大小写、`-`、`_`、空格、点全无关。`MinimaxH3` 认得出 `minimax_h3`/`Minimax-h3`；`QwenImage21` 认得出 `qwen_image_2.1`
4. **`shorten=yes`** 时只留第一个幸存词
5. 什么都不剩 → `fallback_name`

#### 故意**不**剥的词

| 词 | 原因 |
|---|---|
| `pruned` | `fl2va_pruned` 和 `fl2va` 是两个不同的权重 |
| `turbo` | `qwen_image_2.1_turbo` 是独立模型，不是 base 的量化 |
| `2.1` / `1.5` 等版本号 | 版本是模型身份的一部分 |

#### `shorten` 怎么选

**同一文件夹里有多个模型共享第一个词 → 必须用 `no`。**

`Krea2` 里有 7 个 `Moody*`、3 个 `Muse*`、3 个 `kreamania*`，用 `yes` 会全塌成 `moody`/`muse`/`kreamania`。

| 文件夹 | 建议 |
|---|---|
| `Krea2` | `no` |
| `MinimaxH3` | `no`（`fl2va` vs `fl2va_pruned` 要区分） |
| `QwenImage21` | 都行 |
| `SeedVR2` | 都行 |

**要一份配置通吃，用 `no`。** 只有想把 `pornmasterv31_krea2_turbo` 收短时才用 `yes`。

#### 接线

```
UNet loader with Name (Image Saver)
├── MODEL ────→ 采样器（原样，不用动）
└── filename ─→ Model Name Extractor.model_path
                   ├── model_name → SaveImage.filename_prefix
                   ├── folder     → 保存子目录（可选）
                   └── date_path  → 保存前缀（可选）
```

`UNet loader with Name (Image Saver)` 来自已装的 `comfyui-image-saver`，源码 `nodes_loaders.py:60` 直接 `return (model, unet_name)`，输出的就是原始相对路径。

---

## Civitai 发布（资产视图右键菜单）

在 ComfyUI 自带的 **资产视图**（左侧 `资产 / Assets`，生成的图片和导入的图片）里，右键任意图片卡片 → **发布到 Civitai**。也可以在卡片悬停时点右上角的 `…` 再选。

菜单里有两项：

- **发布到 Civitai**：打开发布窗口，可以改标题/描述/标签、选三个元数据开关、测试连接；
- **快速发布到 Civitai**：不打开窗口，按已保存的默认标签、立即发布/草稿设置和三个开关**在后台直接发**。标题默认用卡片标题（没有则用文件名），描述留空；结果显示为右上角 toast，帖子链接同时打到浏览器 Console。没有配置 Key（含 `CIVITAI_API_KEY`）时会自动打开发布窗口让你先填 Key。

发布窗口会：

1. 把图片上传到 Civitai（官方 MCP `upload_image`，上限 10 MB，超限自动转 JPEG 并缩放）；
2. 创建 Civitai 帖子（`create_post`），可以立即发布，也可以存成草稿；
3. 按窗口里的三个开关把生成信息写进 PNG 元数据（见下）；
4. 返回帖子链接；如果图片还在扫描，会提示“审核/处理中”。

### 元数据开关

发布窗口里的 **图片元数据** 一组有三个复选框，默认值会记住：

| 开关 | 默认 | 写入内容 |
|---|---|---|
| 生成参数 | 开 | A1111 `parameters` 块里的 Steps / Sampler / Schedule type / CFG / Seed / Size / Model / Denoising |
| 提示词 | 开 | 同一块里的正向、负向提示词 |
| 工作流 | **关** | ComfyUI 的 `prompt` / `workflow` 两个 chunk，开着才能把图片拖回 ComfyUI |

实现是**直接在 PNG chunk 上增删**，不重新编码像素，所以画质和文件内容不变。原图来自 ComfyUI 的 Save Image 时，优先复用 PNG 里已有的 `parameters`（例如 SeeSee 的 Civitai Metadata 节点写入的完整哈希）；没有时用 `prompt` chunk 里的 API 图静态推导（模型名、LoRA、种子、步数等，**不计算模型哈希**，所以 Civitai 不会自动关联模型版本）。

关闭的项会被**真正删除**：例如关闭“工作流”后，即使原图带着 `workflow` chunk，上传的图里也不会有。非 PNG 图片（JPEG/WebP/GIF）按原样上传，不会写入元数据。

只开“提示词”、关掉“生成参数”时，参数块只保留提示词，并补一行 `Steps: 0`，让 Civitai 仍能按 A1111 文本识别；这是格式要求，不是生成参数泄漏。

### 认证

**只能使用 Civitai API Key，不能复用浏览器里已登录的会话。** Civitai MCP 的每个请求都要带 `Authorization: Bearer <key>`。

1. 打开 <https://civitai.com/user/account>；
2. 在 **API Keys** 里新建一个 **Full access** Key（需要 `MediaWrite` 权限）；
3. 第一次右键发布时把 Key 粘进窗口，点 **测试连接**，再发布。

Key 保存在本机：

```
<ComfyUI>/user/default/comfyui-waxa-tools/civitai.json
```

这是明文本地文件，和 ComfyUI 的其他用户配置同级；不要提交到 git、不要发给别人。也可以用环境变量 `CIVITAI_API_KEY` 作为后备。

文件内容大致是：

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

`proxy` 留空时跟随系统的 `HTTP(S)_PROXY`，**代理连不上会自动再试一次直连**；填 `none` 强制直连；填 `http://127.0.0.1:7890` 则固定走该代理（不再回退）。发布窗口的「高级 → 代理」可以直接改，不用手改 JSON。

「测试连接」分两段：先用 5 秒检查本机后端（`/waxa/civitai/settings`），再给 Civitai 21 秒硬超时；界面上每秒显示“正在连接 Civitai… N 秒”，窗口标题会显示前后端版本号（当前 v0.3.4），任何一段卡住都会直接报出是哪一段。如果 Civitai 的 `whoami` 工具本身报 `user.getSelfStatus: Please use the public API instead`，窗口会显示黄色警告而不是“Key 无效”——那是 Civitai 侧接口下线，不代表 Key 有问题。

账号必须已经完成 onboarding、没有被静音（muted），否则 Civitai 会拒绝发帖。

### 限制

| 项 | 说明 |
|---|---|
| 内容 | **只支持图片帖子**。Civitai 官方 MCP 没有“上传模型文件”的工具，所以这个菜单不能发布 LoRA/底模；模型上传仍需走 Civitai 网页或它自己的模型 API |
| 格式 | PNG / JPEG / GIF / WebP / AVIF；超过 10 MB 或非这几种格式时自动转 JPEG（动图超限会被拒绝），转码后不再写入元数据 |
| 数量 | 一次发一张。右键的是任务分组卡片时，发的是该分组的代表图 |
| 关联模型 | 高级里可填 `model version id`，把帖子挂到某个 LoRA/底模版本下 |
| 快速发布 | 请求在页面后台执行；上传完成前不要关闭/刷新页面，否则请求会被浏览器中断。成功后的帖子链接在浏览器 Console 里 |
| 网络 | 默认跟随系统 `HTTP(S)_PROXY`，失败自动尝试直连；可在「高级 → 代理」或 `civitai.json` 里固定代理，`"none"` 强制直连 |

### 实现方式

ComfyUI 当前的资产右键菜单是硬编码在 `AssetsSidebarTab.vue` 里的，没有扩展钩子。这里**不改 ComfyUI 源码**，而是：

1. 捕获资产卡片上的 `contextmenu` / `…` 点击，解析预览图 `/view?filename=…&type=…&subfolder=…`；
2. 等原生菜单出现后，在菜单顶部插入一项“发布到 Civitai”；
3. 点击后打开自绘的发布窗口，调用本机的 `/waxa/civitai/*` 路由；
4. Python 路由用 `folder_paths` 做路径校验并读取文件，再用 `aiohttp` 调 Civitai MCP。

所以升级 ComfyUI 前端后，如果原生菜单结构变化，这一项可能失效；`web/civitai_publish_v025.js` 里的 `findAssetRow` / `looksLikeAssetMenu` 是主要适配点。

### 排错

| 现象 | 处理 |
|---|---|
| 右键没有“发布到 Civitai” | 确认 `WEB_DIRECTORY` 已生效、浏览器控制台没有 JS 报错；列表视图解析不到时切网格视图 |
| 提示 API Key 无效（401） | 重新生成 Full access Key；确认没有多余空格 |
| 提示 403 / onboarding / muted | 到 Civitai 网页完成 onboarding，或解除静音 |
| 提示 413 / 太大 | 图片超过 10 MB 且压缩后仍超限；先手动导出小一点的图 |
| 测试连接一直转圈 | 先看 5 秒预检的结果：“本机后端没有响应”= 扩展路由没加载，重启 ComfyUI；“版本不一致”= 前端缓存或后端旧代码。前端 JS 已改名为 `civitai_publish_v025.js`，正常刷新即可绕开旧缓存；F12 Console 里会有 `[waxa] ... v0.3.4` 日志 |
| 连接超时 / 提示系统代理失败 | 在「高级 → 代理」里填 `http://127.0.0.1:7890`，或填 `none` 强制直连。留空时的顺序是：系统代理 → 直连 |
| 测试显示“whoami 接口已下线” | Civitai 的 `whoami` 工具自身报错，不能据此判断 Key；直接点发布，权限问题会在发帖时返回 |
| 发帖成功但图不显示 | Civitai 正在扫描，等它处理完；处理前不会公开 |

---

## 资产评分 / 标签（内置资产管理器）

给 ComfyUI 自带资产浏览器补上 1~5 星评分、自定义标签，以及一个按评分 / 标签检索**全库**的独立视图。

### 前提：必须开资产系统

```bat
python main.py ... --enable-assets
```

没开时资产没有持久 UUID，卡片上不会出现星级，只有会话历史。**命令行里每个参数之间必须有续行符 `^`**——少一个 `^`，`--enable-assets` 会变成一条独立命令，ComfyUI 照常启动但资产系统根本没开，表现为“加了参数还是看不到历史资产”。

首次启动会在后台扫描 `output` / `input` / `models`：资产数从 0 开始逐步增加，**不用重启**。进度可看 `GET /api/assets/seed/status`，日志里会有 `Seeder start (roots=...)`。输出目录很大（几万张图）时，快速建索引约几十秒，补元数据会持续更久，但列表在索引阶段就能用。

### 用法

- **评分**：资产卡片底部 5 颗星，点第 N 颗 = N 星，再点同一颗 = 清除。
- **标签**：卡片右下角 🏷，逗号分隔编辑；`input` / `output` / `temp` 这类系统标签删除会被后端拒绝并回显。
- **筛选 / 排序**：资产浏览器右下角「Waxa 筛选」打开独立视图，跨会话检索整个库。宽屏时工具栏一行搞定；窗口变窄（<1180px）自动切成「左搜索 / 右『排序和筛选』『刷新』｜『整理』『文件夹』」，四个下拉、期间筛选（元数据 / 工作流 / 提示词 / 日期 / 标签）全部收进「排序和筛选」面板，一行一项，刷新与整理、文件夹仍是独立按钮：
  - 搜索框 + 搜索类型（名称 / 标签）；
  - 排序：生成时间（文件 mtime）↑↓、入库时间、名称 A→Z / Z→A、大小、评分 ↑↓；
  - 评分下拉：★5…★1 / 未评分；
  - 来源下拉：媒体（输出 + 输入 + 临时）、输出、输入、临时、全部；
  - 类型下拉：全部 / 图片 / 视频 / 音频；
  - 「筛选」弹出层：有元数据 / 有工作流 / 有提示词、起止日期、标签（AND）。
- **瀑布流**：图片按原始比例显示，列宽固定、列高独立，不裁切；按行优先排列，第一行就是最新的一条。
- **灯箱**：点图在当前页面放大，← / → 切换，Esc 关闭，可「打开原图」；不会跳出去。
- **右键菜单**：预览、在新标签页打开原图、在 ComfyUI 中加载工作流、发布到 Civitai…、快速发布到 Civitai、复制文件名、编辑标签。Civitai 两项复用本包的发布流程（`window.waxaCivitai` 暴露）。
- **分页**：底部上一页 / 下一页 + 页码输入框，可直接跳转到记得的那一页。

入口说明：

- ComfyUI 原生资产管理器**没有独立窗口/独立 URL**，它是左侧栏的一个 tab（命令面板里的 `Toggle Assets Sidebar`），选中节点图片时另有一个弹窗；两种卡片（弹窗的 `AssetCard`、侧栏的 `MediaAssetCard`）都会注入星级。
- Waxa 自己的入口是页面右下角固定的「Waxa 筛选」按钮，只要屏幕上有资产卡片就会出现，弹窗和侧栏都能用。
- **顶栏常驻入口**：ComfyUI 顶栏操作区（LoRA Manager 旁边）有一个「Waxa 资产」按钮，图标是四宫格；点它在新标签页打开资产管理器（页签标题为「Waxa 资产管理器」），不用再手输地址。新窗口被浏览器拦截时自动退回当前页的全屏视图。
- 资产管理器现在是一个**独立页面**：`http://127.0.0.1:8188/waxa/assets`（或点筛选弹窗右上角的 `⤢`）。它由 ComfyUI 的 aiohttp 直接提供，不加载 ComfyUI 的单页应用，所以刷新只要几百毫秒，而 `?waxa=assets` 每次都要把整个前端重新引导一遍（几秒）。页面全屏铺满，适合当成图库窗口单独放一块屏。
- 「在 ComfyUI 中加载工作流」优先交给**已经打开的 ComfyUI 标签页**，不新开页签：独立页面用 `BroadcastChannel("waxa-assets")` 发一条请求，ComfyUI 那边的扩展收到后直接把工作流载入当前画布（600ms 内没人应答才回退到 `?waxa=workflow&asset=<id>` 新标签页）。图片和视频都支持，视频没有内嵌工作流时会在 ComfyUI 侧弹提示。在 ComfyUI 页内打开的弹窗里点它，就是直接载入当前画布。

### 为什么需要自己的查询接口

ComfyUI 的 `GET /api/assets` 只支持 `name / created_at / updated_at / size / last_access_time` 排序，`metadata_filter` 已被官方标记为 unsupported，也没有「按星级排序」。所以 `assets_query.py` 用**只读连接**直接查同一个 SQLite 库：

- 生成时间用 `asset_contents.mtime_ns`（`assets.created_at` 是入库时间，不是生成时间）；
- 星级读 `json_extract(user_metadata, '$.waxa_rating')`；
- 来源用 `asset_contents.path` 的目录前缀范围比较（`path >= 前缀 and path < 前缀+1`），比 `EXISTS(tag)` 快一倍；
- 所有查询都在 `asyncio.to_thread` 里跑，10 万行级别约 1~3 秒，不会卡住 ComfyUI 的事件循环。

### 工作流 / 提示词索引

资产库只存文件名、尺寸这类 `system_metadata`，**不存** PNG 里的 prompt / workflow。首次勾选「有工作流」或「有提示词」时，插件会在后台建立一次索引：

- 用 Pillow 只读 PNG 文本块，不加载像素；约 6.4 万张图 ≈ 3.5 分钟；
- 结果写在 `<用户目录>/waxa_asset_flags.db`（本机实测 64,181 张 PNG，44,992 张含 workflow、62,782 张含 prompt）；
- 按 `content_id + mtime_ns` 增量更新，文件没变就跳过；
- 索引期间对话框会显示进度，ComfyUI 可以照常用；只对 PNG 生效，WebP / MP4 不计入。

### 存储方式

- 评分同时写入 `user_metadata.waxa_rating` 和标签 `waxa:rating:N`。前者给卡片显示，后者给筛选用——ComfyUI 的 `metadata_filter` 已标记 unsupported，只能靠标签检索。
- `PUT /api/assets/{id}` 的 `user_metadata` 是**整份替换**，所以写入前先读详情、合并、再提交；同时改评分和标签不会互相覆盖。
- 筛选视图走 `/api/assets?tags_any=output,temp,input&tags_none=missing,...`，模型文件（`models` 标签）不会混进来。

### 限制

- 资产系统在源码里标注为 beta，接口随 ComfyUI 升级可能变；选择器集中在 `web/waxa_assets_v026.js` 顶部的 `UUID_RE` 和 `injectCard` / `ensureFilterBar`。
- 评分/标签只在本机数据库，不随图片文件走；换机器或删 `comfyui.db` 会丢。
- 卡片只有在渲染出 `img` / `video` 之后才会注入星级，懒加载列表滚到才会出现，属正常。

---

## Waxa 资产浏览器

内置资产管理器只能看「本次会话」生成的资产，且没有排序 / 过滤 / 评分入口。这个视图直接读 `comfyui.db`（只读连接），所以重启后仍然能翻全库。

### 入口

- 顶栏「Waxa 资产」按钮：在新标签页打开资产管理器独立页面（`/waxa/assets`），刷新只重载这一页；被拦截时回退为页内弹窗。
- 资产卡片旁的悬浮按钮：在页内打开同一个视图。
- 直接访问 `http://127.0.0.1:8188/waxa/assets`（旧的 `/?waxa=assets` 仍然可用，但会整页加载 ComfyUI）。

### 界面

- **瀑布流**：按图片实际比例排版，不裁切；视频 / 音频用占位块。
- **灯箱**：点击卡片在原窗口内预览，`←` / `→` 切换，`Esc` 关闭；右侧「生成数据」面板显示使用的资源、提示词 / 负向提示词、Steps / CFG / Seed / Sampler / Size 等参数，支持逐项复制和「复制全部」。
- **工具栏**：搜索类型（文件名 / 标签）+ 搜索框；排序、评分、范围、类型；「筛选」里是元数据 / 工作流 / 提示词 / 时间段 / 标签；「整理」打开自动整理设置；「文件夹」展开右侧目录树。
- **文件夹树**：按输出 / 输入 / 临时根目录懒加载，点击目录只显示该目录的资产；「包含子文件夹」默认开，关掉后只显示当前层级的文件。「全部文件夹」清除目录过滤。
- **分页**：上一页 / 下一页 + 页码输入，页码框回车直接跳转。

### 右键菜单

预览 · 在新标签页打开原图 · 复制提示词 · 在 ComfyUI 中加载工作流 · 导出工作流 · 发布到 CivitAI… · 快速发布到 CivitAI · 复制文件名 · 标签 · 删除。

「在 ComfyUI 中加载工作流」不会新开页签：优先通过 `BroadcastChannel` 交给已打开的 ComfyUI 标签页直接载入当前画布，600ms 内没人应答才回退到 `?waxa=workflow&asset=<id>` 新页面。视频用的是同一套入口，MP4/WebM 里没有内嵌工作流时会在 ComfyUI 侧报错提示。「删除」只删资产记录（`DELETE /api/assets/{id}`），磁盘文件保留。

### 视频元数据

ComfyUI 的 `SaveVideo` 会把 API 格式的 `prompt`（以及开启保存时的 `workflow`）写进 MP4 / WebM 容器标签，灯箱通过 PyAV 读取这些标签，因此视频同样能显示资源、参数和提示词。没有内嵌标签的旧视频（或用其他工具转码过的文件）只会显示尺寸 / 时长 / 帧率。

### 接口

| 路由 | 作用 |
|---|---|
| `GET /waxa/assets/query` | 排序 / 过滤 / 分页查询 |
| `GET /waxa/assets/meta?id=` | 单个资产的生成数据（图片 + 视频） |
| `GET /waxa/assets/folders?root=&path=` | 目录树的下一层（含文件数与是否有子目录） |
| `POST /waxa/assets/index` | 建立「有工作流 / 有提示词」侧车索引 |
| `GET /waxa/assets/index/status` | 索引进度 |

侧车索引位于 `<user_dir>/waxa_asset_flags.db`，只存 `content_id` 与两个布尔值，不动 ComfyUI 自己的库。

---

## 自动整理输出目录

按模板把输出文件移动到子目录，默认关闭。配置写在 `<user_dir>/waxa_organize.json`，不碰 ComfyUI 的设置文件。

### 模板变量

| 变量 | 含义 |
|---|---|
| `<base model>` | Checkpoint 所在目录名（如 `Moss`）；取不到时为 `Unknown` |
| `<date:yyyy-MM-dd>` | 文件修改时间，支持 `yyyy` `MM` `dd` `HH` `mm` `ss` |
| `<finetuned model name>` | Checkpoint 文件名（不含扩展名） |
| `<title:optional>` | PNG 文本块里的 `title` / `Title` / `name`；为空时连同相邻的 `-` 一起省略 |
| `<000x>` | 目录内序号，位数 = `0` 的个数 + `x`；已有文件取最大值 +1 |
| `<seed>` `<width>` `<height>` `<lora>` `<prompt:40>` | 生成参数；`prompt:N` 截断到 N 个字符 |

默认模板：

```
<base model>/<date:yyyy-MM-dd>/<finetuned model name>-<title:optional>-<000x>
```

例：`Moss/2026-12-10/pornmasterMoss_v1-My Title-0001.png`；标题为空时是 `pornmasterMoss_v1-0001.png`。

### 行为

- **延迟扫描**：只处理修改时间早于 `min_age_minutes`（默认 2 分钟）的文件，避免刚保存就被移走导致预览 404。
- **服务端定时器**：启用后每 5 分钟扫一次（每次最多 100 个），不需要打开资产页面；「立即整理」一次 50 个。
- **幂等**：已经在目标目录、且文件名符合模板的文件不会被重新编号；第二次扫描不会产生 `-0001-1` 之类的副本。
- **保护目录**：`protected` 里一行一个，相对输出目录或绝对路径；命中后整棵子树跳过。
- **只整理根目录**：`root_only` 打开后只处理输出根目录下的文件，所有子文件夹自动受保护。
- **索引刷新**：移动后调用 `POST /api/assets/seed {roots:["output"]}` 让 ComfyUI 重建路径（10 分钟最多一次）；资产的内容哈希不变，评分和标签不会丢。
- **范围**：只处理输出目录内的图片和视频（png / jpg / jpeg / webp / bmp / tif / tiff / mp4 / webm / mov / mkv / m4v）；输入、临时、模型目录不动。
- **预览**：dry-run，最多列出 5 条 `源 → 目标`，不写盘。

### 接口

| 路由 | 作用 |
|---|---|
| `GET /waxa/organize/config` | 读取配置（含默认模板） |
| `POST /waxa/organize/config` | 保存 `enabled` / `template` / `protected` / `root_only` / `min_age_minutes` |
| `POST /waxa/organize/preview` | 单个文件的 dry-run |
| `POST /waxa/organize/run` | 批量整理，`{dry_run, limit}` |
| `POST /waxa/organize/file` | 整理单个已保存文件（供执行钩子调用） |

---

## 加一个新节点

1. 在 `nodes/` 下建 `your_feature.py`，照着 `model_name.py` 写：

```python
from comfy_api.latest import io

class MyNode(io.ComfyNode):
    @classmethod
    def define_schema(cls) -> io.Schema:
        return io.Schema(
            node_id="WaxaMyNode",          # 必须以 Waxa 开头，避免撞车
            display_name="My Node",
            category="Waxa Tools",
            inputs=[...],
            outputs=[...],
        )

    @classmethod
    def execute(cls, ...) -> io.NodeOutput:
        return io.NodeOutput(...)

NODES = {"WaxaMyNode": MyNode}
DISPLAY_NAMES = {"WaxaMyNode": "My Node"}
```

2. 在 `nodes/__init__.py` 里 import 并加进 `MODULES`：

```python
from . import model_name, your_feature
MODULES = (model_name, your_feature)
```

3. **在 `locales/en/nodeDefs.json` 和 `locales/zh/nodeDefs.json` 里补全翻译**（不补就跑不过 `check_i18n.py`）。

4. 重启 ComfyUI。`__init__.py` 会自动收集，某个模块炸了只跳过它，不影响其他节点。

### 写输入时的两个坑

- **下拉必须用 `io.Combo.Input(id, options=[...], default=...)`**，不要用 `io.String.Input` 假装 combo（让人手打 yes/no）——前端会渲染成文本框，选项翻译也没处挂
- **不做 i18n 就直接过不了闸门**，`check_i18n.py` 会列出缺哪一项

## 自测

```powershell
cd D:\AI\ComfyUI\custom_nodes\comfyui-waxa-tools
python test_model_name.py                                      # 模型名解析，33 条
python test_civitai_publish.py                                 # Civitai 解析/压缩/元数据，24 条
python test_organize.py                                        # 模板渲染/序号/幂等/路径校验，13 条
python test_assets_query.py                                    # 筛选 SQL/分隔符/日期边界，10 条
& "D:\AI\ComfyUI\venv\Scripts\python.exe" -X utf8 check_i18n.py  # i18n 闸门
```

`test_model_name.py` 当前 **33/33 通过**，覆盖机器上全部 47 个真实 UNet 模型中的代表样本：Krea2 的 `Moody*`/`Muse*`/`kreamania*` 家族、MinimaxH3 的 `fl2va`/`ref2va`/`hybrid`、QwenImage21 带点版本号、SeedVR2 的 3b/7b、双扩展名、空输入。

## 版本

`0.3.5` — 资产浏览器的选择与详情体验。网格支持**框选**，规则与 Windows 资源管理器一致：直接拖拽重新选择，`Shift` 追加，`Ctrl` 反选（已选的减、未选的加），`Alt` 重新选择；从卡片上开始拖也可以，移动超过 5px 才算框选，不移动仍然是点开大图。框选用视口坐标绘制，滚动不会错位。选中后的批量条改成主题色（`--waxa-accent`，默认取 ComfyUI 主色）实心底、内容居中，和静止状态的工具栏区分开。

灯箱快捷键：`0`–`5` 评分（`0` 清除）、`D` / `Del` / `Backspace` 删文件、`A` 归档（只移除资产记录）、`P` 发布到 CivitAI、`E` 编辑；底部有一条快捷键提示。灯箱右侧面板顶部新增「资产信息」——标题、描述、标签，位于生成数据之上；`E` 或「编辑」打开编辑窗口，标题与描述存进资产的自定义元数据（`waxa_title` / `waxa_description`），标签仍写 ComfyUI 的标签系统。右键菜单与快捷键发布时，标题、描述、标签会自动带进 CivitAI 发布窗口（描述走 `detail`），不必重填。

`0.3.4` — 资产浏览器支持批量操作。资产卡片左上角有勾选框（悬停显示，`Shift` 连选一段范围，`Esc` 清空选择），选中后工具栏下方出现批量条：批量评分（含清除）、批量加标签（追加，逗号分隔）、批量移除记录、批量连磁盘文件一起删除，全部走同一个确认与失败计数逻辑，单项失败不会中断其余项。评分写入逻辑抽成 `writeRating()`，单个评分与批量共用。另外修掉音频资产在侧车里被标成 `image` 的问题（`SaveAudio` 产出的 .flac/.mp3 之前会在列表里显示成坏图），现在按 mime 前缀分到 `audio`，灯箱用播放器渲染。

`0.3.3` — 资产管理器变成独立页面。新增 `GET /waxa/assets` 与 `/waxa/static`，页面只加载自己的脚本与样式，不引导 ComfyUI 单页应用，刷新从数秒降到几百毫秒（思路同 LoRA Manager 的 `/loras`，但复用同一个 8188 端口，省掉跨端口 CORS 与代理）。顶栏「Waxa 资产」与弹窗右上角 `⤢` 都改为打开这个页面。分页位置写进筛选记忆，刷新后回到上次那一页，库变短时自动收敛到最后一页。窄屏工具栏按「左搜索 / 右『排序和筛选』『刷新』｜『整理』『文件夹』」重做，「排序和筛选」面板接管全部排序与筛选（排序、评分、范围、类型、元数据、工作流、提示词、日期、标签），刷新/整理/文件夹恢复为独立按钮。瀑布流由 CSS 多列改为按最短列放置的行优先排布：第一行即最新，图片解码与容器宽度变化都会重排。

同版本内还修掉两个 0.3.2 遗留问题：独立视图不再用 sessionStorage 和窗口名做「粘性记忆」（新标签页会复制 opener 的 sessionStorage、窗口名也会跨页面残留，导致普通页签被改写成 `?waxa=assets`、主界面不可用），现在只认地址里的 `?waxa=assets`，并在启动时清掉旧键；独立页面的 `apiURL` / `fetchApi` 兜底不再无条件补 `/api`（后端给的 `/api/view?...` 曾被拼成 `/api/api/view?...`，图全部裂开）。

宽屏下「排序和筛选」按钮不再出现（首次测量被当成"没有变化"跳过，按钮显示了但面板是空的）；下拉展开列表改用深色配色（`color-scheme: dark`），不再是浅灰底白字；视频也能加载内嵌工作流，而且优先通过 `BroadcastChannel` 直接送进已打开的 ComfyUI 标签页，不再每次都新开页签（没人应答才回退）。窄屏下筛选数量角标转移到「排序和筛选」按钮上，不会再看不到当前有几项筛选。

`0.3.2` — 资产管理器改名与交互修复。窗口标题改为「Waxa 资产管理器 / Waxa Assets Manager」，独立标签页使用与工具栏一致的网格图标，便于在多个页签间区分；独立标签页保留 `?waxa=assets` 地址并记住窗口身份，刷新后仍停留在管理器而不是跳回默认工作区；从顶栏打开改为普通标签页（不再是只有地址栏的弹窗）。修复评分星标点击后不刷新（此前只有触发重新拉取时才看得到效果）；窄窗口下排序/筛选收进下拉面板，一行一项，不再挤成两行或重叠。删除菜单拆成「移除资产记录」和「删除（含磁盘文件）」两种，后者在确认后同时删除 output/input/temp 中的原文件（同一内容仍被其他资产引用时保留文件）。

`0.3.1` — 资产浏览器体验与整理器正确性修复。顶栏「Waxa 资产」按钮改为与 Manager 一致的纯色扁平样式（去渐变/描边/阴影、小圆角、线性图标）；工具栏在窄宽度下保持单行，限制下拉宽度并在悬停时显示完整选项。筛选条件（搜索、排序、评分、范围、类型、日期、标签、文件夹）自动记忆，下次打开恢复；标签筛选支持自动补全；视频卡片显示时长与分辨率；独立窗口在资产系统未开启时显示常驻引导与重试。整理器修复：无序号模板因重名生成的 `-2` 后缀在二次扫描时被继续递增、Windows 正斜杠路径导致文件夹过滤失效、扫描到 2 万文件提前中断、`<x>` 纯 x 序号宽度、可选变量为空时残留尾部连字符，以及整理预览/单文件接口的路径穿越校验；索引重建时清理已物理删除内容的侧车标记。新增 `test_organize.py`、`test_assets_query.py` 共 23 条离线测试。

`0.3.0` — 新增独立 Waxa 资产浏览器：瀑布流、灯箱生成数据面板（图片与视频）、右侧文件夹树、评分/标签、搜索/排序/范围/类型/日期/元数据筛选与分页；PNG 工作流/提示词侧车索引；输出目录按模板自动整理（保护目录、仅根目录模式、延迟扫描、dry-run、服务端定时任务）。修复 seed 为 0 时被随机种子回退覆盖、评分后整页重建且评分排序可能停在空页、切换范围时文件夹树不刷新、整理后资产重建节流未生效等问题。

`0.2.5` — 资产右键菜单新增「快速发布到 Civitai」：按已保存的标签/开关在后台直接发帖，不打开编辑窗口；结果用 toast 提示。同时支持只用 `CIVITAI_API_KEY` 环境变量

`0.2.4` — 修复 `setStatus` 参数类型错误：`dialogStatus()` 返回的是状态元素，旧代码却按弹窗对象读取 `.status`，导致点击“测试连接 / 发布”后第一行就抛 `TypeError`，请求根本没发出

`0.2.3` — 测试连接拆成“本机后端预检 + Civitai 请求”两段，各带硬超时；前后端版本号显示在窗口标题，前端文件名加版本后缀以绕开浏览器缓存

`0.2.2` — 测试连接改为流式读取 + 硬超时、系统代理失败自动直连；发布窗口新增「生成参数 / 提示词 / 工作流」三个元数据开关

`0.2.1` — 修复右键菜单“发布到 Civitai”被 MutationObserver 反复插入的问题

`0.2.0` — 资产视图右键发布到 Civitai（官方 MCP）；Model Name Extractor 不变

`0.1.0` — 首个节点 Model Name Extractor

---

## License

MIT

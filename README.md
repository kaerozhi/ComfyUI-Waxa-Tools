# ComfyUI Waxa Tools

一些自用的小节点。每个功能都太小，不值得单独开一个包，所以集中在 `Waxa Tools` 分类下。

## 功能

- **Model Name Extractor**：从 UNet 路径生成 `底模/日期/模型名` 保存前缀，直接接 SaveImage。
- **Civitai 发布**：在 ComfyUI 资产视图右键发图到 Civitai（官方 MCP），支持编辑窗口和「快速发布」。
- **PNG 元数据开关**：发布时可选择嵌入生成参数 / 提示词 / ComfyUI 工作流，默认参数开、提示词开、工作流关。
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
├── web/
│   ├── civitai_publish_v025.js # 资产视图右键菜单 + 发布窗口
│   └── civitai_v025.css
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

「测试连接」分两段：先用 5 秒检查本机后端（`/waxa/civitai/settings`），再给 Civitai 21 秒硬超时；界面上每秒显示“正在连接 Civitai… N 秒”，窗口标题会显示前后端版本号（当前 v0.2.5），任何一段卡住都会直接报出是哪一段。如果 Civitai 的 `whoami` 工具本身报 `user.getSelfStatus: Please use the public API instead`，窗口会显示黄色警告而不是“Key 无效”——那是 Civitai 侧接口下线，不代表 Key 有问题。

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
| 测试连接一直转圈 | 先看 5 秒预检的结果：“本机后端没有响应”= 扩展路由没加载，重启 ComfyUI；“版本不一致”= 前端缓存或后端旧代码。前端 JS 已改名为 `civitai_publish_v025.js`，正常刷新即可绕开旧缓存；F12 Console 里会有 `[waxa] ... v0.2.5` 日志 |
| 连接超时 / 提示系统代理失败 | 在「高级 → 代理」里填 `http://127.0.0.1:7890`，或填 `none` 强制直连。留空时的顺序是：系统代理 → 直连 |
| 测试显示“whoami 接口已下线” | Civitai 的 `whoami` 工具自身报错，不能据此判断 Key；直接点发布，权限问题会在发帖时返回 |
| 发帖成功但图不显示 | Civitai 正在扫描，等它处理完；处理前不会公开 |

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
python test_model_name.py                                      # 逻辑，33 条
python test_civitai_publish.py                                 # Civitai 解析/压缩/元数据，24 条
& "D:\AI\ComfyUI\venv\Scripts\python.exe" -X utf8 check_i18n.py  # i18n 闸门
```

`test_model_name.py` 当前 **33/33 通过**，覆盖机器上全部 47 个真实 UNet 模型中的代表样本：Krea2 的 `Moody*`/`Muse*`/`kreamania*` 家族、MinimaxH3 的 `fl2va`/`ref2va`/`hybrid`、QwenImage21 带点版本号、SeedVR2 的 3b/7b、双扩展名、空输入。

## 版本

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

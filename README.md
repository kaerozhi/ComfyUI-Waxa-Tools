# ComfyUI Waxa Tools

给 ComfyUI 补上「出图之后」的那一段：一个能翻全库、能打分打标签、能批量收拾、能一键发到 Civitai 或本机 [PicList](https://github.com/Kuingsmile/piclist) 图床的资产管理器，外加一个把模型名变成规范保存路径的小节点。

![资产管理器](docs/shots/02-grid.jpg)

## 设计初衷

ComfyUI 自带的资产面板只覆盖「本次会话」，排序字段有限，没有评分、没有标签筛选、没有生成时间排序，图和提示词之间的关系也只在灯箱里露一半。日常用起来最烦的三件事是：

- **找不到**：几万张图里想找上周用某个底模出的那张，只能靠翻；
- **理不清**：出图目录越堆越平，文件名全是 `ComfyUI_00001_`；
- **发不动**：想发到 Civitai，得手动开网页、复制提示词、重填标题标签；想把图插进博客，还得再往图床拖一遍。

所以这个包不做节点堆砌，只在三个方向上补工具：**能检索**（独立资产浏览器 + 侧车索引）、**能整理**（模板化归档）、**能输出**（Civitai 发布、PicList 上传、模型名规范化）。所有功能共用一个前提：ComfyUI 的资产系统要开着。

这些工具最终都收在同一个右键菜单里——下面这张图基本就是这个包的全部承诺：看原图、取提示词、把工作流送回 ComfyUI、发出去、或者干脆删掉。

![右键菜单](docs/shots/11-rightclick.png)

## 功能

### 1. 资产浏览器

一个独立页面 `http://127.0.0.1:8188/waxa/assets`，由 ComfyUI 自己的 aiohttp 直接提供，不加载前端单页应用——刷新只重载这一页，几百毫秒，可以当图库窗口单独放在一块屏上。

![工具栏与筛选](docs/shots/05-search-filter.png)

- **瀑布流**：按原始比例排版，行优先——第一行就是最新的一条；
- **检索**：搜索（文件名 / 标签）、排序（生成时间 / 入库时间 / 名称 / 大小 / 评分）、评分、范围（媒体 / 输出 / 输入 / 临时）、类型（图片 / 视频 / 音频）、筛选（元数据 / 工作流 / 提示词 / 时间段 / 标签）；
- **文件夹树**：按输出、输入、临时三个根懒加载，可切换是否包含子文件夹；
- **状态记忆**：筛选条件与页码写进本地存储，重新打开还是上次的位置；
- **窄屏**：窗口低于 1180px 时工具栏收成一行，排序与筛选合并进面板，刷新、整理、文件夹保持独立。

![窄屏工具栏](docs/shots/06-narrow-toolbar.png)

工作流和提示词不在 ComfyUI 的资产库里，首次按这两项筛选时会在后台建一次只读索引（PNG 文本块，不加载像素），之后按文件修改时间增量更新。

### 2. 灯箱与详情

![灯箱](docs/shots/03-lightbox.jpg)

点卡片在当前窗口放大，`←` / `→` 翻页。右侧面板分两段：**资产信息**（标题、描述、标签）在上，**生成数据**（底模、LoRA 及权重、提示词、Steps / CFG / Seed / Sampler / 尺寸）在下，每一项都能单独复制。

灯箱里可以直接按键操作：

| 键 | 作用 |
|---|---|
| `0`–`5` | 评分，`0` 清除 |
| `D` / `Del` / `Backspace` | 删除资产并把磁盘文件一起删掉（有确认） |
| `A` | 归档：只从资产管理器移除，文件保留 |
| `P` | 发布到 Civitai（设置里关掉则失效） |
| `U` | 上传到 PicList（设置里关掉则失效） |
| `E` | 编辑标题 / 描述 / 标签 |
| `←` `→` / `Esc` | 翻页 / 关闭 |

视频（MP4 / WebM）走同一套面板：ComfyUI 的 SaveVideo 会把提示词与工作流写进容器标签，灯箱读出来照常显示。

### 3. 选中与批量操作

![框选与批量条](docs/shots/04-selection-batch.jpg)

- **勾选**：卡片左上角勾选框，悬停出现；`Shift` 点选一段范围；
- **框选**：在网格上拖出选择框，规则同 Windows 资源管理器——直接拖重新选、`Shift` 追加、`Ctrl` 反选、`Alt` 重选；从卡片上起拖也行，移动超过 5px 才算框选；
- **批量**：评分（含清除）、追加标签、移除记录、连磁盘文件一起删。逐项计数失败，一张出错不影响其余。

### 4. 发布与上传（可选）

出口不是每个人都需要的，所以管理器右上角的 **⚙ 设置** 里各有一个开关；关掉之后菜单项、批量条里对应的按钮和快捷键会一起消失，不会只是灰着占地方。

**Civitai 发布**（默认开）

![Civitai 发布窗口](docs/shots/08-civitai-publish.png)

右键任意资产，或灯箱里按 `P`：

- **发布到 Civitai**：打开发布窗口，改标题 / 描述 / 标签、选元数据开关、测试连接；
- **快速发布**：不打开窗口，按保存的默认项在后台直接发帖，结果用 toast 提示。

标题、描述、标签会从资产信息里自动带过来，不用重填。三个元数据开关决定往 PNG 里写什么：

| 开关 | 默认 | 写入 |
|---|---|---|
| 生成参数 | 开 | A1111 `parameters` 块（Steps / Sampler / CFG / Seed / Size / Model…） |
| 提示词 | 开 | 同一块里的正向、负向提示词 |
| 工作流 | 关 | ComfyUI 的 `prompt` / `workflow`，打开才能把图拖回 ComfyUI |

增删只动 PNG 文本块，不重新编码像素。图片超过 10 MB 或不是 PNG 时按原图上传（自动转 JPEG），元数据不再写入。

需要 **Civitai API Key**（Full access，含 MediaWrite）。Token 和其他出口放在一起：在 ⚙ 设置里粘进去、点「验证 Token」，通过之后开关才能打开；发布窗口里只看得到当前用的是哪一把 Key，不再要求每次重填。Key 存在 `<ComfyUI>/user/default/comfyui-waxa-tools/civitai.json`，也可用环境变量 `CIVITAI_API_KEY`。

**PicList 上传**（默认关）

给本机 [PicList](https://piclist.cn) 图床用：写完博客要插图时，不必再手动拖一遍。

- 先在 PicList 的 **设置 → 高级设置** 里开启上传 API（默认 `127.0.0.1:36677`）；
- 在 ⚙ 设置里打开「PicList 上传」，地址留默认即可，远端访问才需要填上传密钥，图床 ID / 配置名可选（不填就用 PicList 当前默认目标）；开关会先测一次 `/heartbeat`，连不上就不打开；
- 右键资产、灯箱里按 `U`，或选中多张后点批量条上的「上传到 PicList」，链接会自动复制到剪贴板。

上传由 Python 侧代发：浏览器的跨域请求打不到 PicList，所以页面只传资产 ID，后端从库里取出真实路径，再一次性把文件列表交给 PicList——大图不会被读进内存，也不会被复制第二份。

配置存在 `<ComfyUI>/user/default/comfyui-waxa-tools/publish_targets.json`。以后还会有别的出口，同一个开关位置继续加。

### 5. 自动整理输出目录

![自动整理设置](docs/shots/09-organize.png)

按模板把输出目录里的图片 / 视频移进子目录，默认关闭，开启后由服务端每 5 分钟扫一次，不依赖浏览器开着。

模板变量：`<base model>`、`<date:yyyy-MM-dd>`、`<finetuned model name>`、`<title:optional>`、`<000x>`、`<seed>`、`<prompt:40>`。

默认模板与结果：

```
<base model>/<date:yyyy-MM-dd>/<finetuned model name>-<title:optional>-<000x>
Moss/2026-12-10/pornmasterMoss_v1-My Title-0001.png
```

- 只处理修改时间早于 2 分钟的文件，避免刚保存就被移走；
- 已经在目标目录、文件名符合模板的文件不会重复编号；
- 可设保护目录（整棵子树跳过），或只整理输出根目录；
- 支持 dry-run 预览「源 → 目标」，不写盘；
- 移动后增量重建资产索引，内容哈希不变，评分与标签不会丢。

### 6. Model Name Extractor

![节点接线](docs/shots/10-model-name.png)

从 UNet 路径直接生成一个完整的保存前缀，接在 SaveImage 的 `filename_prefix` 上就行，不需要拼接节点。

```
Krea2/pornmasterv31_Krea2_Turbo.safetensors   →  Krea2/2026-10-17/pornmasterv31
MinimaxH3/minimax_h3_fl2va_pruned_int8.safetensors →  MinimaxH3/2026-10-17/fl2va_pruned
QwenImage21/qwen_image_2.1_bf16.safetensors   →  QwenImage21/2026-10-17/base
```

规则：剥已知扩展名、剥尾部量化段（`int8` / `fp8` / `bf16` / `convrot`…）、剥与文件夹重复的前缀；`pruned`、`turbo`、版本号这类会改变模型身份的词故意保留。

`shorten=yes` 只留第一个词，`no` 保留全部。同一文件夹里有多个同前缀模型时（例如 Krea2 下的 7 个 `Moody*`）必须用 `no`，否则会塌成同一个名字。

## 安装

```bash
cd <ComfyUI>/custom_nodes
git clone https://github.com/kaerozhi/ComfyUI-Waxa-Tools.git comfyui-waxa-tools
```

重启 ComfyUI，节点出现在 `Waxa Tools` 分类下。没有额外 pip 依赖（发布用的是 ComfyUI 自带的 `aiohttp` 与 Pillow）。

资产浏览器需要开启资产系统：

```bat
python main.py ... --enable-assets
```

这一项是**硬依赖**，不是建议：`--enable-assets` 才会启用 ComfyUI 的 `/api/assets`、把磁盘文件登记成带 UUID 的资产。没开时首页、灯箱缩略图这些仍能看，但列表为空、评分和标签没有东西可挂，管理器会直接提示「资产系统未开启」。Model Name Extractor 节点不受影响，它可以单独用。

首次启动会在后台扫描 `output` / `input` / `models`，资产数从 0 逐步增加，不需要重启。

升级后请 `Ctrl+F5` 强制刷新一次，前端脚本按版本号命名，正常刷新即可绕开旧缓存。

发布报错、代理、端口排查和接口清单见 [docs/troubleshooting.md](docs/troubleshooting.md)。

## 版本

- **0.3.10** 删除资产后停在当前页，不再跳回第 1 页（整页被删空时才自动退到上一页）。
- **0.3.9** README 补上右键菜单全景图并挪进「设计初衷」，PicList 首次出现处链到项目主页；替换 Civitai 发布与自动整理截图。
- **0.3.8** Civitai Token 从发布窗口移到 ⚙ 设置，和 PicList 一样先验证再启用；发布窗口只显示当前 Key 状态，并提供「打开设置…」入口。
- **0.3.7** 新增「上传到 PicList」（右键 / `U` / 批量），发布与上传在 ⚙ 设置里各自开关；标题下的统计拆成整库数量，翻页条显示当前筛选总数；修掉弹窗底部多余的横向滚动条与样式表缓存。
- **0.3.5** 框选、主题色批量条、灯箱快捷键；资产信息（标题 / 描述 / 标签）移到生成数据之上，并自动带进 Civitai 发布。
- **0.3.4** 批量操作：评分、加标签、移除记录、连磁盘删除。
- **0.3.3** 资产管理器改为独立页面，刷新不再重载整个 ComfyUI；工作流可直接送进已打开的 ComfyUI 标签页。
- **0.3.2** 页签名称与图标、刷新保留位置、星标即时生效、删除可选择连文件一起删。
- **0.3.1** 顶栏按钮扁平化、筛选条件记忆、标签自动补全、视频卡片显示时长与分辨率。
- **0.3.0** 资产浏览器首个版本：瀑布流、灯箱生成数据、文件夹树、评分标签、侧车索引、自动整理。

<details>
<summary>更早的版本</summary>

`0.2.5` 快速发布到 Civitai（后台直接发帖）。`0.2.4` 修复测试连接的类型错误。`0.2.3` 测试连接拆成本机预检 + Civitai 请求两段。`0.2.2` 测试连接加硬超时，发布窗口增加三个元数据开关。`0.2.1` 修复右键菜单重复插入。`0.2.0` 资产视图右键发布到 Civitai。`0.1.0` 首个节点 Model Name Extractor。

</details>

## License

MIT

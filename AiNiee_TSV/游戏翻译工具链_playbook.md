# 游戏翻译工具链 Playbook（保留备用）

本文件总结本项目搭好的、**与具体游戏无关、可复用**的两条翻译流水线、本地模型后端、以及给新游戏的判断方法。东西都在 `D:\game_translate` 下，不随任何单个游戏卸载而丢失。

---

## 给一款新游戏：先判断走哪条路

1. **看文本存在哪**
   - 有**松散文本文件**（`.tsv/.csv/.json/.po/.txt/.xml` 等，常在 `StreamingAssets`、`Localization` 目录）→ 走 **流水线 A（AiNiee）**。
   - **Unity** 游戏、文本在二进制资源里、但用**标准文本组件**渲染 → 走 **流水线 B（XUAT 运行时翻译）**。
2. **Unity 选加载器**（关键）：看 `*_Data/Managed/mscorlib.dll` 的 .NET 版本
   - `v2.0.50727` = 老 Mono/.NET 3.5（如 Unity 5.3.x）→ **ReiPatcher**（BepInEx 运行时注入会崩，MonoScript 不兼容）。
   - `v4.0.30319` = .NET 4.x → **BepInEx 5**。
   - 判定脚本思路见 `_verify_*` 里读取 DLL 元数据版本字符串（找 `BSJB` 后的版本串）。
3. **翻不了的硬限制**（认清，别浪费时间）
   - 文字是**图片/纹理**（像素美术报纸、标题 logo 等）→ 任何工具都翻不了，除非手工重绘图片。
   - 文字用**自绘字体 / 逐字打字机系统**且每帧用原文重绘 → XUAT 能读取并翻译，但**显示不出来**（屏幕仍是英文）。**Lakeview Cabin Collection 就是此例，已退款。**

---

## 流水线 A：文件型游戏 → AiNiee（已加 TSV 支持）

- **AiNiee 源码（已改）**：`D:\game_translate\AiNiee-main\AiNiee-main`
  - 新增 `ModuleFolders/Domain/FileReader/TsvReader.py`、`ModuleFolders/Domain/FileOutputer/TsvWriter.py`
  - 注册三处：`CacheProject.py` 的 `ProjectType.TSV="Tsv"`、`FileReader.py` 的 `_BUILTIN_READERS`、`FileOutputer.py` 的 `_BUILTIN_WRITERS`
  - 键-值型 TSV：只翻第一个 TAB 之后的文本，键列/结构/占位符/`\n` 原样保留，输出 UTF-8 无 BOM。
- **Python 3.12 环境（依赖装好）**：`...\AiNiee-main\AiNiee-main\.venv312`
- **无头批量翻译脚本**：`D:\game_translate\AiNiee_TSV\_translate_all.py`
  - 真实 TsvReader 读 → 分批 TranslatorTask 翻（连本地模型）→ 真实 TsvWriter 写；轮次重试；**禁翻表保护占位符**（`exclusion_list_data` 正则 `\[[a-z][a-z0-9]*\]`、`</?[A-Za-z][^>]*>`）。
- **R.E.P.O. 成果**：HUD/Menu/Game.tsv 共 **603 行**已翻译并部署到游戏 `...\REPO_Data\StreamingAssets\Localizations\`（**译文备份**：`D:\game_translate\AiNiee_TSV\REPO_translated\`）。Steam「验证完整性」会删掉部署的松散文件，需要时从备份重拷。

---

## 流水线 B：Unity 游戏 → XUnity.AutoTranslator（运行时翻译）

- **安装包（已下好）**：`D:\game_translate\AiNiee_TSV\_xuat_dl\`
  - `BepInEx_win_x86_5.4.23.5.zip`（32 位 Mono 加载器）
  - `XUnity.AutoTranslator-BepInEx-5.6.1.zip`（新 Unity）
  - `XUnity.AutoTranslator-BepIn-5x-4.21.0.zip`（老 Unity，配 BepInEx）
  - `XUnity.AutoTranslator-ReiPatcher-4.21.0.zip`（老 Unity 首选；运行 `SetupReiPatcherAndAutoTranslator.exe` 安装，再用生成的「(Patch and Run)」快捷方式启动）
- **接本地模型的桥（核心、可复用）**：`D:\game_translate\AiNiee_TSV\xuat_llm_shim.py`
  - 把 XUAT 的 `CustomTranslate` 协议（GET `/translate?from=&to=&text=`）转成 Mac 的 OpenAI `/v1/chat/completions`；纯标准库，任意 Python 可跑：`python xuat_llm_shim.py 4404`。
  - 实测 8/8 UI 字符串正确翻译。
- **XUAT 配置要点**（`AutoTranslator/Config.ini` 或 `BepInEx/config/AutoTranslatorConfig.ini`）：
  - `[Service] Endpoint=CustomTranslate`、`Url=http://127.0.0.1:4404/translate`
  - `[General] Language=zh-Hans`、`FromLanguage=en`
  - `[Behaviour] OverrideFont=Microsoft YaHei`（让中文有字形）
  - 文本显示不出时可试 `TextGetterCompatibilityMode=True`、`IgnoreVirtualTextSetterCallingRules=True`（但打字机系统仍可能无效）。
- **坑**：`ReiPatcher.exe` 需要**真实控制台**（双击快捷方式 / 用 `explorer.exe` 启动），纯重定向/无头跑会在 `Console.GetBufferInfo()` 崩。

---

## Mac 本地模型后端

- 地址：`http://100.124.216.70:8000/v1`（经 Tailscale），Key `sk-local`（任意）。
- 可用模型：`gemma-4-26b-a4b-it-ultra-uncensored-heretic`、`qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive`、`gemma-4-26b-a4b-it` 等。
- **并发**：实测吞吐在并发 **8~12** 见顶（约 6–7×），再高只增延迟。AiNiee「并发任务数」建议设 **8**（最多 12）。
- 前提：翻译时 Mac 醒着、bridge 在跑（浏览器能打开 `/v1/models` 即通）。

---

## 资产清单（都在 `D:\game_translate`，保留）

| 路径 | 作用 |
|------|------|
| `AiNiee_TSV\xuat_llm_shim.py` | XUAT ↔ 本地模型 适配器（任何 Unity 游戏复用） |
| `AiNiee_TSV\_translate_all.py` / `_e2e_*.py` / `_verify_*.py` | AiNiee 无头翻译 & 验证脚本 |
| `AiNiee_TSV\_xuat_dl\` | BepInEx / XUAT 各版本安装包 |
| `AiNiee_TSV\REPO_translated\` | R.E.P.O. 译文备份（603 行） |
| `AiNiee_TSV\TsvReader.py` / `TsvWriter.py` | TSV 读写器源文件 |
| `AiNiee-main\AiNiee-main\` | 已加 TSV 支持的 AiNiee 源码 |
| `AiNiee-main\AiNiee-main\.venv312` | 装好全部依赖的 Python 3.12 环境 |

# Game Translate · 游戏本地化工具集

> 用**本地大模型**给游戏做中文本地化：为开源翻译器 **AiNiee** 增加原生**键-值型 TSV** 读写支持（适配文本在松散文件里的游戏），并提供一套 **XUnity.AutoTranslator** 运行时翻译流水线（适配标准文本的 Unity 游戏）。两条路线都接同一个 OpenAI 兼容的本地模型后端。

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)
![Engine](https://img.shields.io/badge/AiNiee-TSV%20support-brightgreen)
![Unity](https://img.shields.io/badge/Unity-XUAT%20%2B%20ReiPatcher-orange)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 概述

本项目是一套**游戏中文本地化工具集**，把**本地大模型**接入两条经过实战验证的翻译路线：

- **路线 A · 文件型游戏 → AiNiee（已加 TSV 支持）**
  给 AiNiee 增加了**原生键-值型 TSV 读写器**：自动识别 `.tsv`，**只翻第一个制表符之后的文本列**，键列、`[占位符]`、字面量 `\n`、整体结构原样保留，输出 **UTF-8 无 BOM**。已完整汉化 **R.E.P.O.**（`HUD/Menu/Game` 共 **603 行**，0 键错、0 占位符错）。

- **路线 B · Unity 游戏 → XUnity.AutoTranslator（运行时翻译）**
  对用标准文本组件渲染文字的 Unity 游戏，在运行时拦截文本并翻译；通过一个轻量适配器 `xuat_llm_shim.py` 把 XUAT 的 `CustomTranslate` 协议桥接到本地模型。

> 在动手翻译前，**先确认游戏是否已有官方中文**（看 Steam 商店页语言列表）。大量 3A 大作自带官方简中，直接切语言即可，无需任何工具。

---

## 系统要求

| 项目 | 要求 |
|------|------|
| 操作系统 | Windows 10 / 11 |
| Python | 3.12（从源码打包 AiNiee 用） |
| 翻译后端 | 任意 **OpenAI 兼容**接口（本地大模型 / 在线 API 均可） |
| 路线 B 额外 | BepInEx 5（新 Unity）或 ReiPatcher（老 Unity，.NET 3.5） |

---

## 快速开始

### 路线 A：文件型游戏（AiNiee + TSV）

1. **打补丁**：把 `AiNiee_TSV/TsvReader.py`、`TsvWriter.py` 拷入 AiNiee 源码对应目录，并在 3 处注册 `ProjectType.TSV`（详见 `AiNiee_TSV/SKILL_给AiNiee添加TSV支持.md`）。
2. **配后端**：AiNiee 接口设置选「自定义/OpenAI 兼容」，填本地模型地址与模型名。
3. **翻译**：把游戏的 `.tsv` 文本目录设为输入，开始翻译；译文结构与占位符自动保留。
4. （可选）`python Tools/pyinstall.py` 重新打包成 `AiNiee.exe`，TSV 支持会被自动收录。

### 路线 B：Unity 游戏（XUnity.AutoTranslator）

1. **选加载器**：查 `*_Data/Managed/mscorlib.dll` 的 .NET 版本——`v2.0.50727`（老 Mono，如 Unity 5.3.x）用 **ReiPatcher**；`v4.0.30319`（.NET 4.x）用 **BepInEx 5**。
2. **接本地模型**：运行 `python AiNiee_TSV/xuat_llm_shim.py 4404`，并在 XUAT 配置里设 `Endpoint=CustomTranslate`、`Url=http://127.0.0.1:4404/translate`，`Language=zh-Hans`、`FromLanguage=en`、`OverrideFont=Microsoft YaHei`。
3. **启动游戏**：文本在运行时按需翻译，并写入可编辑缓存。

完整步骤、踩坑与判断流程见 **`AiNiee_TSV/游戏翻译工具链_playbook.md`**。

---

## 文件结构

```
game_translate/
├─ README.md
├─ AiNiee_TSV/                         # 核心成果与工具
│  ├─ SKILL_给AiNiee添加TSV支持.md       # AiNiee TSV 支持：安装 + 打包说明
│  ├─ TsvReader.py                      # 键-值型 TSV 读取器（放进 AiNiee）
│  ├─ TsvWriter.py                      # 键-值型 TSV 写入器（UTF-8 无 BOM）
│  ├─ 游戏翻译工具链_playbook.md          # 完整工具链手册 + 新游戏判断流程
│  ├─ xuat_llm_shim.py                  # XUAT CustomTranslate -> 本地模型 适配器
│  ├─ _translate_all.py                 # AiNiee 无头批量翻译脚本
│  ├─ _e2e_translate.py / _e2e_placeholders.py  # 端到端翻译实测
│  ├─ _verify_*.py                      # TSV 读写 / 框架识别 / 真实文件 验证脚本
│  └─ REPO_translated/                  # R.E.P.O. 译文成果（Game/HUD/Menu.tsv）
└─ detect_game_engine.py                # 引擎检测小工具
```

> 仓库不含上游 AiNiee 源码、Python 虚拟环境、打包产物（`AiNiee.exe`/`dist`）等大体积文件——这些可由 AiNiee 源码 + 本仓库补丁自行构建。

---

## 配置

**AiNiee（路线 A）** — 接口用 OpenAI 兼容，源语言→目标语言设为 英→简中；线程数按后端并发能力设置（本地模型实测并发 8~12 见顶）。

**XUAT（路线 B）** — `AutoTranslator/Config.ini` 关键项：

| 配置项 | 值 | 说明 |
|--------|-----|------|
| `Endpoint` | `CustomTranslate` | 走本地模型适配器 |
| `Url` | `http://127.0.0.1:4404/translate` | 指向 `xuat_llm_shim.py` |
| `Language` / `FromLanguage` | `zh-Hans` / `en` | 目标 / 源语言 |
| `OverrideFont` | `Microsoft YaHei` | 让中文有字形 |

---

## 使用方式：怎么判断一款游戏走哪条路

| 文本存储形式 | 走哪条路 | 能否翻译 |
|---|---|---|
| 松散文本文件（tsv/csv/json/po…） | A：AiNiee | ✅ |
| Unity，标准文本组件渲染 | B：XUAT | ✅ |
| 文字是图片/纹理（像素美术报纸、标题 logo） | — | ❌ 任何工具都翻不了（除非手工重绘） |
| 自绘字体 / 逐字打字机系统、每帧用原文重绘 | — | ❌ 能读取翻译但显示不出 |
| 已有官方中文 | 直接切语言 | ✅ 无需工具 |

---

## 技术栈

Python 3.12 · [AiNiee](https://github.com/NEKOparapa/AiNiee)（TSV 扩展）· [XUnity.AutoTranslator](https://github.com/bbepis/XUnity.AutoTranslator) · [BepInEx](https://github.com/BepInEx/BepInEx) / ReiPatcher · OpenAI 兼容本地模型后端 · PyInstaller。

---

## 常见问题

| 问题 | 处理 |
|------|------|
| AiNiee 把占位符 `[xxx]` 也翻了 | 在禁翻表加正则 `\[[a-z][a-z0-9]*\]`（见 `_translate_all.py`） |
| 输出 TSV 带了 BOM | 本 TSV 写入器强制 UTF-8 无 BOM；勿用 CsvWriter |
| XUAT 在老 Unity 上崩溃 | 别用 BepInEx 运行时注入，改用 ReiPatcher 静态补丁 |
| 游戏里中文显示成方块 | 设 `OverrideFont=Microsoft YaHei` |
| 译文翻好了但屏幕仍是英文 | 游戏用自绘/打字机文本，运行时翻译无法覆盖（已知硬限制） |

---

## 致谢

- [AiNiee](https://github.com/NEKOparapa/AiNiee) —— 多格式 AI 翻译器，本项目在其基础上扩展了 TSV 支持。
- [XUnity.AutoTranslator](https://github.com/bbepis/XUnity.AutoTranslator) 与 [BepInEx](https://github.com/BepInEx/BepInEx) —— Unity 运行时翻译方案。

---

## License

本仓库新增的工具与补丁以 **MIT** 提供；上游 AiNiee、XUnity.AutoTranslator、BepInEx 等各自遵循其原始许可证。

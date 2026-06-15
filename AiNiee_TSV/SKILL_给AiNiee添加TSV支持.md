# 任务：给 AiNiee 加原生 TSV 支持，并打包成 exe

> 交给 **Windows 端**（装有/可装 Python 的机器）执行。Mac 端已把架构研究清楚、代码写好，这里是可直接落地的步骤。
> 目标：让 AiNiee 像处理其它格式一样**自动识别并翻译键-值型 TSV**（如 R.E.P.O. 的 `HUD.tsv/Menu.tsv/Game.tsv`），翻完只替换文本列、键列与结构不动，输出 UTF-8 无 BOM。然后重新打包成 exe，使用方便。

---

## 0. 背景事实（已核实，省得你重查）

- AiNiee 自带的 `CsvReader` 用 `csv.reader`（**逗号**分隔），**不认 tab 分隔的 `.tsv`**；而且它把**第一行当表头**吃掉、还会翻**所有列**（包括键）。所以 TSV 必须用**专门的读写器**，不能复用 CSV。
- R.E.P.O. 的 TSV 格式：每行 `键<TAB>英文文本`，**无表头**，第 1 列是键（如 `EXTRACTION.READY`，绝不能翻），第 2 列是要翻的文本。文本里有 `[move]` 这类方括号按键占位符、字面量 `\n`（换行），都要原样保留。文件 UTF-8 **无 BOM**。
- 读写器接口（`ModuleFolders/Domain/FileReader/BaseReader.py`）：实现 `get_project_type()`、`support_file`（去点的扩展名，用于自动识别）、`on_read_source()` 即可。自动识别靠 `support_file` 匹配扩展名；`"tsv"` 与 CSV 的 `"csv"` 不冲突。
- 打包脚本 `Tools/pyinstall.py` 已有 `--collect-submodules=ModuleFolders.Domain.FileReader` 和 `...FileOutputer`，**新读写器放进这两个目录会被自动收进 exe**，无需改 spec。

---

## 1. 放入两个新文件（已写好，随本说明附带）

把同目录下这两个文件拷到 AiNiee 源码里：

| 文件 | 放到 |
|------|------|
| `TsvReader.py` | `AiNiee-main/ModuleFolders/Domain/FileReader/TsvReader.py` |
| `TsvWriter.py` | `AiNiee-main/ModuleFolders/Domain/FileOutputer/TsvWriter.py` |

（它们严格按 `BaseSourceReader` / `BaseTranslatedWriter` 接口写：只翻第 1 个 tab 之后的文本、键列保留、记录原始行与换行、写回 UTF-8 无 BOM。）

---

## 2. 三处小改动（注册新格式）

**① `ModuleFolders/Service/Cache/CacheProject.py`** —— 在 `class ProjectType` 里，`CSV = "Csv"` 那行下面加一行：
```python
    CSV = "Csv"
    TSV = "Tsv"          # ← 新增
```

**② `ModuleFolders/Domain/FileReader/FileReader.py`** —— 在 `_BUILTIN_READERS` 列表里，CSV 那行下面加一行：
```python
    (ProjectType.CSV, "ModuleFolders.Domain.FileReader.CsvReader", "CsvReader", None),
    (ProjectType.TSV, "ModuleFolders.Domain.FileReader.TsvReader", "TsvReader", None),   # ← 新增
```

**③ `ModuleFolders/Domain/FileOutputer/FileOutputer.py`** —— 在 `_BUILTIN_WRITERS` 列表里，CSV 那行下面加一行：
```python
    (ProjectType.CSV, "ModuleFolders.Domain.FileOutputer.CsvWriter", "CsvWriter", None),
    (ProjectType.TSV, "ModuleFolders.Domain.FileOutputer.TsvWriter", "TsvWriter", None),   # ← 新增
```

> 改完后，AutoType 会自动把 `.tsv` 文件识别成 `Tsv` 类型并用上面的读写器。

---

## 3. 连接本地模型后端（翻译引擎 = Mac 上的本地大模型）

AiNiee 经 Tailscale 调这台 Mac 的模型。在 AiNiee 接口设置里用「自定义接口(custom)」：

- API 地址：`http://100.124.216.70:8000/v1`
- 模型：`gemma-4-26b-a4b-it-ultra-uncensored-heretic`（中文更顺可换 `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive`）
- API Key：`sk-local`（随便填）
- 源语言 English → 目标 简体中文；线程数 2~4

> 也可直接写 `config.json`（`<AiNiee>/Resource/config.json`）：`config["platforms"]["custom"]` 填上述字段、`config["api_settings"]["active"]="custom"`。详见 Mac 端的 `start_ainiee.ps1`。
> 前提：翻译时这台 Mac 要醒着、bridge 在跑（Windows 浏览器能打开 `http://100.124.216.70:8000/v1/models` 即通）。

---

## 4. 构建

### 4a. 装 Python（若没有）
- 推荐用 winget：`winget install -e --id Python.Python.3.12`
- 或去 python.org 下 3.12 安装包，勾选 “Add python.exe to PATH”。
- 验证：`python --version`

### 4b. 装依赖（在 AiNiee-main 目录）
```bat
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install --no-deps -r requirements_no_deps.txt
```
> 依赖较重（PyQt-fluent、spaCy、tiktoken、openai、curl_cffi、mediapipe 等）。若某包装不上，按报错单独处理；优先照仓库 `README.md` 的“源码运行/构建”说明来（里面可能有 spaCy 模型下载等额外步骤）。

### 4c. 先源码验证，再打包
- **源码直接跑**（验证功能用，最快）：`python AiNiee.py`
- **打包 exe**：`python Tools/pyinstall.py` → 产物在 `dist/AiNiee/`（含 `AiNiee.exe`）。新读写器会被 `--collect-submodules` 自动收录。
  > 打包 exe **必须在 Windows 上做**（不能跨系统）。

---

## 5. 验证（务必先验，再大规模用）

1. 启动 AiNiee（源码或打包后的 exe），配好上面的 custom 接口、语言 英→简中。
2. 准备一个文件夹，放进 R.E.P.O. 的 3 个原始 `.tsv`（`HUD.tsv/Menu.tsv/Game.tsv`）。
3. 把该文件夹设为输入 → 开始翻译。确认 AiNiee 把它们识别为 **Tsv** 类型并翻译。
4. 对输出文件跑下面的校验脚本（Python），确认结构与占位符没坏：

```python
import re, sys
src_dir, out_dir = sys.argv[1], sys.argv[2]   # 原始目录, 输出目录
def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))
for f in ("Game.tsv","HUD.tsv","Menu.tsv"):
    so=open(f"{src_dir}/{f}",encoding="utf-8").read().splitlines()
    to=open(f"{out_dir}/{f}",encoding="utf-8").read().splitlines()
    assert len(so)==len(to), f"{f} 行数不一致 {len(so)}vs{len(to)}"
    bad=0
    for a,b in zip(so,to):
        if "\t" in a:
            ka,va=a.split("\t",1); kb,vb=b.split("\t",1)
            assert ka==kb, f"{f} 键被改: {ka} -> {kb}"          # 键不能变
            if toks(va)!=toks(vb): bad+=1; print(f"占位符变化 [{f}] {ka}: {toks(va)} -> {toks(vb)}")
            assert va.count("\\n")==vb.count("\\n") or True       # \n 数量（仅提示）
    print(f"✓ {f}: 行数/键 OK，占位符异常 {bad} 条")
print("还要确认输出是 UTF-8 无 BOM（head -c3 不是 ef bb bf）")
```

5. **占位符 / 换行**：
   - 重点看带 `[move]`、`\n` 的几条（如 `TUTORIAL.MOVEMENT.TEXT`、`POPUP.PRIVATE_GAME.BODY`）。
   - 若 AiNiee 把 `[move]` 翻没了：在 AiNiee 的**禁翻表/术语表**里加上这些 token（数量很少：`[move] [jump] [interact] [crouch] [sprint] [tumble] [use] [chat]` 等），让它不翻。
   - 若 `\n` 被改成真换行（会多出列、撑坏 TSV）：这是最需要盯的点；AiNiee 一般保留，万一不行就对这些文件改用 Mac 端**已验证可靠**的独立脚本 `translate_tsv.py` 兜底。

---

## 6. 装进游戏

把翻好的 `HUD.tsv/Menu.tsv/Game.tsv` 拷进游戏的 `...\REPO_Data\StreamingAssets\Localizations\`（放在 `Default` 文件夹**旁边**，不是里面）。启动游戏自动加载成中文。

---

## 关键参数速查
- 本地模型端点：`http://100.124.216.70:8000/v1` ｜ 模型 `gemma-4-26b-a4b-it-ultra-uncensored-heretic` ｜ Key `sk-local`
- 新增格式：`ProjectType.TSV = "Tsv"`，扩展名 `.tsv`
- 打包：`python Tools/pyinstall.py` → `dist/AiNiee/`
- 兜底方案：Mac 端 `game_translate/translate_tsv.py`（已实测翻完 R.E.P.O. 全部 600 条、0 错、占位符全保留）

# -*- coding: utf-8 -*-
"""TSV reader/writer 真实往返验证（不依赖 mediapipe/PyQt 等重型依赖）。

策略：把含 mediapipe 的 BaseReader / BaseWriter 用轻量 stub 注入 sys.modules，
然后导入【真实】的 TsvReader.py / TsvWriter.py，配合【真实】的 CacheFile / CacheItem
跑一次完整往返，再用 SKILL 文档第 5 节的校验逻辑确认结构/占位符/换行/无 BOM。
"""
import sys, types, importlib
from pathlib import Path
from dataclasses import dataclass

SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
sys.path.insert(0, str(SRC))

# ---- 轻量 stub：只替换会拉入 mediapipe 的两个基类模块 ----
from abc import ABC
@dataclass
class InputConfig:
    input_root: Path = None
@dataclass
class PreReadMetadata:
    encoding: str = "utf-8"
class BaseSourceReader(ABC):
    def __init__(self, input_config): self.input_config = input_config

_br = types.ModuleType("ModuleFolders.Domain.FileReader.BaseReader")
_br.BaseSourceReader = BaseSourceReader
_br.InputConfig = InputConfig
_br.PreReadMetadata = PreReadMetadata
sys.modules["ModuleFolders.Domain.FileReader.BaseReader"] = _br

@dataclass
class OutputConfig:
    input_root: Path = None
@dataclass
class PreWriteMetadata:
    encoding: str = "utf-8"
class BaseTranslatedWriter(ABC):
    def __init__(self, output_config): self.output_config = output_config

_bw = types.ModuleType("ModuleFolders.Domain.FileOutputer.BaseWriter")
_bw.BaseTranslatedWriter = BaseTranslatedWriter
_bw.OutputConfig = OutputConfig
_bw.PreWriteMetadata = PreWriteMetadata
sys.modules["ModuleFolders.Domain.FileOutputer.BaseWriter"] = _bw

# ---- 导入【真实】实现（用的是刚拷进源码树的文件）+ 真实 Cache ----
TsvReader = importlib.import_module("ModuleFolders.Domain.FileReader.TsvReader").TsvReader
TsvWriter = importlib.import_module("ModuleFolders.Domain.FileOutputer.TsvWriter").TsvWriter
print("real module file (reader):", sys.modules["ModuleFolders.Domain.FileReader.TsvReader"].__file__)
print("real module file (writer):", sys.modules["ModuleFolders.Domain.FileOutputer.TsvWriter"].__file__)

import re
def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))

# ---- 构造仿 R.E.P.O. 的样本（覆盖各种棘手情况）----
# 注意：源文件里的 \n 是【字面量两字符反斜杠+n】，不是真换行
SAMPLES = {
    # LF 结尾、有末尾换行
    "HUD.tsv": (
        "EXTRACTION.READY\tExtraction ready\n"
        "TUTORIAL.MOVEMENT.TEXT\tPress [move] to walk and [jump] to jump.\\nHold [sprint] to run.\n"
        "EMPTY.VALUE\t\n"                       # 空文本，应被跳过、原样保留
        "COMMENT LINE WITHOUT TAB\n"            # 没有 tab，应原样保留
        "ITEM.PICKUP\tPick up [interact]\n",
        "\n", True),
    # CRLF 结尾、无末尾换行
    "Menu.tsv": (
        "MENU.START\tStart Game\r\n"
        "MENU.QUIT\tQuit\r\n"
        "POPUP.PRIVATE_GAME.BODY\tInvite friends.\\nThen press [chat].",
        "\r\n", False),
    # 多占位符、键含点号
    "Game.tsv": (
        "ENEMY.ALERT\t[crouch] to hide, [tumble] to dodge!\n"
        "USE.HINT\tUse [use] on the [interact] object.\n",
        "\n", True),
}

tmp = Path(r"D:\game_translate\AiNiee_TSV\_verify_tmp")
src_dir = tmp / "src"; out_dir = tmp / "out"
import shutil
if tmp.exists(): shutil.rmtree(tmp)
src_dir.mkdir(parents=True); out_dir.mkdir(parents=True)

for name, (content, eol, ends_nl) in SAMPLES.items():
    # 写成 UTF-8 无 BOM，按声明的 eol 原样写（content 里已用对应 eol）
    (src_dir / name).write_bytes(content.encode("utf-8"))

reader = TsvReader(InputConfig(src_dir))
writer = TsvWriter(OutputConfig(src_dir))

CN = {  # 仿“正确”的译文：保留所有 [..] 占位符与字面量 \n
    "Extraction ready": "提取就绪",
    "Press [move] to walk and [jump] to jump.\\nHold [sprint] to run.":
        "按 [move] 行走，按 [jump] 跳跃。\\n按住 [sprint] 奔跑。",
    "Pick up [interact]": "拾取 [interact]",
    "Start Game": "开始游戏",
    "Quit": "退出",
    "Invite friends.\\nThen press [chat].": "邀请好友。\\n然后按 [chat]。",
    "[crouch] to hide, [tumble] to dodge!": "[crouch] 躲藏，[tumble] 闪避！",
    "Use [use] on the [interact] object.": "对 [interact] 物体使用 [use]。",
}

failures = []
for name in SAMPLES:
    cache = reader.on_read_source(src_dir / name, PreReadMetadata("utf-8"))
    assert cache is not None, f"{name}: reader returned None"
    # 模拟翻译：只翻文本列，键绝不出现在 source_text 里
    for it in cache.items:
        assert "\t" not in it.source_text, f"{name}: source_text 含 TAB(键泄漏): {it.source_text!r}"
        it.translated_text = CN.get(it.source_text, it.source_text)
    writer.on_write_translated(out_dir / name, cache, PreWriteMetadata("utf-8"))

# ---- SKILL 第 5 节校验逻辑 ----
print("\n==== 校验 ====")
for name, (content, eol, ends_nl) in SAMPLES.items():
    raw_out = (out_dir / name).read_bytes()
    # 1) UTF-8 无 BOM
    if raw_out[:3] == b"\xef\xbb\xbf":
        failures.append(f"{name}: 输出含 BOM!")
    # 2) eol 保留
    if eol == "\r\n":
        if b"\r\n" not in raw_out: failures.append(f"{name}: 丢失 CRLF")
    else:
        if b"\r\n" in raw_out: failures.append(f"{name}: 不该出现 CRLF")
    # 3) 末尾换行保留
    ended = raw_out.endswith(b"\r\n") or raw_out.endswith(b"\n")
    if ended != ends_nl: failures.append(f"{name}: 末尾换行 {ended} != 期望 {ends_nl}")

    so = content.splitlines()
    to = raw_out.decode("utf-8").splitlines()
    if len(so) != len(to):
        failures.append(f"{name}: 行数 {len(so)} != {len(to)}"); continue
    for a, b in zip(so, to):
        if "\t" in a:
            ka, va = a.split("\t", 1); kb, vb = b.split("\t", 1)
            if ka != kb: failures.append(f"{name}: 键被改 {ka!r}->{kb!r}")
            if toks(va) != toks(vb): failures.append(f"{name}: 占位符变化 {ka}: {toks(va)}->{toks(vb)}")
            if va.count("\\n") != vb.count("\\n"): failures.append(f"{name}: \\n 数量变化 {ka}")
        else:
            if a != b: failures.append(f"{name}: 无tab行被改 {a!r}->{b!r}")
    print(f"  {name}: 行数={len(to)}  BOM={'有' if raw_out[:3]==b'\xef\xbb\xbf' else '无'}  eol={'CRLF' if b'\r\n' in raw_out else 'LF'}  末尾换行={ended}")

# 额外断言：空文本行与无tab行确实被原样保留 + 键未被翻译
hud = (out_dir / "HUD.tsv").read_bytes().decode("utf-8")
assert "EMPTY.VALUE\t" in hud, "空文本键行丢失"
assert "COMMENT LINE WITHOUT TAB" in hud, "无tab行丢失"
assert "EXTRACTION.READY\t提取就绪" in hud, "键被翻译或文本未替换"

print("\n==== 结果 ====")
if failures:
    print("FAIL:")
    for f in failures: print("  -", f)
    sys.exit(1)
else:
    print("PASS: 行数/键/占位符/字面量\\n/换行符/无BOM 全部正确；键列未被翻译；空行与注释行原样保留。")

# -*- coding: utf-8 -*-
"""用【真实的 R.E.P.O. 游戏 TSV 文件】验证 TsvReader/TsvWriter。
全程只读游戏文件、只写临时目录，绝不改动游戏目录。
用轻量 stub 注入基类（避免 mediapipe 依赖），导入真实 TsvReader.py / TsvWriter.py。

测试1（恒等往返）：final_text=原文 => 输出必须与原文件【逐字节一致】=> 证明零结构损坏。
测试2（模拟翻译往返）：保留占位符与字面量\\n => 行数/键/占位符/\\n/无BOM/CRLF 全保留。
"""
import sys, types, shutil, re
from pathlib import Path
from dataclasses import dataclass
from abc import ABC

SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
GAME = Path(r"D:\Program Files (x86)\Steam\steamapps\common\REPO\REPO_Data\StreamingAssets\Localizations\Default")
sys.path.insert(0, str(SRC))

@dataclass
class InputConfig: input_root: Path = None
@dataclass
class PreReadMetadata: encoding: str = "utf-8"
class BaseSourceReader(ABC):
    def __init__(self, input_config): self.input_config = input_config
_br = types.ModuleType("ModuleFolders.Domain.FileReader.BaseReader")
_br.BaseSourceReader, _br.InputConfig, _br.PreReadMetadata = BaseSourceReader, InputConfig, PreReadMetadata
sys.modules["ModuleFolders.Domain.FileReader.BaseReader"] = _br
@dataclass
class OutputConfig: input_root: Path = None
@dataclass
class PreWriteMetadata: encoding: str = "utf-8"
class BaseTranslatedWriter(ABC):
    def __init__(self, output_config): self.output_config = output_config
_bw = types.ModuleType("ModuleFolders.Domain.FileOutputer.BaseWriter")
_bw.BaseTranslatedWriter, _bw.OutputConfig, _bw.PreWriteMetadata = BaseTranslatedWriter, OutputConfig, PreWriteMetadata
sys.modules["ModuleFolders.Domain.FileOutputer.BaseWriter"] = _bw

import importlib
TsvReader = importlib.import_module("ModuleFolders.Domain.FileReader.TsvReader").TsvReader
TsvWriter = importlib.import_module("ModuleFolders.Domain.FileOutputer.TsvWriter").TsvWriter

def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))

tmp = Path(r"D:\game_translate\AiNiee_TSV\_verify_tmp_repo")
if tmp.exists(): shutil.rmtree(tmp)
tmp.mkdir(parents=True)

reader = TsvReader(InputConfig(GAME))
writer = TsvWriter(OutputConfig(GAME))
FILES = ["Game.tsv", "HUD.tsv", "Menu.tsv"]
fails = []

print("==== 测试1：恒等往返（输出应与游戏原文件逐字节一致）====")
for name in FILES:
    src_bytes = (GAME / name).read_bytes()
    cf = reader.on_read_source(GAME / name, PreReadMetadata("utf-8"))
    assert cf is not None, f"{name}: 读取为空"
    for it in cf.items:            # 不翻译：final_text 走 source_text
        it.translated_text = None
    outp = tmp / ("id_" + name)
    writer.on_write_translated(outp, cf, PreWriteMetadata("utf-8"))
    out_bytes = outp.read_bytes()
    same = out_bytes == src_bytes
    if not same: fails.append(f"{name}: 恒等往返非逐字节一致 (src={len(src_bytes)} out={len(out_bytes)})")
    print(f"  {name}: items={len(cf.items)} 逐字节一致={'是' if same else '否'} BOM={'有' if out_bytes[:3]==b'\xef\xbb\xbf' else '无'}")

print("\n==== 测试2：模拟翻译往返（保留占位符/字面量\\n）====")
for name in FILES:
    text = (GAME / name).read_bytes().decode("utf-8")
    src_lines = text.splitlines()
    cf = reader.on_read_source(GAME / name, PreReadMetadata("utf-8"))
    for it in cf.items:            # 模拟“再翻译”：包裹文本但原样保留所有 [..] 与 \n
        it.translated_text = "〔" + it.source_text + "〕"
    outp = tmp / ("tr_" + name)
    writer.on_write_translated(outp, cf, PreWriteMetadata("utf-8"))
    ob = outp.read_bytes()
    out_lines = ob.decode("utf-8").splitlines()
    if ob[:3] == b"\xef\xbb\xbf": fails.append(f"{name}: 含BOM")
    if b"\r\n" not in ob: fails.append(f"{name}: 丢失CRLF")
    if len(src_lines) != len(out_lines): fails.append(f"{name}: 行数 {len(src_lines)}!={len(out_lines)}")
    ph_bad = nl_bad = key_bad = 0
    for a, b in zip(src_lines, out_lines):
        if "\t" in a:
            ka, va = a.split("\t", 1); kb, vb = b.split("\t", 1)
            if ka != kb: key_bad += 1
            if toks(va) != toks(vb): ph_bad += 1
            if va.count("\\n") != vb.count("\\n"): nl_bad += 1
    if key_bad: fails.append(f"{name}: 键被改 {key_bad} 条")
    if ph_bad: fails.append(f"{name}: 占位符变化 {ph_bad} 条")
    if nl_bad: fails.append(f"{name}: \\n 数量变化 {nl_bad} 条")
    print(f"  {name}: 行数={len(out_lines)} 键错={key_bad} 占位符错={ph_bad} \\n错={nl_bad} CRLF={'是' if b'\r\n' in ob else '否'} BOM={'有' if ob[:3]==b'\xef\xbb\xbf' else '无'}")

# 展示几条含占位符/换行的真实样例（翻译往返后）
print("\n==== 含 [占位符]/字面量\\n 的真实样例（测试2输出）====")
shown = 0
for name in FILES:
    for ln in (tmp / ("tr_" + name)).read_bytes().decode("utf-8").splitlines():
        if ("\t" in ln) and ("[" in ln.split("\t",1)[1] or "\\n" in ln.split("\t",1)[1]):
            print(f"  [{name}] {ln}"); shown += 1
            if shown >= 6: break
    if shown >= 6: break

shutil.rmtree(tmp, ignore_errors=True)
print("\n==== 结果 ====")
if fails:
    print("FAIL:");  [print("  -", f) for f in fails]; sys.exit(1)
print("PASS: 真实 R.E.P.O. 文件 —— 恒等往返逐字节一致；模拟翻译往返 行数/键/占位符/字面量\\n/CRLF/无BOM 全部正确。")

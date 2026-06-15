# -*- coding: utf-8 -*-
"""用【真实框架】（已安装全部依赖的 3.12 venv）验证 TSV 支持。

覆盖 AiNiee 真实运行路径：
  1) FileReader/FileOutputer 是否把 "Tsv" 注册进分发表；
  2) 真实 AutoTypeReader 初始化（含 verify_reader_factories 歧义检验，全部真实 reader）；
  3) 真实 AutoType 是否把 .tsv 识别为 "Tsv"、.csv 仍为 "Csv"；
  4) 真实 TsvReader.on_read_source / TsvWriter.on_write_translated 往返（UTF-8 无 BOM）。
不触发 mediapipe 语言检测(post_read_source)与远程模型，故不依赖 Mac 后端。
"""
import sys, tempfile, shutil, traceback
from pathlib import Path

SRC = r"D:\game_translate\AiNiee-main\AiNiee-main"
sys.path.insert(0, SRC)

results = []
def check(name, fn):
    try:
        fn(); results.append((name, True, "")); print(f"[PASS] {name}")
    except Exception as e:
        results.append((name, False, repr(e))); print(f"[FAIL] {name}: {e}")
        traceback.print_exc()

from ModuleFolders.Service.Cache.CacheProject import ProjectType
from ModuleFolders.Domain.FileReader.FileReader import FileReader
from ModuleFolders.Domain.FileOutputer.FileOutputer import FileOutputer

d = Path(tempfile.mkdtemp(prefix="tsv_real_"))
(d / "HUD.tsv").write_bytes(
    ("EXTRACTION.READY\tExtraction ready\n"
     "TUTORIAL.MOVEMENT.TEXT\tPress [move] to walk.\\nHold [sprint] to run.\n"
     "EMPTY.VALUE\t\n"
     "COMMENT WITHOUT TAB\n"
     "ITEM.PICKUP\tPick up [interact]\n").encode("utf-8"))
(d / "note.csv").write_bytes("col1,col2\nhello,world\n".encode("utf-8"))

fr = FileReader()
fo = FileOutputer()

def t1():
    assert ProjectType.TSV == "Tsv", ProjectType.TSV
    assert "Tsv" in fr.reader_factory_dict, "Tsv 未注册到 FileReader"
    assert "Tsv" in fo.writer_factory_dict, "Tsv 未注册到 FileOutputer"
    types = fr.get_support_project_types()
    assert "Tsv" in types, types
    print("   支持的项目类型:", types)
check("注册: ProjectType.TSV + FileReader/FileOutputer 分发表", t1)

auto_holder = {}
def t2():
    # 解析 AutoType 工厂 -> 触发 _build_auto_type_init_kwargs -> 真实 verify_reader_factories
    entry = fr.reader_factory_dict[ProjectType.AUTO_TYPE]
    factory = entry.resolve_factory()  # 若有歧义会在此抛 ValueError
    params = fr._get_reader_init_params(ProjectType.AUTO_TYPE, str(d))
    auto = factory(**params)           # 实例化所有真实 reader
    auto_holder["auto"] = auto
    print("   AutoType 已初始化，verify_reader_factories 未报歧义")
check("AutoType 初始化 + 歧义检验(真实全部 reader)", t2)

def t3():
    auto = auto_holder["auto"]
    pt_tsv = auto.get_file_project_type(d / "HUD.tsv")
    pt_csv = auto.get_file_project_type(d / "note.csv")
    print(f"   .tsv -> {pt_tsv} | .csv -> {pt_csv}")
    assert pt_tsv == "Tsv", f".tsv 被识别为 {pt_tsv}"
    assert pt_csv == "Csv", f".csv 被识别为 {pt_csv}"
check("AutoType 识别 .tsv=Tsv 且 .csv=Csv", t3)

def t4():
    from ModuleFolders.Domain.FileReader.TsvReader import TsvReader
    from ModuleFolders.Domain.FileReader.BaseReader import InputConfig, PreReadMetadata
    from ModuleFolders.Domain.FileOutputer.TsvWriter import TsvWriter
    from ModuleFolders.Domain.FileOutputer.BaseWriter import OutputConfig, PreWriteMetadata
    r = TsvReader(InputConfig(d))
    cf = r.on_read_source(d / "HUD.tsv", PreReadMetadata("utf-8"))
    assert cf is not None and cf.items, "读取无内容"
    src = [(it.get_extra("line"), it.source_text) for it in cf.items]
    print("   读到条目(行号,原文):", src)
    # 只应读到有文本的 3 条；键不在 source_text 内
    assert len(cf.items) == 3, f"应 3 条，实际 {len(cf.items)}"
    for it in cf.items:
        assert "\t" not in it.source_text
        it.translated_text = "【译】" + it.source_text
    w = TsvWriter(OutputConfig(d))
    outp = d / "HUD_translated.tsv"
    w.on_write_translated(outp, cf, PreWriteMetadata("utf-8"))
    raw = outp.read_bytes()
    assert raw[:3] != b"\xef\xbb\xbf", "输出含 BOM"
    text = raw.decode("utf-8")
    lines = text.splitlines()
    assert len(lines) == 5, f"行数应 5，实际 {len(lines)}"
    assert lines[0] == "EXTRACTION.READY\t【译】Extraction ready"
    assert lines[2] == "EMPTY.VALUE\t"            # 空值行原样
    assert lines[3] == "COMMENT WITHOUT TAB"      # 无 tab 行原样
    assert "[move]" in lines[1] and "[sprint]" in lines[1] and "\\n" in lines[1]
    print("   输出(无 BOM):\n" + "\n".join("     " + l for l in lines))
check("真实 TsvReader/TsvWriter 往返 + 无 BOM + 结构保留", t4)

shutil.rmtree(d, ignore_errors=True)

print("\n==== 汇总 ====")
ok = sum(1 for _, p, _ in results if p)
for n, p, m in results:
    print(f"  {'PASS' if p else 'FAIL'}  {n}" + (f"  -> {m}" if not p else ""))
print(f"{ok}/{len(results)} 通过")
sys.exit(0 if ok == len(results) else 1)

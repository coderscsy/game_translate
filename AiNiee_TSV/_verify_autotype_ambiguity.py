# -*- coding: utf-8 -*-
"""验证：把真实 TsvReader 加入后，AutoType 的歧义检验不会报错。

复刻 AutoTypeReader.get_infer_method_id / verify_reader_factories 的【原样逻辑】，
作用于【真实】的 CsvReader/TsvReader/TxtReader 等类（用轻量 stub 让基类可导入）。
若 Csv 与 Tsv 的 infer-id 不同 => 无歧义 => AutoType 能区分 .csv 与 .tsv。
"""
import sys, types, importlib
from pathlib import Path
from dataclasses import dataclass
from abc import ABC
from collections import Counter, defaultdict

SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
sys.path.insert(0, str(SRC))

# 轻量基类 stub：提供与真实框架同源的 can_read* 方法，使所有子类“继承同一份”，
# 这样 infer-id 里这些方法的 id() 在各子类间相同（与真实框架一致），
# 唯一的区分项就只剩 support_file 的字节码/常量——正是框架设计的判别依据。
@dataclass
class InputConfig:
    input_root: Path = None
class BaseSourceReader(ABC):
    def __init__(self, input_config=None): self.input_config = input_config
    def can_read(self, file_path, fast=True): return True
    def can_read_by_extension(self, file_path): return True
    def can_read_by_content(self, file_path): return True
_br = types.ModuleType("ModuleFolders.Domain.FileReader.BaseReader")
_br.BaseSourceReader = BaseSourceReader
_br.InputConfig = InputConfig
_br.PreReadMetadata = type("PreReadMetadata", (), {})
sys.modules["ModuleFolders.Domain.FileReader.BaseReader"] = _br

# 真实 reader 类
Csv = importlib.import_module("ModuleFolders.Domain.FileReader.CsvReader").CsvReader
Tsv = importlib.import_module("ModuleFolders.Domain.FileReader.TsvReader").TsvReader

# === 原样复刻 AutoTypeReader.get_infer_method_id ===
def get_infer_method_id(rc):
    return (
        id(rc.can_read),
        rc.support_file.fget.__code__.co_code,
        rc.support_file.fget.__code__.co_consts,
        id(rc.can_read_by_extension),
        id(rc.can_read_by_content),
    )

# === 原样复刻 verify_reader_factories 的核心 ===
classes = [Csv, Tsv]
ids = [get_infer_method_id(c) for c in classes]
cnts = Counter(ids)
ambiguous = defaultdict(list)
for c, i in zip(classes, ids):
    if cnts[i] > 1:
        ambiguous[i].append(c.__name__)

print("CsvReader.support_file ->", Csv.support_file.fget(None))
print("TsvReader.support_file ->", Tsv.support_file.fget(None))
print("Csv co_consts:", Csv.support_file.fget.__code__.co_consts)
print("Tsv co_consts:", Tsv.support_file.fget.__code__.co_consts)
print("infer-id 相同?", ids[0] == ids[1])
print("Csv/Tsv 是否覆盖 can_read* (应为 False=继承同源):",
      "can_read" in Csv.__dict__ or "can_read" in Tsv.__dict__)

if ambiguous:
    print("\nFAIL: 存在歧义:", dict(ambiguous)); sys.exit(1)
elif ids[0] == ids[1]:
    print("\nFAIL: Csv 与 Tsv 的 infer-id 相同（会被判为歧义）"); sys.exit(1)
else:
    print("\nPASS: Csv 与 Tsv infer-id 不同 => verify_reader_factories 不会报错 => AutoType 可区分 .csv 与 .tsv")

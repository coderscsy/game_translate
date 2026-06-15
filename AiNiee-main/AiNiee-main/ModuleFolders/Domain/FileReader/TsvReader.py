from pathlib import Path

from ModuleFolders.Service.Cache.CacheFile import CacheFile
from ModuleFolders.Service.Cache.CacheItem import CacheItem, TranslationStatus
from ModuleFolders.Domain.FileReader.BaseReader import (
    BaseSourceReader,
    InputConfig,
    PreReadMetadata,
)


class TsvReader(BaseSourceReader):
    """键-值型本地化 TSV 读取器（如 R.E.P.O. 的 HUD.tsv / Menu.tsv / Game.tsv）。

    格式：每行  键<TAB>文本   ，无表头。
    规则：第 1 列是键(ID)，原样保留、绝不翻译；只翻第一个 TAB 之后的文本。
    与内置 CsvReader 的区别：① tab 分隔（不是逗号）② 没有表头（CsvReader 会把第一行当表头吃掉）
    ③ 只翻文本列、不翻键列（CsvReader 会把所有单元格都翻，包括键）。
    """

    def __init__(self, input_config: InputConfig):
        super().__init__(input_config)

    @classmethod
    def get_project_type(cls):
        return "Tsv"

    @property
    def support_file(self):
        return "tsv"

    def on_read_source(self, file_path: Path, pre_read_metadata: PreReadMetadata) -> CacheFile:
        encoding = pre_read_metadata.encoding or "utf-8"
        try:
            raw = file_path.read_bytes()
        except Exception as e:
            print(f"Error reading TSV {file_path}: {e}")
            return None

        eol = "\r\n" if b"\r\n" in raw else "\n"          # 记下原始换行，写回时还原
        text = raw.decode(encoding, errors="replace")
        ends_nl = text.endswith(("\n", "\r"))             # 文件末尾是否有换行
        lines = text.splitlines()                          # 去掉行尾换行符，按行切

        items = []
        for idx, ln in enumerate(lines):
            if "\t" in ln:
                _key, value = ln.split("\t", 1)            # 只在第一个 tab 处切：键 | 文本
                if value.strip():                          # 跳过空文本
                    items.append(CacheItem(
                        source_text=value,
                        translation_status=TranslationStatus.UNTRANSLATED,
                        extra={"line": idx},               # 记住这条对应原文件第几行
                    ))

        if not items:
            return None

        # 把原始行/换行存进 CacheFile，写回时据此精确重建（保留键、空行、注释行等）
        return CacheFile(items=items, extra={"lines": lines, "eol": eol, "ends_nl": ends_nl})

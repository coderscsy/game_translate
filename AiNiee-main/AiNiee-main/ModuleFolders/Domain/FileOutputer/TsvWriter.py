from pathlib import Path

from ModuleFolders.Service.Cache.CacheFile import CacheFile
from ModuleFolders.Domain.FileOutputer.BaseWriter import (
    BaseTranslatedWriter,
    OutputConfig,
    PreWriteMetadata,
)


class TsvWriter(BaseTranslatedWriter):
    """键-值型本地化 TSV 写入器：用译文替换文本列，键列与整体结构原样保留。
    强制 UTF-8 无 BOM（游戏的 TSV 解析器不接受 BOM；不要用 CsvWriter 的 utf-8-sig）。
    """

    def __init__(self, output_config: OutputConfig):
        super().__init__(output_config)

    @classmethod
    def get_project_type(cls):
        return "Tsv"

    def on_write_translated(
        self, translation_file_path: Path, cache_file: CacheFile,
        pre_write_metadata: PreWriteMetadata,
        source_file_path: Path = None,
    ):
        lines = list(cache_file.get_extra("lines") or [])
        eol = cache_file.get_extra("eol") or "\n"
        ends_nl = cache_file.get_extra("ends_nl")
        if not lines:
            print(f"Error: original lines not found in cache for {translation_file_path.name}")
            return

        # 原文件行号 -> 译文（final_text = 润色后 > 翻译后 > 原文，永不为 None）
        repl = {item.get_extra("line"): item.final_text for item in cache_file.items}

        out = []
        for idx, ln in enumerate(lines):
            if idx in repl and "\t" in ln:
                key = ln.split("\t", 1)[0]                 # 键原样保留
                out.append(key + "\t" + repl[idx])         # 文本换成译文
            else:
                out.append(ln)                             # 没翻译的行（键无值/空行）原样保留

        data = eol.join(out) + (eol if ends_nl else "")
        try:
            # 关键：UTF-8 无 BOM + 不自动转换换行（已手动用原始 eol 拼接）
            with open(translation_file_path, "w", encoding="utf-8", newline="") as f:
                f.write(data)
        except Exception as e:
            print(f"Error writing translated TSV: {e}")

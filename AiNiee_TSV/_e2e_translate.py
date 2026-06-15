# -*- coding: utf-8 -*-
"""真实端到端：用 AiNiee 的真实引擎 + 在线本地模型后端，翻译真实的 R.E.P.O. Game.tsv。
读=真实 TsvReader，翻译=真实 TranslatorTask（含占位符保护 text_processor.replace_all），
写=真实 TsvWriter。复用用户已配置好的 config.json（custom 后端 + 保留占位符的提示词）。
只写临时目录，绝不碰游戏目录。
"""
import sys, json, shutil, re
from pathlib import Path

SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
PKG_CFG = Path(r"D:\game_translate\AiNiee\Resource\config.json")
GAME = Path(r"D:\Program Files (x86)\Steam\steamapps\common\REPO\REPO_Data\StreamingAssets\Localizations\Default")
sys.path.insert(0, str(SRC))

tmp = Path(r"D:\game_translate\AiNiee_TSV\_e2e_tmp")
in_dir = tmp / "in"; out_dir = tmp / "out"
if tmp.exists(): shutil.rmtree(tmp)
in_dir.mkdir(parents=True); out_dir.mkdir(parents=True)
shutil.copy2(GAME / "Game.tsv", in_dir / "Game.tsv")   # 14 行，最小文件

# ---- 1) 写 config.json 到源码 config_path（复用用户 custom 平台 + 提示词）----
from ModuleFolders.Config.FilePathConfig import config_path
cfg_path = Path(config_path())
cfg_path.parent.mkdir(parents=True, exist_ok=True)
cfg = json.load(open(PKG_CFG, encoding="utf-8-sig"))
cfg.update({
    "label_input_path": str(in_dir),
    "label_output_path": str(out_dir),
    "label_polish_output_path": str(out_dir / "polish"),
    "auto_set_output_path": False,
    "source_language": "english",          # 避免 mediapipe 检测；直接英文
    "target_language": "chinese_simplified",
    "translation_project": "Tsv",
    "user_thread_counts": 1,
    "tokens_limit_switch": False,
    "lines_limit_switch": True,
    "lines_limit": 100,
    "request_timeout": 120,
    "response_check_switch": {"return_to_original_text_check": False, "residual_original_text_check": False,
                               "newline_character_count_check": False, "spaces_difference_check": False},
    "translation_result_check_switch": False,
})
# 不带 BOM 写出（AiNiee json 读取器不接受 BOM）
cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"[cfg] wrote {cfg_path}")

# ---- 2) 初始化配置 + 激活平台 ----
from ModuleFolders.Infrastructure.TaskConfig.TaskConfig import TaskConfig
config = TaskConfig()
config.initialize("translate")
config.prepare_for_active_platform("translate")
print(f"[cfg] platform={config.target_platform} model={config.model} base_url={config.base_url} rpm={config.rpm_limit} threads={config.actual_thread_counts}")

# ---- 3) 真实 TsvReader 读取 Game.tsv ----
from ModuleFolders.Domain.FileReader.TsvReader import TsvReader
from ModuleFolders.Domain.FileReader.BaseReader import InputConfig, PreReadMetadata
reader = TsvReader(InputConfig(in_dir))
cf = reader.on_read_source(in_dir / "Game.tsv", PreReadMetadata("utf-8"))
items = cf.items
print(f"[read] {len(items)} 待翻译条目（原文英文）")

# ---- 4) 真实 TranslatorTask 翻译（一次请求，14 行）----
from ModuleFolders.Service.TaskExecutor.TranslatorUtil import get_source_language_for_file
from ModuleFolders.Infrastructure.RequestLimiter.RequestLimiter import RequestLimiter
from ModuleFolders.Service.TaskExecutor.TranslatorTask import TranslatorTask
from ModuleFolders.Base.Base import Base

Base.work_status = Base.STATUS.TASKING
src_lang = get_source_language_for_file(config.source_language, config.target_language, [])
print(f"[lang] source_lang={src_lang}")
limiter = RequestLimiter(); limiter.set_limit(config.rpm_limit or 60)

task = TranslatorTask(config, limiter, src_lang)
task.set_items(items)
task.set_previous_items([])
task.prepare(config.target_platform)
print(f"[task] prepared; 即将请求本地模型 ...")
result = task.start()
print(f"[task] start() 返回 keys={list(result.keys()) if isinstance(result, dict) else type(result)}")

# ---- 5) 收集译文并用真实 TsvWriter 写出 ----
print("\n==== 译文（原文 -> 译文）====")
n_translated = 0
for it in items:
    tt = it.translated_text
    if tt and tt != it.source_text:
        n_translated += 1
    print(f"  {it.source_text!r:42s} -> {tt!r}")

from ModuleFolders.Domain.FileOutputer.TsvWriter import TsvWriter
from ModuleFolders.Domain.FileOutputer.BaseWriter import OutputConfig, PreWriteMetadata
writer = TsvWriter(OutputConfig(in_dir))
outp = out_dir / "Game.tsv"
writer.on_write_translated(outp, cf, PreWriteMetadata("utf-8"))

raw = outp.read_bytes()
def cjk(s): return sum(1 for c in s if '一' <= c <= '鿿')
def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))
src_lines = (in_dir / "Game.tsv").read_bytes().decode("utf-8").splitlines()
out_lines = raw.decode("utf-8").splitlines()
print("\n==== 输出文件校验 ====")
print(f"  路径: {outp}")
print(f"  无BOM: {raw[:3] != b'\xef\xbb\xbf'}  CRLF: {b'\r\n' in raw}  行数 {len(src_lines)}->{len(out_lines)}  CJK字符={cjk(raw.decode('utf-8'))}")
key_bad = ph_bad = 0
for a, b in zip(src_lines, out_lines):
    if "\t" in a:
        ka, va = a.split("\t", 1); kb, vb = b.split("\t", 1)
        if ka != kb: key_bad += 1
        if toks(va) != toks(vb): ph_bad += 1
print(f"  键错={key_bad}  占位符错={ph_bad}  已翻译条目={n_translated}/{len(items)}")
print("\n==== 输出文件内容 ====")
print(raw.decode("utf-8"))
ok = (raw[:3] != b'\xef\xbb\xbf') and (len(src_lines)==len(out_lines)) and key_bad==0 and ph_bad==0 and n_translated>0
print("\nRESULT:", "PASS 端到端真实翻译成功" if ok else "CHECK 需检查（见上）")
sys.exit(0 if ok else 1)

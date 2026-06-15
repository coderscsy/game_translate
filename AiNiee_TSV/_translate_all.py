# -*- coding: utf-8 -*-
"""全量翻译 R.E.P.O. 的 HUD/Menu/Game（英->简中），用 AiNiee 真实引擎 + 在线模型。
- 真实 TsvReader 读 -> 分批 TranslatorTask 翻 -> 真实 TsvWriter 写。
- 轮次重试：每轮只翻“未完成”的条目，批量逐轮减半，最多 4 轮。
- 噪声日志重定向到 _translate_all.log；干净进度打到控制台。
- 只读游戏文件；输出到 REPO_translated/（安全目录）。绝不碰游戏目录。
"""
import sys, io, re, contextlib
from pathlib import Path

SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
GAME = Path(r"D:\Program Files (x86)\Steam\steamapps\common\REPO\REPO_Data\StreamingAssets\Localizations\Default")
OUT = Path(r"D:\game_translate\AiNiee_TSV\REPO_translated")
LOG = Path(r"D:\game_translate\AiNiee_TSV\_translate_all.log")
sys.path.insert(0, str(SRC))
OUT.mkdir(parents=True, exist_ok=True)
logf = open(LOG, "w", encoding="utf-8")
real = sys.__stdout__
def say(*a):
    print(*a, file=real, flush=True)

from ModuleFolders.Infrastructure.TaskConfig.TaskConfig import TaskConfig
from ModuleFolders.Service.Cache.CacheItem import TranslationStatus
config = TaskConfig(); config.initialize("translate"); config.prepare_for_active_platform("translate")
# 禁翻表保护：把 [按键占位符] 与 <b>/<u> 标签替换成哨兵，模型完全看不到 -> 绝不会被翻译/破坏
# 用 [a-z] 起始避免误匹配 AiNiee 内部哨兵 [P0]/[P1]
config.exclusion_list_switch = True
config.exclusion_list_data = [
    {"regex": r"\[[a-z][a-z0-9]*\]"},   # [move] [interact] [grab2] [expression1] [inventory3] ...
    {"regex": r"</?[A-Za-z][^>]*>"},    # <b> </b> <u> </u>
]
say(f"[cfg] platform={config.target_platform} model={config.model} base_url={config.base_url}")
say(f"[cfg] 禁翻表已启用: {[e['regex'] for e in config.exclusion_list_data]}")

from ModuleFolders.Domain.FileReader.TsvReader import TsvReader
from ModuleFolders.Domain.FileReader.BaseReader import InputConfig, PreReadMetadata
from ModuleFolders.Domain.FileOutputer.TsvWriter import TsvWriter
from ModuleFolders.Domain.FileOutputer.BaseWriter import OutputConfig, PreWriteMetadata
from ModuleFolders.Service.TaskExecutor.TranslatorUtil import get_source_language_for_file
from ModuleFolders.Infrastructure.RequestLimiter.RequestLimiter import RequestLimiter
from ModuleFolders.Service.TaskExecutor.TranslatorTask import TranslatorTask
from ModuleFolders.Base.Base import Base

Base.work_status = Base.STATUS.TASKING
src_lang = get_source_language_for_file(config.source_language, config.target_language, [])
limiter = RequestLimiter(); limiter.set_limit(config.rpm_limit or 300)

def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))
def done(it): return it.translation_status == TranslationStatus.TRANSLATED
def batches(lst, n):
    for i in range(0, len(lst), n): yield lst[i:i+n]

def translate_items(items):
    bs = 40
    for rnd in range(4):
        todo = [it for it in items if not done(it)]
        if not todo: break
        say(f"      round {rnd+1}: {len(todo)} 待翻译, batch={bs}")
        for chunk in batches(todo, bs):
            task = TranslatorTask(config, limiter, src_lang)
            task.set_items(chunk); task.set_previous_items([])
            with contextlib.redirect_stdout(logf):
                try:
                    task.prepare(config.target_platform); task.start()
                except Exception as e:
                    print(f"batch error: {e}")
        bs = max(1, bs // 2)
    return [it for it in items if not done(it)]

results = {}
for fname in ["Game.tsv", "HUD.tsv", "Menu.tsv"]:
    say(f"\n=== {fname} ===")
    cf = TsvReader(InputConfig(GAME)).on_read_source(GAME / fname, PreReadMetadata("utf-8"))
    items = cf.items
    say(f"   读到 {len(items)} 条")
    leftover = translate_items(items)
    TsvWriter(OutputConfig(GAME)).on_write_translated(OUT / fname, cf, PreWriteMetadata("utf-8"))
    # 校验
    raw = (OUT / fname).read_bytes()
    src_lines = (GAME / fname).read_bytes().decode("utf-8").splitlines()
    out_lines = raw.decode("utf-8").splitlines()
    key_bad = ph_bad = 0
    for a, b in zip(src_lines, out_lines):
        if "\t" in a:
            ka, va = a.split("\t", 1); kb, vb = b.split("\t", 1)
            if ka != kb: key_bad += 1
            if toks(va) != toks(vb): ph_bad += 1
    transl = sum(1 for it in items if done(it))
    results[fname] = dict(total=len(items), translated=transl, leftover=len(leftover),
                          lines=(len(src_lines), len(out_lines)), key_bad=key_bad, ph_bad=ph_bad,
                          bom=(raw[:3] == b"\xef\xbb\xbf"), crlf=(b"\r\n" in raw))
    say(f"   完成 {transl}/{len(items)} (未译 {len(leftover)}); 行 {len(src_lines)}->{len(out_lines)} "
        f"键错{key_bad} 占位符错{ph_bad} BOM={results[fname]['bom']} CRLF={results[fname]['crlf']}")
    if leftover:
        say(f"   未译条目: {[it.source_text for it in leftover][:10]}")

say("\n==== 汇总 ====")
allok = True
for f, r in results.items():
    ok = (r['translated'] == r['total'] and r['key_bad'] == 0 and r['ph_bad'] == 0
          and not r['bom'] and r['lines'][0] == r['lines'][1])
    allok &= ok
    say(f"  {'PASS' if ok else 'CHECK'} {f}: 译{r['translated']}/{r['total']} 行{r['lines']} 键错{r['key_bad']} 占位符错{r['ph_bad']} BOM={r['bom']}")
say(f"\n输出目录: {OUT}")
say("RESULT:", "ALL PASS — 全部翻译完成且结构完好" if allok else "部分需检查（见上）")
logf.close()
sys.exit(0 if allok else 1)

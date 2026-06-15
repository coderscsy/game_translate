# -*- coding: utf-8 -*-
"""实测占位符/换行保护：从真实 HUD.tsv / Menu.tsv 取含 [占位符] 或 字面量\\n 的行，
经 AiNiee 真实引擎 + 在线模型翻译，验证译文里 [占位符] 与 \\n 原样保留。
复用上一脚本已写好的 config.json（custom 后端）。只读游戏文件。"""
import sys, re
from pathlib import Path
SRC = Path(r"D:\game_translate\AiNiee-main\AiNiee-main")
GAME = Path(r"D:\Program Files (x86)\Steam\steamapps\common\REPO\REPO_Data\StreamingAssets\Localizations\Default")
sys.path.insert(0, str(SRC))

from ModuleFolders.Infrastructure.TaskConfig.TaskConfig import TaskConfig
config = TaskConfig(); config.initialize("translate"); config.prepare_for_active_platform("translate")
print(f"[cfg] platform={config.target_platform} model={config.model}")

from ModuleFolders.Domain.FileReader.TsvReader import TsvReader
from ModuleFolders.Domain.FileReader.BaseReader import InputConfig, PreReadMetadata
from ModuleFolders.Service.TaskExecutor.TranslatorUtil import get_source_language_for_file
from ModuleFolders.Infrastructure.RequestLimiter.RequestLimiter import RequestLimiter
from ModuleFolders.Service.TaskExecutor.TranslatorTask import TranslatorTask
from ModuleFolders.Base.Base import Base

def toks(s): return sorted(re.findall(r"\[[^\]\n]+\]", s))
Base.work_status = Base.STATUS.TASKING
src_lang = get_source_language_for_file(config.source_language, config.target_language, [])
limiter = RequestLimiter(); limiter.set_limit(config.rpm_limit or 60)

# 收集含占位符/字面量\n 的真实条目（HUD + Menu），各取若干
picked = []
for fname in ["HUD.tsv", "Menu.tsv"]:
    cf = TsvReader(InputConfig(GAME)).on_read_source(GAME / fname, PreReadMetadata("utf-8"))
    for it in cf.items:
        s = it.source_text
        if ("[" in s and "]" in s) or ("\\n" in s):
            picked.append((fname, it))
        if len([p for p in picked if p[0] == fname]) >= 6:
            continue
# 限制总数，控制单次请求规模
picked = picked[:12]
items = [it for _, it in picked]
print(f"[pick] 选取 {len(items)} 条含占位符/换行的真实行")

task = TranslatorTask(config, limiter, src_lang)
task.set_items(items); task.set_previous_items([])
task.prepare(config.target_platform)
print("[task] 请求模型中 ...")
task.start()

print("\n==== 占位符 / 字面量\\n 保护核查 ====")
ph_fail = nl_fail = 0
for fname, it in picked:
    s, t = it.source_text, (it.translated_text or "")
    ts, tt = toks(s), toks(t)
    ns, nt = s.count("\\n"), t.count("\\n")
    ph_ok = ts == tt
    nl_ok = ns == nt
    if not ph_ok: ph_fail += 1
    if not nl_ok: nl_fail += 1
    flag = "OK " if (ph_ok and nl_ok) else "!! "
    print(f"  {flag}[{fname}] {s!r}")
    print(f"       -> {t!r}")
    if not ph_ok: print(f"       占位符: 原{ts} != 译{tt}")
    if not nl_ok: print(f"       \\n数量: 原{ns} != 译{nt}")

print(f"\n占位符不一致 {ph_fail} 条；\\n 数量不一致 {nl_fail} 条")
print("RESULT:", "PASS 占位符与换行在真实翻译后全部保留" if (ph_fail==0 and nl_fail==0) else "CHECK 见上（可能需在禁翻表/术语表加固）")
sys.exit(0 if (ph_fail==0 and nl_fail==0) else 1)

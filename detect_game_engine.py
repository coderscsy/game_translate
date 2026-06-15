#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
游戏引擎自动识别 + 汉化方案推荐
==================================
指向一个游戏的安装文件夹，它会扫描特征文件，判断是什么引擎做的，
并告诉你该用哪个工具汉化（文件型→AiNiee/Translator++；Unity→XUnity.AutoTranslator）。

用法：
  Mac/Linux : python3 detect_game_engine.py "/path/to/游戏文件夹"
  Windows   : python  detect_game_engine.py "C:\\Games\\你的游戏"
  （也可以把游戏文件夹直接拖到终端窗口里，路径会自动填上）

纯标准库，不联网、不改动任何游戏文件，只读取目录结构。
"""
import os
import sys
from collections import Counter

MAX_DEPTH = 4          # 扫描深度（够认出引擎，又不会在超大目录里卡太久）
MODEL_HINT = "gemma-4-26b-a4b-it-ultra-uncensored-heretic"


def collect(root):
    """收集相对路径（小写，目录以 / 结尾）+ 扩展名计数。"""
    names, exts = [], Counter()
    root = os.path.abspath(root)
    base = root.rstrip(os.sep).count(os.sep)
    for dp, dns, fns in os.walk(root):
        if dp.count(os.sep) - base >= MAX_DEPTH:
            dns[:] = []                      # 别再往更深走
        for n in dns:
            names.append((os.path.relpath(os.path.join(dp, n), root).replace("\\", "/") + "/").lower())
        for n in fns:
            rel = os.path.relpath(os.path.join(dp, n), root).replace("\\", "/").lower()
            names.append(rel)
            e = os.path.splitext(n)[1].lower()
            if e:
                exts[e] += 1
    return names, exts


def detect(names):
    has = lambda *subs: any(s in n for n in names for s in subs)
    end = lambda *e: any(n.endswith(x) for n in names for x in e)
    base = lambda *bn: any(os.path.basename(n.rstrip("/")) in set(b.lower() for b in bn) for n in names)

    hits = []   # (引擎, 推荐工具, 类别 file/unity/unreal, 置信度)

    # —— Unity（文本多编进资源/程序集，抽文件常不行 → 运行时挂钩）——
    if has("unityplayer.dll") or has("assembly-csharp.dll") or has("il2cpp") \
       or (has("_data/") and (has("globalgamemanagers", "resources.assets", "/managed/", "level0"))):
        hits.append(("Unity 引擎", "XUnity.AutoTranslator（运行时实时替换文字，配 LLM 端点插件）", "unity", 96))
    elif has("_data/") and end(".exe"):
        hits.append(("Unity 引擎（疑似，按 *_Data 目录判断）", "XUnity.AutoTranslator", "unity", 72))

    # —— RPG Maker MV / MZ（data/*.json）——
    if has("js/rmmz_core.js"):
        hits.append(("RPG Maker MZ", "AiNiee 或 Translator++（抽 data/*.json 翻译回填）", "file", 96))
    elif has("js/rpg_core.js") or has("www/data/system.json") or (has("data/system.json") and end(".json")):
        hits.append(("RPG Maker MV", "AiNiee 或 Translator++（抽 data/*.json 翻译回填）", "file", 95))

    # —— RPG Maker VX / VX Ace / XP（rvdata 系列）——
    if end(".rvdata2", ".rvdata", ".rxdata") or has("game.rgss"):
        hits.append(("RPG Maker VX / VX Ace / XP", "Translator++（支持 rvdata 抽取回填）", "file", 92))

    # —— RPG Maker 2000 / 2003 ——
    if base("rpg_rt.exe", "rpg_rt.ldb") or end(".ldb", ".lmt"):
        hits.append(("RPG Maker 2000/2003", "Translator++ / 配套汉化工具", "file", 86))

    # —— Ren'Py（视觉小说）——
    if has("renpy/") or end(".rpy", ".rpyc") or has("game/script.rpy"):
        hits.append(("Ren'Py 视觉小说", "AiNiee，或 Ren'Py 官方 translate 框架生成译文再替换", "file", 95))

    # —— Wolf RPG Editor ——
    if end(".wolf") or has("data.wolf") or has("guruguru"):
        hits.append(("Wolf RPG Editor", "AiNiee（支持 Wolf）/ 专用解包工具", "file", 90))

    # —— KiriKiri（吉里吉里）——
    if end(".xp3") or has("data.xp3"):
        hits.append(("KiriKiri（吉里吉里）", "GARbro 解包 → 翻译 → 重打包", "file", 88))

    # —— TyranoBuilder / Tyrano ——
    if has("tyrano/") or (has("data/scenario/") and end(".ks")):
        hits.append(("TyranoBuilder / Tyrano", "Translator++（支持 Tyrano）", "file", 85))

    # —— Unreal Engine ——
    if end(".uproject") or has("-win64-shipping.exe") or has("engine/binaries") or (end(".pak") and has("content/paks/")):
        hits.append(("Unreal Engine", "解包 .pak → 翻译 .locres（UnrealLocres 等）", "unreal", 82))

    # —— Godot ——
    if end(".pck") or base("project.godot"):
        hits.append(("Godot 引擎", "解包 .pck → 翻译资源（godotpcktool 等）", "file", 76))

    # —— NScripter ——
    if base("nscript.dat") or base("0.txt"):
        hits.append(("NScripter", "专用解包工具 + 翻译", "file", 70))

    return sorted(hits, key=lambda x: -x[3])


def main():
    print("=" * 56)
    print("  游戏引擎识别 · 汉化方案推荐")
    print("=" * 56)
    if len(sys.argv) < 2:
        print("\n用法：python3 detect_game_engine.py \"游戏安装文件夹路径\"")
        print("（把游戏文件夹拖进终端就能自动填路径）")
        return
    root = sys.argv[1].strip().strip('"').strip("'")
    if not os.path.isdir(root):
        print("\n✗ 路径不是文件夹或不存在：", root)
        return

    print("\n扫描中：", root)
    names, exts = collect(root)
    hits = detect(names)

    if hits:
        print("\n● 识别结果：")
        for eng, tool, kind, conf in hits:
            print(f"   [{conf:>2}%] {eng}")
            print(f"          → 用：{tool}")
        top = hits[0]
        print("\n● 建议：")
        if top[2] == "unity":
            print("   这是 Unity 游戏，文本通常编进资源里、抽不出文件。")
            print("   → 用 XUnity.AutoTranslator，游戏运行时实时把英文换成中文（自动识别要翻的文字）。")
        elif top[2] == "unreal":
            print("   Unreal 游戏：先用 UnrealLocres 把 .locres 导出成文本，翻译后导回。")
        else:
            print("   文件型游戏，最省事：装 AiNiee，把这个文件夹直接拖进去——")
            print("   它会自动识别格式、抽取文本、调你的本地模型翻译、再写回替换原文。")
    else:
        topexts = ", ".join(f"{e}×{c}" for e, c in exts.most_common(8)) or "（空）"
        print("\n● 没匹配到已知引擎特征。该目录主要文件类型：")
        print("   ", topexts)
        print("\n● 建议：")
        if any(exts.get(e) for e in (".json", ".csv", ".txt", ".xml", ".po", ".ini", ".yaml", ".lua")):
            print("   有不少纯文本文件 → 直接用 AiNiee 拖进去试，它能翻 JSON/CSV/TXT/XML 等通用文本。")
        else:
            print("   可能是 Unity/加壳/自有格式。先把文件夹拖进 AiNiee 试；它说“无可翻译文件”")
            print("   基本就是 Unity → 改用 XUnity.AutoTranslator 运行时翻译。")

    print("\n" + "-" * 56)
    print("● 你的本地模型 = 翻译后端（所有工具都填这个）：")
    print("   API 地址 : http://localhost:8000/v1        （这台 Mac 本机）")
    print("              http://100.124.216.70:8000/v1   （别的设备经 Tailscale）")
    print(f"   模型名   : {MODEL_HINT}")
    print("   API Key  : 随便填（如 sk-local），本地不校验")
    print("   源→目标  : English → 简体中文     并发先设 2~4")
    print("-" * 56)


if __name__ == "__main__":
    main()

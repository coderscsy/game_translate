# -*- coding: utf-8 -*-
"""测量本地后端的有效并发能力，给 AiNiee「并发任务数」一个有依据的推荐值。
1) 探测服务器信息端点（llama.cpp 的 /props/slots 等会暴露并行槽位 np）。
2) 用真实翻译式请求，在并发 1/2/4/8 下各跑 N 次，测吞吐(req/s, tok/s)。
   吞吐随并发增长则说明能并行；饱和点≈最佳并发数。"""
import time, statistics, json, urllib.request
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI

ROOT = "http://100.124.216.70:8000"
BASE = ROOT + "/v1"; KEY = "sk-local"
MODEL = "gemma-4-26b-a4b-it-ultra-uncensored-heretic"

print("=== 1) 探测服务器信息端点 ===")
for ep in ["/props", "/slots", "/health", "/v1/internal/model/info", "/metrics"]:
    try:
        req = urllib.request.Request(ROOT + ep)
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(600).decode("utf-8", "replace")
            print(f"  {ep} -> {r.status}: {body[:200]}")
    except Exception as e:
        print(f"  {ep} -> {type(e).__name__}")

client = OpenAI(base_url=BASE, api_key=KEY, timeout=120)
MSGS = [
    {"role": "system", "content": "You are a translator. Translate each numbered English line into Simplified Chinese. Keep the numbering and output only the translated lines."},
    {"role": "user", "content": "1.Ready\n2.Locked\n3.Active\n4.New Game\n5.Extract\n6.Quit Game\n7.Settings\n8.Start Game"},
]
def one(_=None):
    t = time.time()
    r = client.chat.completions.create(model=MODEL, messages=MSGS, temperature=0.3, max_tokens=256)
    dt = time.time() - t
    ct = (r.usage.completion_tokens if r.usage else 0)
    return dt, ct

print("\n=== 2) 预热 ===")
w = one(); print(f"  warmup latency={w[0]:.2f}s, completion_tokens={w[1]}")

print("\n=== 3) 并发吞吐基准 (每档 N=2*并发, 保持线程池饱和) ===")
rows = []
for c in [1, 4, 8, 12, 16, 24]:
    N = max(8, 2 * c)
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=c) as ex:
        res = list(ex.map(one, range(N)))
    wall = time.time() - t0
    lat = [d for d, _ in res]; toks = sum(ct for _, ct in res)
    rps = N / wall; tps = toks / wall
    rows.append((c, rps, tps, statistics.mean(lat)))
    print(f"  并发={c}: 总耗时{wall:5.1f}s  吞吐 {rps:4.2f} req/s  {tps:5.0f} tok/s  平均单请求 {statistics.mean(lat):4.1f}s")

print("\n=== 4) 推荐 ===")
best = max(rows, key=lambda r: r[1])
base_rps = rows[0][1]
# 找“收益递减”点：相对并发1的加速比 >= 后续仅 <15% 提升则取较小者
rec = rows[0][0]
for i in range(1, len(rows)):
    prev = rows[i-1][1]; cur = rows[i][1]
    if cur > prev * 1.15:   # 仍有>15%提升，继续加
        rec = rows[i][0]
    else:
        break
speedup = best[1] / base_rps if base_rps else 1
print(f"  并发1吞吐={base_rps:.2f} req/s；最高在并发{best[0]}（{best[1]:.2f} req/s，约 {speedup:.1f}x）")
print(f"  建议「并发任务数」≈ {rec}（超过后吞吐基本不再提升，多了只会排队/增加单请求延迟）")

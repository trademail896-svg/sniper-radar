"""Diagnostic V2 : Trendilo TRD-DIV (HA) calculé en Python sur bougies BloFin,
à comparer avec TradingView. Mesure aussi le temps de chargement BloFin."""
import sys, time
sys.path.insert(0, ".")
import numpy as np
from radar import donnees, indicateurs as ind

for sym in ("BTC/USDT:USDT", "SOL/USDT:USDT"):
    for tf, sm, n in (("4h", 1, 600), ("1h", 4, 300)):
        b = donnees._bougies(sym, tf, n, "blofin")
        ho, hh, hl, hc = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
        r = ind.trendilo(hc, smooth=sm)
        print(f"== {sym} {tf} smooth {sm} : {len(hc)} bougies")
        for i in range(-12, 0):
            print(f"  {int(b['t'][i] // 1000)} hc={hc[i]:.4f} av={r['avpch'][i]:.6f} rms={r['rms'][i]:.6f} "
                  f"clos={int(r['referme'][i])} tight={int(r['serre'][i])} pinch={int(r['pince'][i])}")

# Temps de chargement de toute la liste blofin
bases = open("data/blofin_reel.txt").read().split("\n")[1:]
bases = [x.strip() for x in bases if x.strip()]
t0 = time.time()
toks = donnees.charger_plateforme("blofin", bases)
print(f"blofin : {len(toks)}/{len(bases)} contrats trouvés · tickers {time.time() - t0:.0f} s")
manq = sorted(set(b.upper() for b in bases) - {t['base'].upper() for t in toks})
print("absents :", manq)
print("ex ticker:", toks[0])
t0 = time.time()
bg = donnees.charger_bougies([t["symbol"] for t in toks], nom="blofin")
print(f"bougies : {len(bg)} tokens en {time.time() - t0:.0f} s")

"""Diagnostic V3.00 : TRD-DIV daily (HA, smooth 1) sur bougies BloFin, à comparer avec TradingView."""
import sys
sys.path.insert(0, ".")
from radar import donnees, indicateurs as ind
for sym in ("BTC/USDT:USDT", "SOL/USDT:USDT"):
    import numpy as np, time
    a = np.array(donnees._exchange("blofin").fetch_ohlcv(sym, timeframe="1d", limit=300), dtype=float)
    if a[-1, 0] + 86_400_000 > time.time() * 1000:
        a = a[:-1]
    b = {"t": a[:, 0], "o": a[:, 1], "h": a[:, 2], "l": a[:, 3], "c": a[:, 4]}
    _, _, _, hc = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    r = ind.trendilo(hc, smooth=1)
    print(f"== {sym} 1d : {len(hc)} bougies")
    for i in range(-6, 0):
        print(f"  {int(b['t'][i] // 1000)} av={r['avpch'][i]:.5f} rms={r['rms'][i]:.5f} vert={int(r['bas'][i])} "
              f"rouge={int(r['haut'][i])} jaune={int(r['referme'][i])} blanc={int(r['serre'][i])} bleu={int(r['pince'][i])}")

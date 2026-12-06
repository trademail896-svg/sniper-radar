"""Diagnostic V2.01 : MSO 1H HA sur 1000 bougies BloFin (doit égaler TradingView) + temps de chargement."""
import sys, time
sys.path.insert(0, ".")
from radar import config, donnees, indicateurs as ind

for sym in ("BTC/USDT:USDT", "SOL/USDT:USDT", "PEPE/USDT:USDT"):
    b = donnees._bougies(sym, "1h", config.V2_NB_BOUGIES_1H, "blofin")
    o, h, l, c = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    m = ind.mso(o, h, l, c, config.MSO_POIDS, config.MSO_LISSAGE)
    print(f"== {sym} 1h : {len(c)} bougies")
    print("  ", [(int(b["t"][i] // 1000), round(float(m[i]), 2)) for i in range(-6, 0)])

"""Diagnostic V3.00 : TRD-DIV daily (HA, smooth 1) sur bougies BloFin, à comparer avec TradingView."""
import sys
sys.path.insert(0, ".")
from radar import donnees, indicateurs as ind, reglages

R = reglages.charger()
for sym in ("BTC/USDT:USDT", "SOL/USDT:USDT"):
    b = donnees._bougies(sym, "1d", 300, "blofin")
    _, _, _, hc = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    r = ind.trendilo(hc, **reglages.params_trendilo(R["trd_1d"]))
    print(f"== {sym} 1d : {len(hc)} bougies")
    for i in range(-6, 0):
        print(f"  {int(b['t'][i] // 1000)} av={r['avpch'][i]:.5f} rms={r['rms'][i]:.5f} vert={int(r['bas'][i])} "
              f"rouge={int(r['haut'][i])} jaune={int(r['referme'][i])} blanc={int(r['serre'][i])} bleu={int(r['pince'][i])}")

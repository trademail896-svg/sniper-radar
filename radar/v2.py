"""
SNIPER RADAR V2 — Classement TRD-DIV V2.15 (spec validée Dave 06-12-2026)
=========================================================================
Tokens : watchlists TradingView « blofin » et « blofindemo », données BloFin.
Trendilo sur bougies Heikin Ashi : smooth 1 en 4H, smooth 4 en 1H, reste par défaut.
- 4H vert (avpch < −bande RMS) → LONG ; « prêt » quand la pente avpch 1H > 0.
- 4H rouge (avpch > +bande RMS) → SHORT ; « prêt » quand la pente avpch 1H < 0.
- Ni vert ni rouge → pas affiché.
(Exception « marche sur la bande » : à définir avec Dave, V2.01.)
Tri : prêt d'abord → squeeze 4H + bandes 4H mauves → squeeze 1H + bandes 1H
mauves → reste ; puis plus grosse variation 24 h (en valeur absolue).
Score /5 : retournement probable, MSO 4H, divergence RSI 1H, météo, foule.
"""
import os

import numpy as np

from . import analyse, config, donnees, score
from . import indicateurs as ind


def lire_liste(fichier):
    try:
        with open(os.path.join(config.DOSSIER_DATA, fichier), encoding="utf-8") as f:
            txt = " ".join(l.split("#")[0] for l in f)
    except FileNotFoundError:
        return []
    return [b.strip().upper() for b in txt.split() if b.strip()]


def _lecture(b, smooth):
    """État Trendilo de la dernière bougie fermée."""
    if config.TRD_SUR_HEIKIN_ASHI:
        _, _, _, c = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    else:
        c = b["c"]
    r = ind.trendilo(c, smooth=smooth)
    av, rms = r["avpch"], r["rms"]
    if len(av) < 3 or np.isnan(av[-1]) or np.isnan(av[-2]) or np.isnan(rms[-1]):
        return None
    etat = "vert" if r["bas"][-1] else ("rouge" if r["haut"][-1] else None)
    sq = "bleu" if r["serre"][-1] else ("orange" if r["pince"][-1] else None)
    return {"etat": etat, "avpch": float(av[-1]), "rms": float(rms[-1]), "pente": float(av[-1] - av[-2]),
            "squeeze": sq, "bandes": "jaune" if r["referme"][-1] else "mauve"}


def _retournement(m, sens):
    """↺ Retournement probable : touche BB 4H puis close dedans (6 dernières bougies 4H), bon sens."""
    bb = m.get("bb")
    return bool(bb and bb["dedans"] and bb["sens"] == sens)


def _groupe(x):
    t4, t1 = x["t4"], x["t1"]
    if t4["squeeze"] and t4["bandes"] == "mauve":
        return 0
    if t1["squeeze"] and t1["bandes"] == "mauve":
        return 1
    return 2


def scanner(me, sect, funding_par_base, oi_connus):
    listes = {k: lire_liste(f) for k, f in config.V2_LISTES.items()}
    bases = sorted(set().union(*listes.values())) if listes else []
    if not bases:
        return None
    toks = donnees.charger_plateforme(config.V2_PLATEFORME, bases)
    for t in toks:
        b = t["base"].upper()
        t["secteur"] = sect.secteur(t["base"])
        t["tradfi"] = sect.est_tradfi(t["base"])
        t["nouveau"], t["jours"] = False, 9999
        t["listes"] = [k for k, v in listes.items() if b in v]
        f = funding_par_base.get(b)
        if f is not None and np.isnan(t["funding"]):
            t["funding"] = f
    bougies = donnees.charger_bougies([t["symbol"] for t in toks], nom=config.V2_PLATEFORME)
    ok, classes = [], []
    for t in toks:
        b = bougies.get(t["symbol"])
        if not b:
            continue
        try:
            t["b"] = b
            t["m"] = analyse.analyser(b)
            if np.isnan(t["last"]):
                t["last"] = float(b["1h"]["c"][-1])
            t4 = _lecture(b["4h"], config.TRD_SMOOTH_4H)
            t1 = _lecture(b["1h"], config.TRD_SMOOTH_1H)
        except Exception as ex:
            print(f"[v2] {t['symbol']} : {ex}")
            continue
        ok.append(t)
        if not t4 or not t1 or not t4["etat"]:
            continue
        sens = "long" if t4["etat"] == "vert" else "short"
        pret = t1["pente"] > 0 if sens == "long" else t1["pente"] < 0
        classes.append({"token": t, "sens": sens, "pret": pret, "t4": t4, "t1": t1,
                        "retournement": _retournement(t["m"], sens)})
    # OI 24 h (OKX) pour les tokens classés seulement
    oi24 = dict(oi_connus)
    manque = sorted({x["token"]["symbol"] for x in classes} - set(oi24))
    if manque:
        oi24.update(donnees.variation_oi_24h(manque))
    for x in classes:
        x["score"] = score.noter(x["sens"], x["retournement"], x["token"], me, oi24.get(x["token"]["symbol"]),
                                 libelle="retournement probable")
        x["groupe"] = _groupe(x)
    def cle(x):
        p = x["token"]["pct24"]
        return (not x["pret"], x["groupe"], -(abs(p) if not np.isnan(p) else 0.0))
    res = {}
    for sens in ("long", "short"):
        res[sens] = sorted([x for x in classes if x["sens"] == sens], key=cle)
    manquants = sorted(set(bases) - {t["base"].upper() for t in ok})
    print(f"[v2] {len(ok)}/{len(bases)} tokens BloFin · LONG {len(res['long'])} "
          f"(prêts {sum(x['pret'] for x in res['long'])}) · SHORT {len(res['short'])} "
          f"(prêts {sum(x['pret'] for x in res['short'])}) · absents ({len(manquants)}) : {manquants[:20]}")
    return {"ok": ok, "par_sym": {t["symbol"]: t for t in ok}, "long": res["long"], "short": res["short"],
            "manquants": manquants, "nb": {k: len(v) for k, v in listes.items()}, "nb_bases": len(bases)}

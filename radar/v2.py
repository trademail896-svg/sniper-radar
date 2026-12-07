"""
SNIPER RADAR V2 — Carnet des prospects TRD-DIV V2.15
=====================================================
V2.00 · V2.01 · V2.05 (spec Dave 06-12-2026, 22:41 : 4H seulement, ordre fixe, PRÊT = BB 1H + avpch 1H)

Tokens : watchlists TradingView « blofin » (réel) et « blofindemo » (démo),
données BloFin. Une grille par liste (un token des deux listes est dans les deux).

Trendilo sur bougies Heikin Ashi : smooth 1 en 4H, smooth 4 en 1H, reste par défaut.
Côté : SEULEMENT la couleur 4H (vert → LONG, rouge → SHORT). Force (info) : « 4H+1H » si le 1H a la même couleur, sinon « 4H ».
Phases (LONG ; miroir SHORT) :
  Entrée en zone (< 4 h depuis le début de la couleur 4H) → Marche sur la bande (pente MSO 1H < 0)
  → Attente de revirement (pente MSO 1H ≥ 0) → PRÊT (mèche a touché la BB 1H du bas, 20/2,
  dans les 4 dernières bougies 1H fermées ET pente avpch 1H > 0 ; priorité)
  → Sortie (4H revenu entre les bandes ; ligne grise 4 h à sa place puis retirée).
Suivi : ordre FIXE par date d'entrée, numéro #n gardé jusqu'à la sortie ; fil « Ce qui a changé » 24 h
(entrées, phases, sorties, débuts de squeeze bleu lent / pincement orange rapide).
Score /5 : retournement probable, MSO 4H, divergence RSI 1H, météo, foule.
Météo (V2.02) : positifs vs négatifs 24 h sur la liste réelle, le plus fort l'emporte.
Chronologie sauvegardée par liste : data/carnet_v2_<liste>.json.
"""
import os

import numpy as np

from . import analyse, config, donnees, etat, score
from . import indicateurs as ind

ENTREE_H = 4
SORTIE_H = 4
PHASES = {"entree": "Entrée en zone", "marche": "Marche sur la bande", "attente": "Attente de revirement",
          "pret": "Prêt", "sortie": "Sortie"}
BB_1H_FENETRE = 4          # bougies 1H fermées où la mèche doit avoir touché la Bollinger
EVENEMENTS_H = 24
SQ_NOM = {"bleu": "squeeze lent", "orange": "pincement rapide"}


def lire_liste(fichier):
    try:
        with open(os.path.join(config.DOSSIER_DATA, fichier), encoding="utf-8") as f:
            txt = " ".join(l.split("#")[0] for l in f)
    except FileNotFoundError:
        return []
    return [b.strip().upper() for b in txt.split() if b.strip()]


def _ha(b):
    if config.TRD_SUR_HEIKIN_ASHI:
        return ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    return b["o"], b["h"], b["l"], b["c"]


def _lecture(b, smooth):
    """État Trendilo de la dernière bougie fermée."""
    _, _, _, c = _ha(b)
    r = ind.trendilo(c, smooth=smooth)
    av, rms = r["avpch"], r["rms"]
    if len(av) < 3 or np.isnan(av[-1]) or np.isnan(av[-2]) or np.isnan(rms[-1]):
        return None
    etat_ = "vert" if r["bas"][-1] else ("rouge" if r["haut"][-1] else None)
    sq = "bleu" if r["serre"][-1] else ("orange" if r["pince"][-1] else None)
    debut = None                                   # ouverture de la 1re bougie de la couleur actuelle
    if etat_:
        serie = r["bas"] if etat_ == "vert" else r["haut"]
        i = len(serie) - 1
        while i > 0 and serie[i - 1]:
            i -= 1
        debut = int(b["t"][i] // 1000)
    return {"etat": etat_, "debut": debut, "avpch": float(av[-1]), "rms": float(rms[-1]), "pente": float(av[-1] - av[-2]),
            "squeeze": sq, "bandes": "jaune" if r["referme"][-1] else "mauve"}


def _mso_1h(b1):
    o, h, l, c = ind.heikin_ashi(b1["o"], b1["h"], b1["l"], b1["c"])
    m = ind.mso(o, h, l, c, config.MSO_POIDS, config.MSO_LISSAGE)
    if len(m) < 2 or np.isnan(m[-1]) or np.isnan(m[-2]):
        return np.nan, np.nan
    return float(m[-1]), float(m[-1] - m[-2])


def _retournement(m, sens):
    """↺ Retournement probable : touche BB 4H puis close dedans (6 dernières bougies 4H), bon sens."""
    bb = m.get("bb")
    return bool(bb and bb["dedans"] and bb["sens"] == sens)


def _sq_label(x):
    """Groupe de squeeze pour la feuille de match : l'orange (rapide) a priorité."""
    v = (x["t4"]["squeeze"], x["t1"]["squeeze"])
    return "pincement orange" if "orange" in v else ("squeeze bleu" if "bleu" in v else "sans squeeze")


def _touche_bb_1h(b1, sens):
    c, h, l = b1["c"], b1["h"], b1["l"]
    _, haut, bas = ind.bollinger(c, config.BB_LONGUEUR, config.BB_MULT)
    n = BB_1H_FENETRE
    with np.errstate(invalid="ignore"):
        if sens == "long":
            return bool(np.any(l[-n:] <= bas[-n:]))
        return bool(np.any(h[-n:] >= haut[-n:]))


def _lire_tokens(bases, sect, funding_par_base):
    toks = donnees.charger_plateforme(config.V2_PLATEFORME, bases)
    for t in toks:
        b = t["base"].upper()
        t["secteur"] = sect.secteur(t["base"])
        t["tradfi"] = sect.est_tradfi(t["base"])
        t["nouveau"], t["jours"] = False, 9999
        f = funding_par_base.get(b)
        if f is not None and np.isnan(t["funding"]):
            t["funding"] = f
    return toks


def _classer(t):
    """Lecture TRD-DIV + MSO 1H d'un token analysé → dict ou None (hors carnet)."""
    b = t["b"]
    t4 = _lecture(b["4h"], config.TRD_SMOOTH_4H)
    t1 = _lecture(b["1h"], config.TRD_SMOOTH_1H)
    if not t4 or not t1:
        return None
    if not t4["etat"]:                             # V2.05 : seule la couleur 4H compte
        return None
    sens = "long" if t4["etat"] == "vert" else "short"
    force = "4H+1H" if t1["etat"] == t4["etat"] else "4H"
    mso1, mso1_pente = _mso_1h(b["1h"])
    signe = 1.0 if sens == "long" else -1.0
    bb1 = _touche_bb_1h(b["1h"], sens)
    if bb1 and signe * t1["pente"] > 0:
        brut = "pret"
    elif not np.isnan(mso1_pente) and signe * mso1_pente < 0:
        brut = "marche"
    else:
        brut = "attente"
    debut = t4["debut"]
    return {"token": t, "sens": sens, "force": force, "debut": debut, "bb1": bb1, "t4": t4, "t1": t1, "mso1": mso1,
            "mso1_pente": mso1_pente, "brut": brut, "retournement": _retournement(t["m"], sens)}


def _chronologie(nom_liste, classes, par_sym, maintenant):
    """Historique d'une liste : numéro fixe, phases, squeezes, fil d'événements 24 h.
    Retourne (lignes « Sortie » à afficher, événements)."""
    fichier = f"carnet_v2_{nom_liste}.json"
    hist = etat.lire(fichier, {})
    meta = hist.pop("_meta", None)
    migration = meta is None                       # 1er scan V2.05 : on numérote sans faire de bruit
    if migration:
        meta = {"seq": 0, "evts": []}
        cur = {x["token"]["symbol"]: x["sens"] for x in classes}
        hist = {k: v for k, v in hist.items() if cur.get(k) == v.get("sens") and v.get("phase") != "sortie"}
        for k in sorted(hist, key=lambda k: hist[k]["entree_ts"]):
            meta["seq"] += 1
            hist[k]["num"] = meta["seq"]
    evts = meta["evts"]

    def evt(h, base, typ, txt):
        evts.append({"ts": maintenant, "num": h["num"], "base": base, "sens": h["sens"], "type": typ, "txt": txt})

    vus = set()
    for x in sorted(classes, key=lambda x: x["debut"] or maintenant):
        sym, base = x["token"]["symbol"], x["token"]["base"]
        vus.add(sym)
        h = hist.get(sym)
        if not h or h["sens"] != x["sens"] or h["phase"] == "sortie":
            ent = min(x["debut"] or maintenant, maintenant)   # début réel de la couleur 4H
            meta["seq"] += 1
            h = {"sens": x["sens"], "entree_ts": ent, "phase": None, "phase_ts": maintenant,
                 "histo": [["entree", ent]], "num": meta["seq"], "sq4": x["t4"]["squeeze"], "sq1": x["t1"]["squeeze"]}
            if not migration:
                evt(h, base, "entree", f"entre en {'LONG' if x['sens'] == 'long' else 'SHORT'}")
        age_h = (maintenant - h["entree_ts"]) / 3600
        phase = x["brut"]
        if phase != "pret" and age_h < ENTREE_H:
            phase = "entree"
        if phase != h["phase"]:
            if h["phase"] is not None and not migration:
                evt(h, base, "phase", f"→ {PHASES[phase]}")
            ts_ph = h["entree_ts"] if (h["phase"] is None and phase == "entree") else maintenant
            h["phase"], h["phase_ts"] = phase, ts_ph
            if h["histo"] and h["histo"][-1][0] == phase:
                h["histo"] = h["histo"][:-1]
            h["histo"] = (h["histo"] + [[phase, ts_ph]])[-30:]
        for tf, cle in (("4H", "sq4"), ("1H", "sq1")):
            sq = x["t4" if tf == "4H" else "t1"]["squeeze"]
            if sq and sq != h.get(cle) and not migration:
                evt(h, base, "sq_" + sq, f"{SQ_NOM[sq]} {tf}")
            h[cle] = sq
        hist[sym] = h
        x.update(phase=phase, phase_ts=h["phase_ts"], entree_ts=h["entree_ts"], histo=h["histo"], num=h["num"])
    sorties = []
    for sym in list(hist):
        if sym in vus:
            continue
        h = hist[sym]
        t = par_sym.get(sym)
        if h["phase"] != "sortie":
            h["phase"], h["phase_ts"] = "sortie", maintenant
            h["histo"] = (h["histo"] + [["sortie", maintenant]])[-30:]
            evt(h, t["base"] if t else sym.split("/")[0], "sortie", "→ Sortie (4H revenu entre les bandes)")
        if maintenant - h["phase_ts"] > SORTIE_H * 3600:
            del hist[sym]
            continue
        if t is not None:
            sorties.append({"token": t, "sens": h["sens"], "phase": "sortie", "phase_ts": h["phase_ts"],
                            "entree_ts": h["entree_ts"], "histo": h["histo"], "sortie": True, "num": h["num"]})
    meta["evts"] = [e_ for e_ in evts if maintenant - e_["ts"] <= EVENEMENTS_H * 3600][-400:]
    hist["_meta"] = meta
    etat.ecrire(fichier, hist)
    return sorties, meta["evts"]


def scanner(me, sect, funding_par_base, oi_connus, maintenant):
    listes = {k: lire_liste(f) for k, f in config.V2_LISTES.items()}
    bases = sorted(set().union(*listes.values())) if listes else []
    if not bases:
        return None
    toks = _lire_tokens(bases, sect, funding_par_base)
    # Météo V2.02 : positifs vs négatifs 24 h sur la liste réelle, le plus fort l'emporte
    reel = set(listes.get("reel", []))
    pcts = [t["pct24"] for t in toks if t["base"].upper() in reel and not np.isnan(t["pct24"])]
    pos, neg = sum(p > 0 for p in pcts), sum(p < 0 for p in pcts)
    sens_m = "HAUSSIÈRE" if pos > neg else ("BAISSIÈRE" if neg > pos else "ÉGALE")
    meteo_liste = {"pos": pos, "neg": neg, "sens": sens_m}
    me = {"verts": 100.0 if pos > neg else (0.0 if neg > pos else None), "verts_d4": None}   # point météo du score
    print(f"[v2] météo liste : {pos} ▲ / {neg} ▼ → {sens_m}")
    bougies = donnees.charger_bougies([t["symbol"] for t in toks], nom=config.V2_PLATEFORME,
                                      nb_1h=config.V2_NB_BOUGIES_1H)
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
            x = _classer(t)
        except Exception as ex:
            print(f"[v2] {t['symbol']} : {ex}")
            continue
        ok.append(t)
        if x:
            classes.append(x)
    par_sym = {t["symbol"]: t for t in ok}
    # OI 24 h (OKX) pour les tokens classés seulement
    oi24 = dict(oi_connus)
    manque = sorted({x["token"]["symbol"] for x in classes} - set(oi24))
    if manque:
        oi24.update(donnees.variation_oi_24h(manque))
    for x in classes:
        x["score"] = score.noter(x["sens"], x["retournement"], x["token"], me, oi24.get(x["token"]["symbol"]),
                                 libelle="retournement probable")
        x["sq"] = _sq_label(x)
    grilles = {}
    for nom, membres in listes.items():
        m = set(membres)
        sel = [dict(x) for x in classes if x["token"]["base"].upper() in m]
        sorties, evts = _chronologie(nom, sel, par_sym, maintenant)
        g = {"evts": evts}
        for sens in ("long", "short"):                 # V2.05 : ordre FIXE = numéro d'entrée
            g[sens] = sorted([x for x in sel + sorties if x["sens"] == sens], key=lambda x: x["num"])
        g["nb"] = len(membres)
        g["ok"] = sum(1 for t in ok if t["base"].upper() in m)
        g["manquants"] = sorted(m - {t["base"].upper() for t in ok})
        grilles[nom] = g
        print(f"[v2:{nom}] {g['ok']}/{len(membres)} · LONG {len(g['long'])} · SHORT {len(g['short'])} · "
              f"prêts {sum(1 for s in ('long', 'short') for x in g[s] if x.get('phase') == 'pret')} · "
              f"absents : {g['manquants'][:15]}")
    return {"ok": ok, "par_sym": par_sym, "grilles": grilles, "meteo": meteo_liste}

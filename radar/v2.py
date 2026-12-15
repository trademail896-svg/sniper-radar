"""
SNIPER RADAR V3 — Carnet des prospects TRD-DIV V2.15 (spec validée Dave 12-12-2026)
====================================================================================
Tokens : watchlists TradingView « blofin » (réel) et « blofindemo » (démo), données BloFin.
TRD-DIV sur bougies Heikin Ashi en 1H, 4H et daily (réglages du menu ⚙ : data/reglages.json).
TIGHT squeeze (blanc) = RMS < X % de sa moyenne · SPEED squeeze (mauve) = pincement rapide.
Couleurs affichées (V3.08) : attend LONG = jaune, attend SHORT = bleu, bandes ouvertes = vert, bandes qui se referment = rouge.
Les clés internes restent « vert » (LONG) / « rouge » (SHORT) / « mauve » (ouvertes) / « jaune » (se referment).

LONG (miroir SHORT avec rouge) :
- Entrée : 4H vert → EN ATTENTE. Exception : 4H neutre + 1H en speed squeeze + 1H vert + pente MSO 1H ↑.
- PRÊT : (4H vert ou exception) ET (1H vert OU pente avpch 4H ↑) ET pente MSO 1H ↑ ET pas de blocage tight.
- TIGHT SQUEEZE 1H : 1H en tight squeeze → bloque PRÊT, sauf bandes RMS 1H jaunes + 1H de la couleur.
- TIGHT SQUEEZE 4H (V3.02) : tight squeeze 4H sur la dernière bougie ou dans les N dernières (6) ET bandes RMS 4H
  jaunes → bloque PRÊT jusqu'à ce que les bandes 4H redeviennent mauves.
- (V3.08) BIG PUMP / BIG DUMP retirés.
- Sortie (V3.01) : l'avpch 4H prend la couleur OPPOSÉE, ou le MSO 4H entre en surachat (LONG) / survente (SHORT).
  Un 4H revenu neutre reste dans le carnet (« 4H revenu à la ligne zéro ») et peut passer PRÊT : rebond sur la ligne zéro.
Groupes (V3.09, ordre fixe par numéro dans chaque groupe) : PRÊT · avantage speed 4H · avantage speed 1H
· en attente · MARCHE SUR LA BANDE · TIGHT SQUEEZE · sorties. Avantage speed = speed squeeze pendant la couleur ou dans les N bougies
avant (N = 6 par défaut), peu importe la couleur des bandes. Tight squeeze = « à surveiller ».
Section Top 10 gainers / losers 24 h (liste réelle) : cumulée jusqu'à 20:00 (Toronto), remise à zéro à 20:00.
"""
import datetime as dt
import os
from zoneinfo import ZoneInfo

import numpy as np

from . import analyse, config, donnees, etat, reglages, score
from . import indicateurs as ind

TZ = ZoneInfo("America/Toronto")
SORTIE_H = 4
EVENEMENTS_H = 24
NB_BOUGIES_1D = 300
DAILY_PAR_SCAN = 120          # le daily ne change qu'une fois par jour : cache + rafraîchissement par lots
ETAT_NOM = {"pret": "PRÊT", "attente": "EN ATTENTE", "marche": "MARCHE SUR LA BANDE", "tight": "TIGHT SQUEEZE", "sortie": "Sortie"}
COUL_NOM = {"vert": "jaune", "rouge": "bleu"}   # V3.08 : noms affichés = couleurs TRD-DIV de Dave (clés internes inchangées)
GROUPE_NOM = {0: "BIG", 1: "PRÊT", 2: "avantage speed squeeze 4H", 3: "avantage speed squeeze 1H", 4: "en attente",
              5: "MARCHE SUR LA BANDE", 6: "TIGHT SQUEEZE", 9: "sortie"}
SQ_NOM = {"blanc": "tight squeeze 👁 à surveiller", "bleu": "speed squeeze (avantage)"}


def lire_liste(fichier):
    try:
        with open(os.path.join(config.DOSSIER_DATA, fichier), encoding="utf-8") as f:
            txt = " ".join(l.split("#")[0] for l in f)
    except FileNotFoundError:
        return []
    return [b.strip().upper() for b in txt.split() if b.strip()]


def _lecture(b, p):
    """État TRD-DIV (Heikin Ashi) de la dernière bougie fermée + séries utiles."""
    if not b:
        return None
    _, _, _, c = ind.heikin_ashi(b["o"], b["h"], b["l"], b["c"])
    r = ind.trendilo(c, **reglages.params_trendilo(p))
    av, rms = r["avpch"], r["rms"]
    if len(av) < 3 or np.isnan(av[-1]) or np.isnan(av[-2]) or np.isnan(rms[-1]):
        return None
    etat_ = "vert" if r["bas"][-1] else ("rouge" if r["haut"][-1] else None)
    sq = "blanc" if r["serre"][-1] else ("bleu" if r["pince"][-1] else None)
    i_debut, debut = None, None
    if etat_:
        serie = r["bas"] if etat_ == "vert" else r["haut"]
        i = len(serie) - 1
        while i > 0 and serie[i - 1]:
            i -= 1
        i_debut, debut = i, int(b["t"][i] // 1000)
    dernier, dernier_ts = etat_, None           # V3.13 : dernière couleur prise (bougies fermées)
    if not etat_:
        i = len(av) - 1
        while i >= 0 and not (r["bas"][i] or r["haut"][i]):
            i -= 1
        if i >= 0:
            dernier, dernier_ts = ("vert" if r["bas"][i] else "rouge"), int(b["t"][i] // 1000)
    return {"etat": etat_, "debut": debut, "i_debut": i_debut, "avpch": float(av[-1]), "rms": float(rms[-1]),
            "dernier": dernier, "dernier_ts": dernier_ts,
            "pente": float(av[-1] - av[-2]), "squeeze": sq, "bandes": "jaune" if r["referme"][-1] else "mauve",
            "serre": r["serre"], "pince": r["pince"]}


def _avantage_speed(lec, couleur, n):
    """V3.09 : speed squeeze (mauve) pendant la couleur ou dans les n bougies avant — peu importe les bandes."""
    if not lec or lec["etat"] != couleur or lec["i_debut"] is None:
        return False
    return bool(np.any(lec["pince"][max(0, lec["i_debut"] - n):]))


def _mso_1h(b1, lissage, seuil):
    """V3.03 : pente MSO 1H comme VP V2.14 — MSO COURT TERME (HA 1H), retournement quand le MSO
    s'éloigne de plus de `seuil` points du dernier sommet (en hausse) / creux (en baisse).
    Retourne (valeur, direction +1/-1/0, niveau de bascule). Bougies 1H fermées seulement."""
    o, h, l, c = ind.heikin_ashi(b1["o"], b1["h"], b1["l"], b1["c"])
    m = ind.mso_court(h, l, c, lissage)
    if len(m) < 2 or np.isnan(m[-1]):
        return np.nan, np.nan, np.nan
    d, e, _ = ind.pente_hysteresis(m, seuil)
    bascule = e - seuil if d > 0 else (e + seuil if d < 0 else np.nan)   # niveau où la pente se retournera
    return float(m[-1]), float(d), float(bascule)


def _retournement(m, sens):
    """↺ Retournement probable : touche BB 4H puis close dedans (6 dernières bougies 4H), bon sens."""
    bb = m.get("bb")
    return bool(bb and bb["dedans"] and bb["sens"] == sens)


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


def _daily(toks, R, maintenant):
    """Lectures TRD-DIV daily depuis le cache data/daily_cache.json ; rafraîchit au plus DAILY_PAR_SCAN tokens
    dont la dernière bougie daily fermée a changé (ou dont les réglages daily ont changé)."""
    cache = etat.lire("daily_cache.json", {})
    cle_reg = repr(sorted(R["trd_1d"].items()))
    if cache.get("_reg") != cle_reg:
        cache = {"_reg": cle_reg}
    derniere = (int(maintenant) // 86400) * 86400 - 86400        # ouverture de la dernière daily fermée (UTC)
    a_faire = [t["symbol"] for t in toks if cache.get(t["symbol"], {}).get("t", 0) < derniere]
    a_faire.sort(key=lambda s: cache.get(s, {}).get("t", 0))     # les plus en retard (ou absents) d'abord
    lot = a_faire[:DAILY_PAR_SCAN]
    if lot:
        bd = donnees.charger_daily(lot, nom=config.V2_PLATEFORME, limite=NB_BOUGIES_1D)
        for sym, b in bd.items():
            lec = _lecture(b, R["trd_1d"])
            cache[sym] = {"t": int(b["t"][-1] // 1000),
                          "lect": None if lec is None else {k: v for k, v in lec.items() if k not in ("serre", "pince", "i_debut")}}
    print(f"[v3] daily : {len(lot)} rafraîchis ce scan, {max(0, len(a_faire) - len(lot))} en attente du prochain lot")
    etat.ecrire("daily_cache.json", cache)
    return {s: v.get("lect") for s, v in cache.items() if s != "_reg"}


def _lectures(t, R, daily):
    b = t["b"]
    t4 = _lecture(b["4h"], R["trd_4h"])
    t1 = _lecture(b["1h"], R["trd_1h"])
    td = daily.get(t["symbol"])
    mso1, mso1_pente, mso1_ext = _mso_1h(b["1h"], R["mso_1h"]["lissage"], R["mso_1h"]["seuil"])
    t["lect"] = {"t4": t4, "t1": t1, "td": td, "mso1": mso1, "mso1_pente": mso1_pente, "mso1_ext": mso1_ext}
    return t["lect"]


def _hors_zone_mso(t, couleur):
    """MSO 4H en surachat (pour un LONG) / survente (pour un SHORT) → annule le prospect (V3.01)."""
    v = t["m"].get("mso4h", np.nan)
    if v is None or np.isnan(v):
        return None
    if couleur == "vert" and v >= config.MSO_SURACHAT:
        return f"MSO 4H en surachat ({v:.0f})"
    if couleur == "rouge" and v <= config.MSO_SURVENTE:
        return f"MSO 4H en survente ({v:.0f})"
    return None


def _classer(t, R, suivi=None):
    """Règles V3.00/V3.01/V3.11 → dict (dans le carnet) ou None (hors carnet).
    suivi = sens ('long'/'short') si le token est déjà dans un carnet, sinon None."""
    L = t["lect"]
    t4, t1, td, mso1, mp = L["t4"], L["t1"], L["td"], L["mso1"], L["mso1_pente"]
    if not t4 or not t1:
        return None
    exception, zero = False, False
    if t4["etat"]:
        couleur = t4["etat"]
    elif suivi:                                    # V3.01 : 4H revenu neutre → on garde (rebond ligne zéro)
        couleur, zero = ("vert" if suivi == "long" else "rouge"), True
        if t4.get("dernier") and t4["dernier"] != couleur:   # V3.13 : passé à la couleur opposée entre-temps
            couleur = t4["dernier"]                           # → il change de côté (jaune → bleu = SHORT)
    elif t1["squeeze"] == "bleu" and t1["etat"] and not np.isnan(mp) and \
            (mp > 0 if t1["etat"] == "vert" else mp < 0):
        couleur, exception = t1["etat"], True
    else:
        return None
    if _hors_zone_mso(t, couleur):
        return None
    sens = "long" if couleur == "vert" else "short"
    signe = 1.0 if sens == "long" else -1.0
    haut = "vers le haut" if sens == "long" else "vers le bas"
    # V3.11 : le 4H donne la couleur, la pente MSO 1H donne le GO. Exception (4H sans couleur : simple
    # touche de bande ou rebond ligne zéro) : 1H en speed squeeze + 1H de la couleur + pente MSO 1H.
    sans_couleur_4h = exception or zero
    c_1h = (t1["squeeze"] == "bleu" and t1["etat"] == couleur) if sans_couleur_4h else True
    c_mso = not np.isnan(mp) and signe * mp > 0
    tight = t1["squeeze"] == "blanc"
    tight1 = tight and not (t1["bandes"] == "jaune" and t1["etat"] == couleur)
    nb4 = R.get("tight_4h_bougies", 6)                      # V3.02 : tight squeeze 4H (≤ N bougies) + bandes jaunes
    tight4 = t4["bandes"] == "jaune" and bool(np.any(t4["serre"][-(nb4 + 1):]))
    tight_bloque = tight1 or tight4
    tight_tf = "4H + 1H" if (tight1 and tight4) else ("4H" if tight4 else ("1H" if tight1 else None))
    # V3.09 : MARCHE SUR LA BANDE (définition c) — continuation, pas de revirement
    marche = (not np.isnan(mp) and signe * mp < 0) and signe * t4["pente"] < 0 and t4["bandes"] == "mauve"
    pret = c_1h and c_mso and not tight_bloque and not marche
    manque = ["4H revenu à la ligne zéro"] if zero else []
    if not c_1h:
        manque.append(f"4H sans couleur : attend speed squeeze 1H + 1H {COUL_NOM[couleur]} + pente MSO 1H {'↑' if sens == 'long' else '↓'}")
    if not c_mso:
        manque.append(f"attend la pente MSO 1H {'↑' if sens == 'long' else '↓'}")
    if marche:
        manque.append("MARCHE SUR LA BANDE : continuation, pas de revirement")
    if tight4:
        manque.append("TIGHT SQUEEZE 4H : attendre l’ouverture des bandes (vertes)")
    if tight1:
        manque.append("TIGHT SQUEEZE 1H : fort mouvement à venir, mauvais moment pour entrer")
    big = False   # V3.08 : BIG PUMP / BIG DUMP retirés (demande de Dave 13-12)
    n = R["avantage_blanc_bougies"]
    av4 = _avantage_speed(t4, couleur, n)
    av1 = _avantage_speed(t1, couleur, n)
    surveiller = t4["squeeze"] == "blanc" or t1["squeeze"] == "blanc"     # V3.09 : tight squeeze = à surveiller
    etat_ = "pret" if pret else ("tight" if tight_bloque else ("marche" if marche else "attente"))
    groupe = 1 if pret else 6 if tight_bloque else 5 if marche else 2 if av4 else 3 if av1 else 4
    if exception:
        force = "speed squeeze 1H"
    elif zero:
        force = "4H ligne zéro"
    else:
        force = "4H+1H" if t1["etat"] == couleur else "4H"
    return {"token": t, "sens": sens, "couleur": couleur, "exception": exception, "force": force,
            "debut": (t1 if exception else t4)["debut"], "t4": t4, "t1": t1, "td": td, "mso1": mso1,
            "mso1_pente": mp, "mso1_ext": L.get("mso1_ext", np.nan), "etat": etat_, "big": big, "av4": av4, "av1": av1, "groupe": groupe, "surveiller": surveiller,
            "bandes4": t4["bandes"], "bandes1": t1["bandes"],
            "manque": manque, "c_1h": c_1h, "c_mso": c_mso, "tight": tight, "tight_tf": tight_tf, "zero": zero,
            "retournement": _retournement(t["m"], sens)}


def _sq_label(x):
    """Groupe de squeeze pour la feuille de match."""
    v = (x["t4"]["squeeze"], x["t1"]["squeeze"])
    return "tight squeeze" if "blanc" in v else ("speed squeeze" if "bleu" in v else "sans squeeze")


def _raison_sortie(t, sens):
    """Pourquoi un token suivi n'est plus dans le carnet (V3.01)."""
    if t is None:
        return "données BloFin absentes à ce scan"
    L = t.get("lect") or {}
    t4 = L.get("t4")
    couleur = "vert" if sens == "long" else "rouge"
    if t4 and t4["etat"] and t4["etat"] != couleur:
        return f"avpch 4H devenu {COUL_NOM.get(t4['etat'], t4['etat'])}"
    if t4 and not t4["etat"] and t4.get("dernier") and t4["dernier"] != couleur:
        h = dt.datetime.fromtimestamp(t4["dernier_ts"], TZ).strftime("bougie 4H de %H:%M le %d") if t4.get("dernier_ts") else ""
        return f"avpch 4H passé au {COUL_NOM.get(t4['dernier'], t4['dernier'])} ({h})"
    r = _hors_zone_mso(t, couleur)
    return r or "conditions d’entrée perdues"


def _chronologie(nom_liste, classes, par_sym, maintenant, membres=None):
    """Historique d'une liste : numéro fixe, états, groupes, squeezes, fil d'événements 24 h.
    Retourne (lignes « Sortie » à afficher, événements)."""
    fichier = f"carnet_v2_{nom_liste}.json"
    hist = etat.lire(fichier, {})
    meta = hist.pop("_meta", None) or {"seq": 0, "evts": []}
    migration = meta.get("v") != 3                 # 1er scan V3 : on garde les numéros, sans bruit
    meta["v"] = 3
    evts = meta.setdefault("evts", [])
    if migration:
        meta["evts"] = evts = []                    # les événements V2 (Marche, squeeze lent…) n'ont plus de sens
        cur = {x["token"]["symbol"]: x["sens"] for x in classes}
        hist = {k: v for k, v in hist.items() if cur.get(k) == v.get("sens") and v.get("phase") != "sortie"}

    def evt(h, base, typ, txt):
        evts.append({"ts": maintenant, "num": h["num"], "base": base, "sens": h["sens"], "type": typ, "txt": txt})

    vus = set()
    for x in sorted(classes, key=lambda x: x["debut"] or maintenant):
        sym, base = x["token"]["symbol"], x["token"]["base"]
        vus.add(sym)
        h = hist.get(sym)
        if h and h["sens"] != x["sens"] and h["phase"] != "sortie" and not migration:   # V3.01 : couleur 4H inversée
            raison = _raison_sortie(x["token"], h["sens"])
            h["phase"], h["phase_ts"], h["raison"] = "sortie", maintenant, raison
            h["histo"] = (h["histo"] + [["sortie", maintenant]])[-30:]
            evt(h, base, "sortie", f"→ Sortie ({raison})")
            hist[sym + "|s"] = h
        nouveau = not h or h["sens"] != x["sens"] or h["phase"] == "sortie"
        if nouveau:
            ent = min(x["debut"] or maintenant, maintenant)
            meta["seq"] += 1
            h = {"sens": x["sens"], "entree_ts": ent, "phase": None, "phase_ts": ent,
                 "histo": [], "num": meta["seq"], "sq4": x["t4"]["squeeze"], "sq1": x["t1"]["squeeze"],
                 "groupe": x["groupe"], "big": x["big"]}
            if not migration:
                evt(h, base, "entree", f"entre en {'LONG' if x['sens'] == 'long' else 'SHORT'}"
                    + (" (speed squeeze 1H)" if x["exception"] else ""))
        phase = x["etat"]
        if phase != h["phase"]:
            if h["phase"] is not None and not migration and not nouveau:
                evt(h, base, "phase", f"→ {ETAT_NOM[phase]}")
            if h["phase"] is None:
                ts_ph = h["entree_ts"] if phase == "attente" else maintenant
            else:
                ts_ph = maintenant
            h["phase"], h["phase_ts"] = phase, ts_ph
            h["histo"] = (h["histo"] + [[phase, ts_ph]])[-30:]
        if x["big"] and not h.get("big") and not migration:
            evt(h, base, "big", "BIG PUMP (daily + 4H + 1H verts)" if x["couleur"] == "vert"
                else "BIG DUMP (daily + 4H + 1H rouges)")
        h["big"] = x["big"]
        if x["groupe"] != h.get("groupe") and x["groupe"] in (2, 3) and not migration:
            evt(h, base, "groupe", f"→ {GROUPE_NOM[x['groupe']]}")
        h["groupe"] = x["groupe"]
        for tf, cle, lec in (("4H", "sq4", x["t4"]), ("1H", "sq1", x["t1"])):
            sq = lec["squeeze"]
            if sq and sq != h.get(cle) and not migration:
                evt(h, base, "sq_" + sq, f"{SQ_NOM[sq]} {tf}")
            h[cle] = sq
        hist[sym] = h
        x.update(phase=phase, phase_ts=h["phase_ts"], entree_ts=h["entree_ts"], histo=h["histo"], num=h["num"])
    sorties = []
    for cle in list(hist):
        if cle in vus:
            continue
        sym = cle.split("|")[0]
        h = hist[cle]
        t = par_sym.get(sym)
        if membres is not None and sym not in membres:     # V3.10 : sorti du top (roulement) → retiré sans bruit
            del hist[cle]
            continue
        if h["phase"] != "sortie":
            raison = _raison_sortie(t, h["sens"])
            h["phase"], h["phase_ts"], h["raison"] = "sortie", maintenant, raison
            h["histo"] = (h["histo"] + [["sortie", maintenant]])[-30:]
            evt(h, t["base"] if t else sym.split("/")[0], "sortie", f"→ Sortie ({raison})")
        if maintenant - h["phase_ts"] > SORTIE_H * 3600:
            del hist[cle]
            continue
        if t is not None:
            sorties.append({"token": t, "sens": h["sens"], "phase": "sortie", "etat": "sortie", "groupe": 9,
                            "phase_ts": h["phase_ts"], "entree_ts": h["entree_ts"], "histo": h["histo"],
                            "sortie": True, "num": h["num"], "raison": h.get("raison", "")})
    meta["evts"] = [e_ for e_ in evts if maintenant - e_["ts"] <= EVENEMENTS_H * 3600][-400:]
    hist["_meta"] = meta
    etat.ecrire(fichier, hist)
    return sorties, meta["evts"]


def _debut_journee_20h(maintenant):
    """Dernier passage de 20:00 à Toronto (timestamp)."""
    n = dt.datetime.fromtimestamp(maintenant, TZ)
    d = n.replace(hour=20, minute=0, second=0, microsecond=0)
    if n < d:
        d -= dt.timedelta(days=1)
    return int(d.timestamp())


def _top24(toks_reel, carnet_par_sym, maintenant, n=10):
    """Top 10 gainers / losers 24 h, cumulés depuis 20:00 (Toronto), remis à zéro à 20:00."""
    debut = _debut_journee_20h(maintenant)
    st = etat.lire("top24.json", {})
    if st.get("debut") != debut:
        st = {"debut": debut, "g": {}, "p": {}}
    valides = [t for t in toks_reel if t["pct24"] is not None and not np.isnan(t["pct24"])]
    g_now = [t for t in sorted(valides, key=lambda t: -t["pct24"]) if t["pct24"] > 0][:n]
    p_now = [t for t in sorted(valides, key=lambda t: t["pct24"]) if t["pct24"] < 0][:n]
    par_sym = {t["symbol"]: t for t in toks_reel}
    res = {}
    for cle, now in (("g", g_now), ("p", p_now)):
        d = st[cle]
        rangs = {t["symbol"]: i + 1 for i, t in enumerate(now)}
        for t in now:
            e = d.setdefault(t["symbol"], {"entree_ts": maintenant, "meilleur_rang": rangs[t["symbol"]]})
            e["meilleur_rang"] = min(e["meilleur_rang"], rangs[t["symbol"]])
        lignes = []
        for sym, e in d.items():
            t = par_sym.get(sym)
            if t is None:
                continue
            lignes.append({"token": t, "rang": rangs.get(sym), "entree_ts": e["entree_ts"],
                           "meilleur_rang": e["meilleur_rang"], "carnet": carnet_par_sym.get(sym)})
        lignes.sort(key=lambda x: (x["rang"] is None, x["rang"] or 0, x["entree_ts"]))
        res[cle] = lignes
    etat.ecrire("top24.json", st)
    res["debut"] = debut
    return res


JOURS_TOP = ("24", "48", "72")


def _tops(nom, toks_liste, maintenant, n=10):
    """V3.10 : Top 10 gainers + Top 10 losers 24 h d'une liste, cumulés jusqu'à 20:00 (Toronto).
    À chaque 20:00 : 24 h → 48 h → 72 h → retiré. Retourne {"24": {sym: info}, "48": {...}, "72": {...}}."""
    debut = _debut_journee_20h(maintenant)
    fichier = f"tops_{nom}.json"
    st = etat.lire(fichier, None)
    if st is None:
        st = {"debut": debut, "jours": [{}, {}, {}]}
        if nom == "reel":                            # reprise du top 24 h déjà cumulé (section V3.00)
            vieux = etat.lire("top24.json", {})
            if vieux.get("debut") == debut:
                for cle in ("g", "p"):
                    for sym, e in vieux.get(cle, {}).items():
                        st["jours"][0][sym] = {"cote": cle, "entree_ts": e["entree_ts"], "meilleur_rang": e["meilleur_rang"]}
    if st["debut"] != debut:
        decal = max(1, round((debut - st["debut"]) / 86400))
        st["jours"] = ([{}] * min(decal, 3) + st["jours"])[:3]
        st["jours"] = [dict(j) for j in st["jours"]]
        st["debut"] = debut
    valides = [t for t in toks_liste if t["pct24"] is not None and not np.isnan(t["pct24"])]
    g_now = [t for t in sorted(valides, key=lambda t: -t["pct24"]) if t["pct24"] > 0][:n]
    p_now = [t for t in sorted(valides, key=lambda t: t["pct24"]) if t["pct24"] < 0][:n]
    j0 = st["jours"][0]
    for cle, now in (("g", g_now), ("p", p_now)):
        for i, t in enumerate(now):
            e = j0.setdefault(t["symbol"], {"cote": cle, "entree_ts": maintenant, "meilleur_rang": i + 1})
            e["meilleur_rang"] = min(e["meilleur_rang"], i + 1)
    etat.ecrire(fichier, st)
    rang_now = {t["symbol"]: ("g", i + 1) for i, t in enumerate(g_now)}
    rang_now.update({t["symbol"]: ("p", i + 1) for i, t in enumerate(p_now)})
    return {k: st["jours"][i] for i, k in enumerate(JOURS_TOP)}, rang_now, debut


def scanner(me, sect, funding_par_base, oi_connus, maintenant):
    R = reglages.charger()
    config.MSO_LISSAGE = R["mso_4h"]["lissage"]      # MSO 4H du score (analyse.analyser)
    listes = {k: lire_liste(f) for k, f in config.V2_LISTES.items()}
    bases = sorted(set().union(*listes.values()) | {"BTC"}) if listes else []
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
    print(f"[v3] météo liste : {pos} ▲ / {neg} ▼ → {sens_m} · réglages {'modifiés' if R['modifie'] else 'par défaut'}")
    bougies = donnees.charger_bougies([t["symbol"] for t in toks], nom=config.V2_PLATEFORME,
                                      nb_1h=config.V2_NB_BOUGIES_1H)
    daily = _daily([t for t in toks if t["symbol"] in bougies], R, maintenant)
    ok = []
    for t in toks:
        b = bougies.get(t["symbol"])
        if not b:
            continue
        try:
            t["b"] = b
            t["m"] = analyse.analyser(b)
            if np.isnan(t["last"]):
                t["last"] = float(b["1h"]["c"][-1])
            _lectures(t, R, daily)
        except Exception as ex:
            print(f"[v3] {t['symbol']} : {ex}")
            continue
        ok.append(t)
    par_sym = {t["symbol"]: t for t in ok}
    oi24 = dict(oi_connus)
    grilles = {}
    for nom, membres_l in listes.items():          # V3.10 : chaque liste → sections Top 24 h / 48 h / 72 h
        m = {b.upper() for b in membres_l}
        toks_l = [t for t in ok if t["base"].upper() in m]
        jours, rang_now, debut = _tops(nom, toks_l, maintenant)
        for jour in JOURS_TOP:
            sec = f"{nom}_{jour}"
            top = jours[jour]
            membres = set(top)
            suivis = {k: v["sens"] for k, v in etat.lire(f"carnet_v2_{sec}.json", {}).items()
                      if k != "_meta" and "|" not in k and v.get("phase") != "sortie"}
            sel, hors = [], []
            for sym in membres:
                t = par_sym.get(sym)
                if t is None:
                    continue
                try:
                    x = _classer(t, R, suivis.get(sym))
                except Exception as ex:
                    print(f"[v3] {sym} : {ex}")
                    continue
                if x:
                    sel.append(x)
                else:
                    hors.append(t)
            manque = sorted({x["token"]["symbol"] for x in sel} - set(oi24))
            if manque:
                oi24.update(donnees.variation_oi_24h(manque))
            for x in sel:
                x["score"] = score.noter(x["sens"], x["retournement"], x["token"], me, oi24.get(x["token"]["symbol"]),
                                         libelle="retournement probable")
                x["sq"] = _sq_label(x)
            sorties, evts = _chronologie(sec, sel, par_sym, maintenant, membres)
            en_sortie = {x["token"]["symbol"] for x in sorties}
            for x in sel + sorties:
                info = top.get(x["token"]["symbol"], {})
                x["top"] = {"cote": info.get("cote"), "meilleur_rang": info.get("meilleur_rang"),
                            "rang": rang_now.get(x["token"]["symbol"], (None, None))[1] if jour == "24" else None}
            g = {"evts": evts, "jour": jour, "liste": nom, "debut": debut}
            for sens in ("long", "short"):
                g[sens] = sorted([x for x in sel + sorties if x["sens"] == sens], key=lambda x: (x["groupe"], x["num"]))
            g["hors"] = sorted([{"token": t, "top": top.get(t["symbol"], {})} for t in hors if t["symbol"] not in en_sortie],
                               key=lambda h: -abs(h["token"]["pct24"]) if not np.isnan(h["token"]["pct24"]) else 0)
            g["nb"] = len(membres)
            g["ok"] = len(sel) + len(hors)
            g["nb_liste"] = len(membres_l)
            g["ok_liste"] = len(toks_l)
            g["manquants"] = sorted(m - {t["base"].upper() for t in toks_l})
            grilles[sec] = g
            print(f"[v3:{sec}] top {len(membres)} · LONG {len(g['long'])} · SHORT {len(g['short'])} · hors zone {len(g['hors'])} · "
                  f"prêts {sum(1 for s_ in ('long', 'short') for x in g[s_] if x.get('etat') == 'pret')}")
    top = None
    btc = next((t for t in ok if t["base"].upper() == "BTC"), None)
    return {"ok": ok, "par_sym": par_sym, "grilles": grilles, "meteo": meteo_liste, "top24": top,
            "btc": btc, "reglages": R}

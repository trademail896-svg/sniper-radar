"""
SNIPER RADAR V3 — Carnet des prospects TRD-DIV V2.15 (spec validée Dave 12-12-2026)
====================================================================================
Tokens : watchlists TradingView « blofin » (réel) et « blofindemo » (démo), données BloFin.
TRD-DIV sur bougies Heikin Ashi en 1H, 4H et daily (réglages du menu ⚙ : data/reglages.json).
TIGHT squeeze (blanc) = RMS < X % de sa moyenne · SPEED squeeze (mauve) = pincement rapide.
Couleurs affichées (V3.08) : attend LONG = jaune, attend SHORT = bleu, bandes ouvertes = vert, bandes qui se referment = rouge.
Les clés internes restent « vert » (LONG) / « rouge » (SHORT) / « mauve » (ouvertes) / « jaune » (se referment).

RÈGLES V3.15 (spec validée Dave 23-12-2026)
- Le 4H donne le côté, la pente MSO 1H court terme donne le GO (PRÊT).
    4H jaune + MSO 4H court terme plat ou ↑ → LONG  · 4H jaune + MSO 4H ↓ → SHORT « avant revirement »
    4H bleu  + MSO 4H court terme plat ou ↓ → SHORT · 4H bleu  + MSO 4H ↑ → LONG  « avant revirement »
  « Plat » = moins de N points (3) sur la dernière bougie 4H. MSO collé au plancher (0) ou au plafond (100)
  = nouveaux creux / sommets à chaque bougie : c'est une chute / hausse qui continue, pas du plat.
- REBOND LIGNE ZÉRO 4H : l'avpch 4H touche zéro (± 10 % de la bande RMS) et repart d'où il vient. Passe avant la
  couleur. Valide 6 bougies 4H ou jusqu'à ce que l'avpch traverse zéro.
- 4H sans couleur et sans rebond : le token garde sa dernière couleur ; PRÊT seulement avec speed squeeze 1H + couleur 1H.
- Tight squeeze 4H, daily, 15 min : ne bloque rien. Tight squeeze 1H : bloque seulement « avant revirement ».
- Retirés : MARCHE SUR LA BANDE, blocages tight 4H, BIG PUMP / DUMP.
Groupes : rebond PRÊT · couleur PRÊT · avant revirement PRÊT · speed 4H · speed 1H · en attente · tight 1H · sorties.
Top : cumul de la journée, affichage limité aux 10 meilleurs / 10 pires + PRÊT + avantage speed ; 48 h / 72 h figés à 20:00.
"""
import datetime as dt
import os
from zoneinfo import ZoneInfo

import numpy as np

from . import analyse, config, donnees, etat, reglages, score
from . import indicateurs as ind

TZ = ZoneInfo("America/Toronto")
SORTIE_H = 4
MSO_COLLE = 3.0               # V3.15 : MSO 4H à moins de 3 points de 0 ou de 100 = collé
NB_BOUGIES_15M = 300
EVENEMENTS_H = 24
NB_BOUGIES_1D = 300
DAILY_PAR_SCAN = 120          # le daily ne change qu'une fois par jour : cache + rafraîchissement par lots
ETAT_NOM = {"pret": "PRÊT", "attente": "EN ATTENTE", "tight": "TIGHT SQUEEZE 1H", "sortie": "Sortie"}
COUL_NOM = {"vert": "jaune", "rouge": "bleu"}   # V3.08 : noms affichés = couleurs TRD-DIV de Dave (clés internes inchangées)
GROUPE_NOM = {1: "REBOND LIGNE ZÉRO PRÊT", 2: "PRÊT", 3: "AVANT REVIREMENT PRÊT", 4: "avantage speed squeeze 4H",
              5: "avantage speed squeeze 1H", 6: "en attente", 7: "TIGHT SQUEEZE 1H", 9: "sortie"}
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
    # V3.15 : depuis quand dure le tight squeeze, ou quand il a fini (fermeture de la 1re bougie hors squeeze)
    serre, tf_s = r["serre"], int((b["t"][-1] - b["t"][-2]) // 1000)
    k = len(serre) - 1
    while k >= 0 and bool(serre[k]) == bool(serre[-1]):
        k -= 1
    tight_n = len(serre) - 1 - k if serre[-1] else 0
    tight_ts = int(b["t"][k + 1] // 1000) if serre[-1] else None
    tight_fin = int(b["t"][k + 1] // 1000) + tf_s if (not serre[-1] and k >= 0) else None
    return {"serie_av": av, "serie_rms": rms, "ts": b["t"], "tight_n": tight_n, "tight_ts": tight_ts, "tight_fin": tight_fin,
            "etat": etat_, "debut": debut, "i_debut": i_debut, "avpch": float(av[-1]), "rms": float(rms[-1]),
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


def _mso_4h_dir(b4, lissage, plat):
    """V3.15 : direction du MSO 4H court terme sur la dernière bougie fermée → (valeur, écart, direction +1/0/-1).
    Moins de `plat` points = plat (0), sauf collé au plancher / plafond : le prix fait un nouveau creux / sommet
    à chaque bougie (le MSO ne peut pas aller plus loin), donc la chute / la hausse continue."""
    _, h, l, c = ind.heikin_ashi(b4["o"], b4["h"], b4["l"], b4["c"])
    m = ind.mso_court(h, l, c, lissage)
    if len(m) < 2 or np.isnan(m[-1]) or np.isnan(m[-2]):
        return np.nan, np.nan, 0
    d = float(m[-1] - m[-2])
    if d >= plat and d > 0:
        sens = 1
    elif d <= -plat and d < 0:
        sens = -1
    else:
        sens = -1 if m[-1] <= MSO_COLLE else (1 if m[-1] >= 100.0 - MSO_COLLE else 0)
    return float(m[-1]), d, sens


def _rebond_zero(lec, tol_pct, valide):
    """V3.15 : rebond de l'avpch sur la ligne zéro. Retourne {"couleur", "ts", "age"} ou None.
    SHORT : l'avpch vient d'en bas, arrive à ± tol_pct % de la bande autour de zéro, puis une bougie fermée le voit
    redescendre. Annulé s'il traverse zéro ensuite, s'il refait un sommet, ou après `valide` bougies. LONG : miroir."""
    av, rms, n = lec["serie_av"], lec["serie_rms"], len(lec["serie_av"])
    tol = tol_pct / 100.0 * rms
    for i in range(n - 1, max(2, n - 1 - valide), -1):          # i = bougie du retournement, la plus récente d'abord
        j = i - 1                                               # j = bougie du contact
        if np.isnan(av[j - 1]) or np.isnan(tol[j - 1]) or abs(av[j]) > tol[j]:
            continue
        for couleur, s in (("rouge", 1.0), ("vert", -1.0)):      # rouge = SHORT (vient d'en bas)
            if not (s * av[j] > s * av[j - 1] and s * av[i] < s * av[j]):
                continue
            k = j - 1
            while k > 0 and not np.isnan(tol[k]) and abs(av[k]) <= tol[k]:
                k -= 1
            if np.isnan(tol[k]) or not s * av[k] < 0:            # ne venait pas du bon côté
                continue
            suite = s * av[i:]
            if np.any(suite > tol[i:]) or np.any(suite >= s * av[j]):   # a traversé zéro ou refait un sommet
                continue
            return {"couleur": couleur, "ts": int(lec["ts"][i] // 1000), "age": n - 1 - i}
    return None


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


_SERIES = ("serre", "pince", "i_debut", "serie_av", "serie_rms", "ts")     # pas gardées dans le cache daily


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
                          "lect": None if lec is None else {k: v for k, v in lec.items() if k not in _SERIES}}
    print(f"[v3] daily : {len(lot)} rafraîchis ce scan, {max(0, len(a_faire) - len(lot))} en attente du prochain lot")
    etat.ecrire("daily_cache.json", cache)
    return {s: v.get("lect") for s, v in cache.items() if s != "_reg"}


def _lectures(t, R, daily):
    b = t["b"]
    t4 = _lecture(b["4h"], R["trd_4h"])
    t1 = _lecture(b["1h"], R["trd_1h"])
    td = daily.get(t["symbol"])
    mso1, mso1_pente, mso1_ext = _mso_1h(b["1h"], R["mso_1h"]["lissage"], R["mso_1h"]["seuil"])
    mso4, mso4_d, mso4_dir = _mso_4h_dir(b["4h"], R["mso_4h"]["lissage"], R["mso_4h"]["seuil_plat"])
    rebond = _rebond_zero(t4, R["rebond_4h"]["tol_pct"], R["rebond_4h"]["valide"]) if t4 else None
    t15 = _lecture(b["15m"], R["trd_15m"]) if b.get("15m") else None
    t["lect"] = {"mso4": mso4, "mso4_d": mso4_d, "mso4_dir": mso4_dir, "rebond": rebond, "t15": t15, "t4": t4, "t1": t1, "td": td, "mso1": mso1, "mso1_pente": mso1_pente, "mso1_ext": mso1_ext}
    return t["lect"]


def _classer(t, R, suivi=None):
    """Règles V3.15 → dict (dans le carnet) ou None (hors carnet).
    suivi = sens ('long'/'short') si le token est déjà dans un carnet, sinon None."""
    L = t["lect"]
    t4, t1, td, mso1, mp = L["t4"], L["t1"], L["td"], L["mso1"], L["mso1_pente"]
    if not t4 or not t1:
        return None
    oppose = {"vert": "rouge", "rouge": "vert"}
    reb, d4 = L["rebond"], L["mso4_dir"]
    if reb:                                        # 1. rebond ligne zéro 4H : passe avant la couleur
        type_, couleur = "rebond", reb["couleur"]
    elif t4["etat"]:                               # 2. couleur 4H + MSO 4H court terme
        contre = d4 < 0 if t4["etat"] == "vert" else d4 > 0
        type_, couleur = ("avant", oppose[t4["etat"]]) if contre else ("couleur", t4["etat"])
    elif suivi:                                    # 3. 4H sans couleur, déjà suivi : garde sa dernière couleur
        type_, couleur = "zero", t4.get("dernier") or ("vert" if suivi == "long" else "rouge")
    elif t1["squeeze"] == "bleu" and t1["etat"] and not np.isnan(mp) and \
            (mp > 0 if t1["etat"] == "vert" else mp < 0):
        type_, couleur = "exception", t1["etat"]    # 4. touche de bande : speed squeeze 1H + couleur 1H + MSO 1H
    else:
        return None
    sens = "long" if couleur == "vert" else "short"
    signe = 1.0 if sens == "long" else -1.0
    fl = "↑" if sens == "long" else "↓"
    c_1h = (t1["squeeze"] == "bleu" and t1["etat"] == couleur) if type_ in ("zero", "exception") else True
    c_mso = not np.isnan(mp) and signe * mp > 0
    tight = t1["squeeze"] == "blanc"
    bloque = tight and type_ == "avant"            # tight squeeze 1H : seuls la couleur et le rebond 4H sont acceptés
    pret = c_1h and c_mso and not bloque
    manque = ["4H revenu à la ligne zéro"] if type_ == "zero" else []
    if not c_1h:
        manque.append(f"4H sans couleur : attend un rebond 4H, une couleur 4H, ou speed squeeze 1H + 1H {COUL_NOM[couleur]}")
    if bloque:
        manque.append("TIGHT SQUEEZE 1H : seuls la couleur 4H et le rebond 4H sont acceptés")
    if not c_mso:
        manque.append(f"attend la pente MSO 1H {fl}")
    n = R["avantage_blanc_bougies"]
    av4, av1 = _avantage_speed(t4, couleur, n), _avantage_speed(t1, couleur, n)
    surveiller = t4["squeeze"] == "blanc" or tight
    etat_ = "pret" if pret else ("tight" if bloque else "attente")
    groupe = {"rebond": 1, "avant": 3}.get(type_, 2) if pret else 7 if bloque else 4 if av4 else 5 if av1 else 6
    force = {"rebond": "rebond ligne zéro", "avant": "avant revirement", "exception": "speed squeeze 1H",
             "zero": "4H ligne zéro"}.get(type_) or ("4H+1H" if t1["etat"] == couleur else "4H")
    debut = reb["ts"] if type_ == "rebond" else (t1 if type_ == "exception" else t4)["debut"]
    return {"token": t, "sens": sens, "couleur": couleur, "type": type_, "exception": type_ == "exception", "force": force,
            "debut": debut, "t4": t4, "t1": t1, "td": td, "t15": L.get("t15"), "rebond": reb,
            "mso1": mso1, "mso1_pente": mp, "mso1_ext": L.get("mso1_ext", np.nan), "mso4": L["mso4"], "mso4_dir": d4,
            "etat": etat_, "av4": av4, "av1": av1, "groupe": groupe, "surveiller": surveiller,
            "bandes4": t4["bandes"], "bandes1": t1["bandes"], "manque": manque, "c_mso": c_mso, "tight": tight,
            "reb_tight": type_ == "rebond" and surveiller, "retournement": _retournement(t["m"], sens)}


def _sq_label(x):
    """Groupe de squeeze pour la feuille de match."""
    v = (x["t4"]["squeeze"], x["t1"]["squeeze"])
    return "tight squeeze" if "blanc" in v else ("speed squeeze" if "bleu" in v else "sans squeeze")


def _raison_sortie(t, sens, x=None):
    """Pourquoi un token suivi quitte son côté (V3.15). x = nouveau classement s'il change de tableau."""
    if t is None:
        return "données BloFin absentes à ce scan"
    L = t.get("lect") or {}
    t4 = L.get("t4")
    if not t4:
        return "données 4H insuffisantes"
    if x:
        fl = "↑" if x["sens"] == "long" else "↓"
        coul = COUL_NOM.get(t4["etat"], "neutre")
        if x["type"] == "rebond":
            return f"rebond ligne zéro 4H {fl}"
        if x["type"] == "avant":
            return f"MSO 4H {fl} pendant que l’avpch 4H est {coul}"
        if x["type"] == "couleur":
            return f"avpch 4H {coul}, MSO 4H plat ou {fl}"
        if x["type"] == "zero" and t4.get("dernier_ts"):
            h = dt.datetime.fromtimestamp(t4["dernier_ts"], TZ).strftime("%H:%M le %d")
            return f"4H revenu à la ligne zéro, dernière couleur {COUL_NOM.get(t4['dernier'])} (bougie 4H de {h})"
    return "conditions d’entrée perdues"


def _chronologie(nom_liste, classes, par_sym, maintenant, membres=None):
    """Historique d'une liste : numéro fixe, états, groupes, squeezes, fil d'événements 24 h.
    Retourne (lignes « Sortie » à afficher, événements)."""
    fichier = f"carnet_v2_{nom_liste}.json"
    hist = etat.lire(fichier, {})
    meta = hist.pop("_meta", None) or {"seq": 0, "evts": []}
    migration = meta.get("v") != 4                 # 1er scan V3.15 : on garde les numéros, sans bruit
    meta["v"] = 4
    evts = meta.setdefault("evts", [])
    if migration:
        meta["evts"] = evts = []                    # les événements des anciennes règles n'ont plus de sens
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
            raison = _raison_sortie(x["token"], h["sens"], x)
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
                 "groupe": x["groupe"]}
            if not migration:
                evt(h, base, "entree", f"entre en {'LONG' if x['sens'] == 'long' else 'SHORT'}"
                    + (f" ({x['force']})" if x["type"] in ("exception", "avant") else ""))
        phase = x["etat"]
        if migration and h["phase"] == "marche":
            h["phase"] = "attente"
        if phase != h["phase"]:
            if h["phase"] is not None and not migration and not nouveau:
                evt(h, base, "phase", f"→ {ETAT_NOM[phase]}")
            if h["phase"] is None:
                ts_ph = h["entree_ts"] if phase == "attente" else maintenant
            else:
                ts_ph = maintenant
            h["phase"], h["phase_ts"] = phase, ts_ph
            h["histo"] = (h["histo"] + [[phase, ts_ph]])[-30:]
        if x["type"] == "rebond" and h.get("rebond") != x["debut"] and not migration:
            evt(h, base, "rebond", "REBOND LIGNE ZÉRO 4H" + (" + TIGHT SQUEEZE" if x["reb_tight"] else ""))
        h["rebond"] = x["debut"] if x["type"] == "rebond" else None
        if x["groupe"] != h.get("groupe") and x["groupe"] in (4, 5) and not migration:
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


JOURS_TOP = ("24", "48", "72")


def _extremes(membres, par_sym, n=10):
    """Les n meilleurs et les n pires d'un ensemble de tokens, selon la variation 24 h actuelle."""
    l = [s for s in membres if s in par_sym and not np.isnan(par_sym[s]["pct24"])]
    l.sort(key=lambda s: -par_sym[s]["pct24"])
    return set(l) if len(l) <= 2 * n else set(l[:n]) | set(l[-n:])


def _limiter(jour, par_sym, n, gardes):
    if not par_sym:
        return jour
    ext = _extremes(jour, par_sym, n)
    return {s: v for s, v in jour.items() if s in ext or s in gardes}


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
    fige = st.get("fige", [False, False, False])
    par_sym = {t["symbol"]: t for t in toks_liste}
    if st["debut"] != debut:
        # V3.15 : au roulement, le top de la journée est figé aux 10 meilleurs / 10 pires (+ ceux qui sont PRÊT)
        prets = {k for k, v in etat.lire(f"carnet_v2_{nom}_24.json", {}).items()
                 if k != "_meta" and "|" not in k and v.get("phase") == "pret"}
        st["jours"][0] = _limiter(st["jours"][0], par_sym, n, prets)
        fige[0] = True
        decal = max(1, round((debut - st["debut"]) / 86400))
        st["jours"] = ([{}] * min(decal, 3) + st["jours"])[:3]
        st["jours"] = [dict(j) for j in st["jours"]]
        fige = ([True] * min(decal, 3) + fige)[:3]
        st["debut"] = debut
    for i in (1, 2):                                 # 1er scan V3.15 : coupe les anciennes listes trop longues
        if not fige[i]:
            st["jours"][i] = _limiter(st["jours"][i], par_sym, n, set())
    st["fige"] = [False, True, True]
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


PALMARES_N = 20


def _var_journee(b1, debut, fin):
    """V3.16 : variation % d'une journée Toronto (20:00 → 20:00) sur bougies 1H fermées.
    Prix à 20:00 = clôture de la bougie 1H qui ouvre à 19:00. None si l'historique ne couvre pas la journée."""
    t = b1["t"] // 1000
    i0 = np.nonzero(t == debut - 3600)[0]
    i1 = np.nonzero(t == fin - 3600)[0]
    if not len(i0) or not len(i1):
        return None
    p0, p1 = float(b1["c"][i0[0]]), float(b1["c"][i1[0]])
    return (p1 / p0 - 1.0) * 100.0 if p0 > 0 else None


def _classement(vals, n):
    """(token, pct) → (n meilleurs, n pires), sans doublon si la liste est courte."""
    vals = sorted(vals, key=lambda v: -v[1])
    k = min(n, len(vals) // 2 + len(vals) % 2)
    meilleurs = vals[:k]
    pires = vals[k:][::-1][:n]
    return meilleurs, pires


def _palmares(toks_l, maintenant, n=PALMARES_N):
    """V3.16 (spec Dave 29-12-2026) : meilleurs / pires selon le % seulement, aucune autre condition.
    live = variation 24 h actuelle (chaque scan) · j24 = journée finie au dernier 20:00 (figée) ·
    j72 = journée finie au 20:00 d'il y a 2 jours (tranche 72 h → 48 h, figée).
    Calculé depuis les bougies 1H fermées : la liste d'une journée ne bouge plus après 20:00."""
    fin0 = _debut_journee_20h(maintenant)
    live = [(t, t["pct24"]) for t in toks_l if t.get("pct24") is not None and not np.isnan(t["pct24"])]
    g, p = _classement(live, n)
    out = {"live": {"g": g, "p": p, "nb": len(live)}}
    for cle, fin in (("j24", fin0), ("j72", fin0 - 2 * 86400)):
        debut = fin - 86400
        vals = []
        for t in toks_l:
            v = _var_journee(t["b"]["1h"], debut, fin)
            if v is not None:
                vals.append((t, v))
        g, p = _classement(vals, n)
        out[cle] = {"g": g, "p": p, "nb": len(vals), "debut": debut, "fin": fin}
    return out


TIGHT_TF = (("1d", "td", "Daily"), ("4h", "t4", "4H"), ("1h", "t1", "1H"), ("15m", "t15", "15 min"))


def _tight_squeeze(toks, R):
    """V3.15 : page TIGHT SQUEEZE. {"sections": {tf: [x triés]}, "hors": [x hors de tout tight squeeze]}"""
    sections = {cle: [] for cle, _, _ in TIGHT_TF}
    hors = []
    for t in toks:
        L = t["lect"]
        t4 = L["t4"] or {}
        dern = t4.get("dernier")
        try:
            x = _classer(t, R, {"vert": "long", "rouge": "short"}.get(dern))
        except Exception as ex:
            print(f"[tight] {t['symbol']} : {ex}")
            continue
        if x is None:                               # 4H neutre qui n'a jamais eu de couleur, ou données trop courtes
            x = {"token": t, "sens": None, "etat": None, "type": None, "manque": ["4H neutre : pas de côté"]}
        x["tfs"] = [nom for cle, k, nom in TIGHT_TF if L.get(k) and L[k]["squeeze"] == "blanc"]
        if x["etat"] == "pret":
            x["rang"] = {"rebond": 1, "avant": 3}.get(x["type"], 2)
        elif x["etat"] == "attente" and x["type"] in ("rebond", "couleur", "avant"):
            x["rang"] = 4                            # il ne manque que le GO du MSO 1H
        else:
            x["rang"] = 5
        pct = t["pct24"]
        x["cle"] = (x["rang"], x["type"] != "rebond", -len(x["tfs"]), -abs(pct) if not np.isnan(pct) else 0, t["base"])
        for cle, k, _ in TIGHT_TF:
            if L.get(k) and L[k]["squeeze"] == "blanc":
                sections[cle].append(x)
        if not x["tfs"]:
            hors.append(x)
    for v in list(sections.values()) + [hors]:
        v.sort(key=lambda x: x["cle"])
    print("[v3:tight] " + " · ".join(f"{nom} {len(sections[cle])}" for cle, _, nom in TIGHT_TF))
    return {"sections": sections, "hors": hors, "nb": len(toks)}


def scanner(me, sect, funding_par_base, oi_connus, maintenant):
    R = reglages.charger()
    config.MSO_LISSAGE = R["mso_4h"]["lissage"]      # lissage du MSO 4H du score (analyse.analyser)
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
    m15 = donnees.charger_15m([s for s in bougies], nom=config.V2_PLATEFORME, limite=NB_BOUGIES_15M)   # V3.15
    ok = []
    for t in toks:
        b = bougies.get(t["symbol"])
        if not b:
            continue
        try:
            b["15m"] = m15.get(t["symbol"])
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
            if jour == "24":                       # V3.15 : 10 meilleurs / 10 pires + PRÊT + avantage speed
                vis = _extremes(membres, par_sym) | {x["token"]["symbol"] for x in sel if x["groupe"] <= 5}
                montres = {par_sym[s]["base"] for s in vis if s in par_sym}
                sel = [x for x in sel if x["token"]["symbol"] in vis]
                sorties = [x for x in sorties if x["token"]["symbol"] in vis]
                hors = [t for t in hors if t["symbol"] in vis]
                evts = [e_ for e_ in evts if e_["base"] in montres]
            g = {"evts": evts, "jour": jour, "liste": nom, "debut": debut}
            for sens in ("long", "short"):
                g[sens] = sorted([x for x in sel + sorties if x["sens"] == sens], key=lambda x: (x["groupe"], not x.get("reb_tight"), x["num"]))
            g["hors"] = sorted([{"token": t, "top": top.get(t["symbol"], {})} for t in hors if t["symbol"] not in en_sortie],
                               key=lambda h: -abs(h["token"]["pct24"]) if not np.isnan(h["token"]["pct24"]) else 0)
            g["cumul"] = len(membres)
            g["nb"] = len({x["token"]["symbol"] for x in sel + sorties} | {t["symbol"] for t in hors})
            g["ok"] = len(sel) + len(hors)
            g["nb_liste"] = len(membres_l)
            g["ok_liste"] = len(toks_l)
            g["manquants"] = sorted(m - {t["base"].upper() for t in toks_l})
            grilles[sec] = g
            print(f"[v3:{sec}] top {len(membres)} · LONG {len(g['long'])} · SHORT {len(g['short'])} · hors zone {len(g['hors'])} · "
                  f"prêts {sum(1 for s_ in ('long', 'short') for x in g[s_] if x.get('etat') == 'pret')}")
    reel_toks = [t for t in ok if t["base"].upper() in reel]
    demo = {b.upper() for b in listes.get("demo", [])}
    demo_toks = [t for t in ok if t["base"].upper() in demo]
    btc = next((t for t in ok if t["base"].upper() == "BTC"), None)
    return {"ok": ok, "par_sym": par_sym, "grilles": grilles, "meteo": meteo_liste, "tight": _tight_squeeze(reel_toks, R),
            "tight_demo": _tight_squeeze(demo_toks, R),                                   # V3.16
            "palmares": {"reel": _palmares(reel_toks, maintenant), "demo": _palmares(demo_toks, maintenant)},
            "nb_liste": {"reel": len(listes.get("reel", [])), "demo": len(demo)},
            "btc": btc, "reglages": R}

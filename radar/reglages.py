"""
Réglages ajustables par Dave depuis le menu ⚙ de la page (V3.00)
================================================================
Le menu écrit data/reglages.json sur GitHub ; le scan suivant le lit ici.
Toute valeur absente ou invalide → valeur par défaut.
"""
import json
import re
import os

from . import config

TRD_DEFAUT = {"smooth": 3, "lookback": 21, "offset": 0.95, "sigma": 6.0, "bmult": 1.1, "blen": 15,
              "blanc_pct": 30.0, "blanc_moy": 100, "bleu_pct": 75.0, "bleu_len": 12, "jaune_bougies": 2}
# V3.09 : défauts = TRD-DIV V2.15 de Dave (13-12) : smooth 3 partout, très serrées 30 %, pincement 75 % / 12

DEFAUTS = {
    "trd_15m": dict(TRD_DEFAUT, bmult=1.1),    # V3.15 : page TIGHT SQUEEZE (départ = réglages 1H)
    "trd_1h": dict(TRD_DEFAUT, bmult=1.1),     # V3.12 : multiplicateurs de bande de Dave (15-12)
    "trd_4h": dict(TRD_DEFAUT, bmult=1.0),
    "trd_1d": dict(TRD_DEFAUT, bmult=0.9),
    "mso_1h": {"lissage": 1, "seuil": 3.0},
    "mso_4h": {"lissage": 1, "seuil_plat": 3.0},      # V3.15 : « plat » = moins de N points sur la dernière bougie 4H
    "rebond_4h": {"tol_pct": 10.0, "valide": 6},      # V3.15 : rebond ligne zéro 4H
    "avantage_blanc_bougies": 6,
    "tv_layout": "uEmTZMZ6",          # V3.04 : mise en page TradingView ouverte par les liens
}

# bornes de sécurité (min, max) pour ne pas casser le scan avec une valeur farfelue
BORNES = {"smooth": (1, 20), "lookback": (2, 200), "offset": (0.0, 1.0), "sigma": (0.1, 50.0), "bmult": (0.1, 10.0),
          "blen": (2, 200), "blanc_pct": (5.0, 100.0), "blanc_moy": (10, 300), "bleu_pct": (5.0, 90.0),
          "bleu_len": (3, 100), "jaune_bougies": (1, 10), "lissage": (1, 20), "seuil": (0.0, 50.0),
          "seuil_plat": (0.0, 50.0), "tol_pct": (1.0, 50.0), "valide": (1, 30)}


def _propre(cle, v, defaut):
    try:
        v = type(defaut)(v)
    except (TypeError, ValueError):
        return defaut
    lo, hi = BORNES.get(cle, (None, None))
    if lo is not None and not (lo <= v <= hi):
        return defaut
    return v


def charger():
    chemin = os.path.join(config.DOSSIER_DATA, "reglages.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        brut = {}
    r = {}
    for k, d in DEFAUTS.items():
        if isinstance(d, str):
            v = str(brut.get(k, d)).strip()
            r[k] = v if re.fullmatch(r"[A-Za-z0-9]{4,20}", v) else d
        elif isinstance(d, dict):
            src = brut.get(k) if isinstance(brut.get(k), dict) else {}
            r[k] = {c: _propre(c, src.get(c, dv), dv) for c, dv in d.items()}
        else:
            try:
                r[k] = max(0, min(50, int(brut.get(k, d))))
            except (TypeError, ValueError):
                r[k] = d
    r["modifie"] = brut != {} and any(r[k] != DEFAUTS[k] for k in DEFAUTS)
    return r


def params_trendilo(p):
    """dict de réglages → arguments de indicateurs.trendilo."""
    return {"smooth": p["smooth"], "lookback": p["lookback"], "offset": p["offset"], "sigma": p["sigma"],
            "bmult": p["bmult"], "blen": p["blen"], "bougies_jaune": p["jaune_bougies"],
            "serre_pct": p["blanc_pct"], "serre_moy": p["blanc_moy"], "pince_pct": p["bleu_pct"],
            "pince_len": p["bleu_len"]}

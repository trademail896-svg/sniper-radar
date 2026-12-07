"""
SNIPER RADAR — Page HTML (dark mode 2026)
=========================================
Génère site/index.html : une seule page autonome (CSS + petit JS de filtres).
"""
import html
import os
import shutil
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np

from . import config

TZ = ZoneInfo(config.FUSEAU)

PHASE_COUL = {
    "Impulsion": ("#E040FB", "#FFFFFF"), "Pause": ("#3A4670", "#FFFFFF"),
    "Essoufflement": ("#FF8A3D", "#2A1300"), "Retournement": ("#3D7BFF", "#FFFFFF"),
    "Retracement": ("#22D3EE", "#032A31"), "Zone de rebond": ("#FFC53D", "#241800"),
}


def e(x):
    return html.escape(str(x), quote=True)


def num(x, dec=1, signe=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    s = f"{x:+.{dec}f}" if signe else f"{x:.{dec}f}"
    return s.replace(".", ",").replace("-", "−")


def prix(x):
    if x is None or np.isnan(x):
        return "—"
    if x >= 1000:
        d = 1
    elif x >= 1:
        d = 3
    elif x >= 0.01:
        d = 5
    else:
        d = 8
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def heure(ts):
    return datetime.fromtimestamp(ts, TZ).strftime("%H:%M")


def date_courte(ts):
    mois = ["janv", "févr", "mars", "avr", "mai", "juin", "juil", "août", "sept", "oct", "nov", "déc"]
    d = datetime.fromtimestamp(ts, TZ)
    return f"{d.day} {mois[d.month - 1]}"


def duree(h):
    if h < 1:
        return "< 1 h"
    if h < 48:
        return f"{int(h)} h"
    return f"{int(h // 24)} j"


def tv(base, prefixe=None):
    return f"https://www.tradingview.com/chart/?symbol={prefixe or config.TV_PREFIXE}:{base}USDT.P"


def couleur_pct(p):
    if p is None or np.isnan(p):
        return "#F5F7FF"
    return "#B6FF3B" if p >= 0 else "#FF3D6E"


def mso_badge(v):
    if v is None or np.isnan(v):
        return '<span class="mso n">—</span>'
    if v >= config.MSO_SURACHAT:
        return f'<span class="mso ob">{v:.0f}</span><span class="sub">Surachat</span>'
    if v <= config.MSO_SURVENTE:
        return f'<span class="mso os">{v:.0f}</span><span class="sub">Survente</span>'
    return f'<span class="mso n">{v:.0f}</span><span class="sub">Neutre</span>'


def score_html(s):
    pts = s["points"]
    coul = "#B6FF3B" if pts >= 4 else ("#FFC53D" if pts >= 3 else "#F5F7FF")
    barres = "".join(f'<i class="{"on" if k < pts else ""}"></i>' for k in range(5))
    pen = '<span class="pen" title="Pénalité">!</span>' if s["penalite"] else ""
    titre = ", ".join(s["raisons"]) or "aucune confirmation"
    return (f'<div class="score" title="{e(titre)}"><div style="display:flex;align-items:center"><span style="color:{coul}">{pts}/5</span>{pen}</div>'
            f'<div class="bars">{barres}</div></div>')


def anneau(pct, coul):
    if pct is None:
        pct = 0
    r = 38
    circ = 2 * np.pi * r
    plein = circ * pct / 100.0
    return (f'<svg width="92" height="92" viewBox="0 0 92 92" role="img" aria-label="{pct:.0f} %">'
            f'<circle cx="46" cy="46" r="{r}" stroke="#1A2340" stroke-width="10" fill="none"/>'
            f'<circle cx="46" cy="46" r="{r}" stroke="{coul}" stroke-width="10" fill="none" stroke-linecap="round" '
            f'stroke-dasharray="{plein:.1f} {circ:.1f}" transform="rotate(-90 46 46)"/>'
            f'<text x="46" y="52" text-anchor="middle" fill="#F5F7FF" font-family="JetBrains Mono,monospace" '
            f'font-size="20" font-weight="700">{pct:.0f}%</text></svg>')


def courbe(vals, coul):
    v = [x for x in vals if x is not None]
    if len(v) < 2:
        return '<div class="sub">Courbe dispo après quelques heures</div>'
    mn, mx = min(v), max(v)
    rng = (mx - mn) or 1.0
    pts = " ".join(f"{i * 240 / (len(v) - 1):.1f},{40 - (x - mn) / rng * 34:.1f}" for i, x in enumerate(v))
    return (f'<svg width="100%" height="44" viewBox="0 0 240 44" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline points="{pts}" fill="none" stroke="{coul}" stroke-width="3" stroke-linejoin="round" '
            f'stroke-linecap="round"/></svg>')


def delta(d, unite=" pts"):
    if d is None:
        return '<span class="sub">direction dispo dans quelques heures</span>'
    c = "#B6FF3B" if d > 0 else ("#FF3D6E" if d < 0 else "#F5F7FF")
    fl = "▲" if d > 0 else ("▼" if d < 0 else "■")
    return f'<span style="color:{c}">{fl} {num(d, 1, True)}{unite}</span>'


CSS = """
*{box-sizing:border-box}body{margin:0;background:#06070D;color:#F5F7FF;font-family:Inter,system-ui,sans-serif}
a{color:#22D3EE;text-decoration:none}a:hover{color:#7DEBFF}
.wrap{max-width:1360px;margin:0 auto;padding:28px clamp(14px,3vw,40px) 48px;display:flex;flex-direction:column;gap:22px}
.h{font-family:'Space Grotesk',sans-serif;font-weight:700}
h2{margin:0;font-family:'Space Grotesk',sans-serif;font-size:20px;font-weight:700}
.card{background:#0C0F1C;border:1px solid #1E2A4A;border-radius:22px;padding:20px}
.sub{font-size:12px;color:#DCE2FF}.lbl{font-size:13px;color:#B9C2FF}
.mono{font-family:'JetBrains Mono',monospace}
.pill{display:inline-flex;align-items:center;gap:8px;padding:9px 14px;border-radius:999px;font-size:13px}
.grid4{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px}
.tile{display:flex;flex-direction:column;gap:4px;padding:14px;border-radius:16px}
.row2{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-start}
.filters{display:flex;flex-wrap:wrap;gap:8px;position:sticky;top:0;z-index:5;background:#06070D;padding:10px 0;margin:-10px 0}
.cnt{font-size:13px;color:#FFC53D;font-weight:600}
.fbanner{display:none;padding:10px 14px;border-radius:14px;background:#2A1A03;border:1px solid #8A6210;color:#FFE3A0;font-size:14px}
.filters button{min-height:44px;padding:0 16px;border-radius:999px;font:600 14px Inter,sans-serif;cursor:pointer;background:#0D1220;color:#DCE2FF;border:1px solid #263155}
.filters button.on{background:#F5F7FF;color:#06070D;border-color:#F5F7FF}
@media(max-width:600px){.filters{position:static;flex-wrap:nowrap;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;margin:0;padding:4px 0}.filters::-webkit-scrollbar{display:none}.filters button{flex:none;min-height:38px;padding:0 13px;font-size:13px}}
.scroll{overflow-x:auto}
.mv{display:grid;grid-template-columns:96px 110px 80px minmax(140px,1fr) 140px 104px 110px;gap:12px;align-items:center;padding:12px 14px;border-radius:14px;background:#10152A;border:1px solid #1E2A4A;min-width:880px}
.mvd{display:grid;grid-template-columns:96px 100px minmax(170px,1.4fr) 70px 90px 110px;gap:12px;align-items:center;padding:12px 14px;border-radius:14px;background:#10152A;border:1px solid #1E2A4A;min-width:640px}
.mvd.hd{background:none;border:none;padding:0 14px;font-size:12px;color:#B9C2FF}
.mv.hd{background:none;border:none;padding:0 14px;font-size:12px;color:#B9C2FF}
.score{display:flex;flex-direction:column;gap:4px;font:700 16px 'JetBrains Mono',monospace}
.bars{display:flex;gap:3px}.bars i{width:12px;height:6px;border-radius:3px;background:#1F2A4D}.bars i.on{background:#B6FF3B}
.pen{display:inline-block;margin-left:6px;padding:0 6px;border-radius:6px;background:#FF3D6E;color:#fff;font-size:12px}
.bar{flex:1;height:8px;border-radius:99px;background:#1A2340;overflow:hidden}.bar b{display:block;height:100%;border-radius:99px}
.phase{justify-self:start;padding:6px 12px;border-radius:10px;font-size:13px;font-weight:700}
.mso{align-self:flex-start;padding:3px 9px;border-radius:8px;font:700 14px 'JetBrains Mono',monospace}
.mso.ob{background:#FF3D6E;color:#fff}.mso.os{background:#B6FF3B;color:#0B1400}.mso.n{background:#1A2340;color:#F5F7FF}
.col{display:flex;flex-direction:column;gap:2px}
.grp{display:flex;flex-direction:column;gap:8px;padding:14px;border-radius:16px}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chip{padding:6px 11px;border-radius:9px;font-size:13px;font-weight:600}
.empty{font-size:13px;color:#DCE2FF;padding:8px 0}
table{width:100%;border-collapse:collapse;font-size:14px;min-width:620px}
th{font-size:12px;color:#B9C2FF;text-align:left;font-weight:500;padding:6px 10px}
td{padding:10px;border-top:1px solid #1E2A4A}
.hide,.lhide{display:none!important}
.v2r{display:grid;grid-template-columns:150px 104px 70px 74px minmax(130px,1fr) 104px;gap:12px;align-items:center;padding:12px 14px;border-radius:14px;background:#10152A;border:1px solid #1E2A4A;min-width:720px}
.v2r.sortie{opacity:.55}
.v2r.lit{border:2px solid #B6FF3B;box-shadow:0 0 0 3px #B6FF3B33,0 0 22px #B6FF3B55;background:#121C10}
.numr{font:700 12px 'JetBrains Mono',monospace;color:#7A86B8}
.star{flex:none;width:30px;height:30px;border-radius:8px;border:1px solid #263155;background:#0D1220;color:#7A86B8;font-size:16px;cursor:pointer;line-height:1}
.star.on{color:#0B1400;background:#B6FF3B;border-color:#B6FF3B}
.filw{background:#0A0E1C;border:1px solid #1E2A4A;border-radius:14px;padding:10px 12px;display:flex;flex-direction:column;gap:6px}
.fil{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px;font-size:13px}
.evt-fort{background:#2A1A00;border-radius:6px;padding:1px 6px;margin-left:-6px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:middle}
.v2r{cursor:pointer}.chrono{display:none;grid-column:1/-1;font:500 13px 'JetBrains Mono',monospace;color:#DCE2FF;background:#0A0E1C;border:1px solid #263155;border-radius:10px;padding:8px 10px;white-space:normal}
.v2r.open .chrono{display:block}
@media(max-width:600px){.v2r{min-width:0;grid-template-columns:auto minmax(0,1fr) auto;grid-template-areas:"ph tk pct" "sc pa pa" "sub sub dp" "ch ch ch";gap:8px 10px;padding:12px}
.v2r.hd{display:none}.c-ph{display:contents}.c-ph .phase{grid-area:ph}.c-ph .sub{grid-area:sub;align-self:center}
.c-tk{grid-area:tk;flex-direction:row;align-items:center;gap:6px;flex-wrap:wrap}.c-pct{grid-area:pct;text-align:right}
.c-sc{grid-area:sc}.c-pa{grid-area:pa;align-self:center}.c-dp{grid-area:dp;text-align:right;white-space:nowrap}.chrono{grid-area:ch}}
.v2r.hd{background:none;border:none;padding:0 14px;font-size:12px;color:#B9C2FF}
.etat{align-self:flex-start;padding:4px 10px;border-radius:8px;font:700 13px 'JetBrains Mono',monospace}
.etat.pret{background:#B6FF3B;color:#0B1400}.etat.att{background:#1A2340;color:#DCE2FF}
.tfc{display:inline-flex;gap:5px;align-items:center;padding:3px 9px;border-radius:9px;font-size:12px}
.ltag{display:inline-block;margin-right:4px;padding:0 6px;border-radius:6px;background:#1A2340;color:#B9C2FF;font-size:11px}
.lfilt{display:flex;gap:6px}.lfilt button{min-height:40px;padding:0 14px;border-radius:999px;font:600 13px Inter,sans-serif;cursor:pointer;background:#0D1220;color:#DCE2FF;border:1px solid #263155}
.lfilt button.on{background:#B6FF3B;color:#0B1400;border-color:#B6FF3B}
"""

JS = """
function appliquer(f){
 document.querySelectorAll('.filters button').forEach(function(x){x.classList.toggle('on',x.dataset.f===f)});
 document.querySelectorAll('[data-g]').forEach(function(el){
  var ok=f==='Tout'||(f==='Crypto'&&el.dataset.g==='crypto')||(f==='TradFi'&&el.dataset.g==='tradfi')||el.dataset.s===f;
  el.classList.toggle('hide',!ok);});
 var total=0;
 document.querySelectorAll('[data-cnt]').forEach(function(c){
  var box=c.closest('section')||c.parentNode;var n=box.querySelectorAll('[data-g]:not(.hide)').length;
  if(c.dataset.cnt==='compte'){total+=n;}
  c.textContent=f==='Tout'?'':' · '+n+' pour « '+f+' »';});
 var b=document.getElementById('fbanner');
 if(b){if(f==='Tout'){b.style.display='none';}else{b.style.display='block';
  b.textContent='Filtre « '+f+' » : '+total+' élément(s) affiché(s) plus bas. La météo du marché ne change pas avec les filtres.';}}
 try{localStorage.setItem('radar_filtre',f);}catch(e){}
}
function suiviLire(g){try{return JSON.parse(localStorage.getItem('radar_suivi_'+g)||'[]');}catch(e){return [];}}
function suiviEcrire(g,l){try{localStorage.setItem('radar_suivi_'+g,JSON.stringify(l));}catch(e){}}
function suiviRendre(){document.querySelectorAll('section.suivi').forEach(function(sec){var g=sec.dataset.gr,l=suiviLire(g),corps=sec.querySelector('.suivi-corps'),garde=[];corps.innerHTML='';
 l.forEach(function(sym){var r=document.querySelector('.v2r[data-gr="'+g+'"][data-sym="'+sym+'"]:not(.copie)');if(!r)return;garde.push(sym);var c=r.cloneNode(true);c.classList.add('copie');c.classList.remove('hide');corps.appendChild(c);});
 if(garde.length!==l.length)suiviEcrire(g,garde);sec.hidden=garde.length===0;sec.style.display=garde.length?'flex':'none';
 document.querySelectorAll('.v2r[data-gr="'+g+'"] .star').forEach(function(b){var on=garde.indexOf(b.dataset.sym)>=0;b.classList.toggle('on',on);b.textContent=on?'★':'☆';});});}
document.addEventListener('click',function(ev){var b=ev.target.closest('.star');if(!b)return;ev.stopPropagation();var r=b.closest('.v2r'),g=r.dataset.gr,l=suiviLire(g),i=l.indexOf(b.dataset.sym);if(i>=0)l.splice(i,1);else l.push(b.dataset.sym);suiviEcrire(g,l);suiviRendre();},true);
suiviRendre();
document.addEventListener('click',function(ev){var r=ev.target.closest('.v2r');if(!r||r.classList.contains('hd')||ev.target.closest('a'))return;r.classList.toggle('open');});
document.querySelectorAll('.filters button').forEach(function(b){b.addEventListener('click',function(){appliquer(b.dataset.f);});});
(function(){var f='Tout';try{f=localStorage.getItem('radar_filtre')||'Tout';}catch(e){}
 if(!document.querySelector('.filters button[data-f="'+f+'"]'))f='Tout';appliquer(f);})();
"""


def _attr(t):
    return f'data-g="{"tradfi" if t["tradfi"] else "crypto"}" data-s="{e(t["secteur"])}"'


SQ_COUL = {"bleu": "#2962FF", "orange": "#FF9800"}
BANDE_COUL = {"mauve": "#9C6BFF", "jaune": "#FFEB3B"}


def tf_chip(nom, lec):
    """Pastille d'un horizon : bordure = couleur des bandes, fond = squeeze."""
    sq, bd = lec["squeeze"], lec["bandes"]
    fond = SQ_COUL.get(sq, "#10152A")
    txt = "#FFFFFF" if sq == "bleu" else ("#1F1300" if sq == "orange" else "#F5F7FF")
    sq_txt = {"bleu": "squeeze lent", "orange": "pincement rapide"}.get(sq, "")
    tip = f"{nom} : bandes {'qui se referment (jaunes)' if bd == 'jaune' else 's’ouvrent (mauves)'}" + \
          (f" · {'squeeze lent (bleu) : peut durer ~12 h avant que les bandes s’écartent' if sq == 'bleu' else 'pincement rapide (orange) : part vite'}" if sq else " · pas de squeeze") + \
          f" · avpch {lec['avpch']:+.3f} / bande ±{lec['rms']:.3f}"
    return (f'<span class="tfc" title="{e(tip)}" style="background:{fond};color:{txt};border:2px solid {BANDE_COUL[bd]}">'
            f'<b>{nom}</b>{(" " + sq_txt) if sq_txt else ""}</span>')


PHASE_V2 = {"entree": ("Entrée en zone", "#22D3EE", "#032A31"), "marche": ("Marche sur la bande", "#FF8A3D", "#2A1300"),
            "attente": ("Attente de revirement", "#FFC53D", "#241800"), "pret": ("PRÊT", "#B6FF3B", "#0B1400"),
            "sortie": ("Sortie", "#3A4670", "#DCE2FF")}
FORCE_COUL = {"4H+1H": ("#B6FF3B", "#12260A"), "4H": ("#7DEBFF", "#062027"), "1H": ("#D9CCFF", "#1B1036")}


def date_heure(ts):
    return f"{date_courte(ts)} {heure(ts)}"


EVT_COUL = {"entree": "#22D3EE", "phase": "#DCE2FF", "sortie": "#7A86B8", "sq_bleu": "#5B8CFF", "sq_orange": "#FF9800"}


def grille_html(nom, titre, g, maintenant):
    """Une grille TRD-DIV : fil des changements + tableau LONG + tableau SHORT, ordre fixe (V2.05)."""
    def ligne(x):
        t = x["token"]
        nom_ph, bg, fg = PHASE_V2[x["phase"]]
        histo = " → ".join(f"{PHASE_V2[p][0].capitalize()} {date_heure(ts)}" for p, ts in x["histo"])
        depuis = f'{duree((maintenant - x["phase_ts"]) / 3600)} · le {date_courte(x["entree_ts"])}'
        lien = (f'<span class="numr">#{x["num"]}</span><a class="h" style="font-size:16px" href="{tv(t["base"], config.V2_TV_PREFIXE)}" '
                f'target="_blank" rel="noopener">{e(t["base"])}</a>')
        etoile = f'<button type="button" class="star" data-sym="{e(t["symbol"])}" aria-label="Suivre {e(t["base"])}">☆</button>'
        ident = f'data-sym="{e(t["symbol"])}" data-gr="{nom}"'
        if x.get("sortie"):
            return f"""<div class="v2r sortie" {_attr(t)} {ident} title="{e(histo)}"><div class="col c-ph"><span class="phase" style="background:{bg};color:{fg}">{nom_ph}</span><span class="sub">4H revenu entre les bandes</span></div>
<div class="col c-tk"><span style="display:flex;align-items:center;gap:6px">{lien}</span></div>
<span class="mono c-pct" style="color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span><span class="c-sc"></span><span class="c-pa"></span>
<span class="c-dp" style="font-size:13px">{depuis}</span><div class="chrono">{e(histo)}</div></div>"""
        fc, fb = FORCE_COUL[x["force"]]
        force = f'<span class="ltag" style="background:{fb};color:{fc}">{x["force"]}</span>'
        ret = ('<span class="tfc" title="Retournement probable : touche BB 4H puis clôture dedans, dans les 6 dernières bougies 4H" '
               'style="background:#12260A;border:2px solid #4C8A1C;color:#B6FF3B"><b>↺</b></span>' if x["retournement"] else "")
        mso = "" if np.isnan(x["mso1"]) else f' · MSO 1H {x["mso1"]:.0f} {"↑" if x["mso1_pente"] >= 0 else "↓"}'
        bb = " · BB 1H touchée" if x["bb1"] else ""
        lit = " lit" if x["phase"] == "pret" else ""
        return f"""<div class="v2r{lit}" {_attr(t)} {ident} title="{e(histo)}"><div class="col c-ph"><span class="phase" style="background:{bg};color:{fg}">{nom_ph}</span><span class="sub">avpch 1H {"↑" if x["t1"]["pente"] > 0 else "↓"}{mso}{bb}</span></div>
<div class="col c-tk"><span style="display:flex;align-items:center;gap:6px">{etoile}{lien}</span><span>{force}</span></div>
<span class="mono c-pct" style="font-size:16px;font-weight:700;color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span>
<div class="c-sc">{score_html(x['score'])}</div>
<div class="c-pa" style="display:flex;gap:6px;flex-wrap:wrap">{tf_chip("4H", x["t4"])}{tf_chip("1H", x["t1"])}{ret}</div>
<span class="c-dp" style="font-size:13px;color:#DCE2FF">{depuis}</span><div class="chrono">{e(histo)}</div></div>"""

    entete = ('<div class="v2r hd"><span>Phase</span><span>★ # Token · force</span><span>24 h</span><span>Score</span>'
              '<span>Squeeze · bandes · ↺</span><span>Depuis</span></div>')

    def fil(sens):
        ev = [x for x in g.get("evts", []) if x["sens"] == sens][::-1]
        if not ev:
            return '<div class="sub" style="padding:2px 4px">Ce qui a changé · 24 h : rien encore.</div>'
        def un(x):
            c = EVT_COUL.get(x["type"], "#DCE2FF")
            pt = '<i class="dot" style="background:#FF9800"></i>' if x["type"] == "sq_orange" else (
                 '<i class="dot" style="background:#2962FF"></i>' if x["type"] == "sq_bleu" else "")
            fort = " evt-fort" if x["type"] == "sq_orange" or "PRÊT" in x["txt"] else ""
            return (f'<li class="evt{fort}"><span class="mono">{heure(x["ts"])}</span> <b>#{x["num"]} {e(x["base"])}</b> '
                    f'<span style="color:{c}">{pt}{e(x["txt"])}</span></li>')
        tete, reste = ev[:8], ev[8:]
        plus = (f'<details><summary class="sub" style="cursor:pointer">+ {len(reste)} autres changements</summary>'
                f'<ul class="fil">{"".join(un(x) for x in reste)}</ul></details>' if reste else "")
        return f'<div class="filw"><span class="lbl">Ce qui a changé · 24 h</span><ul class="fil">{"".join(un(x) for x in tete)}</ul>{plus}</div>'

    def tableau(sens, coul, bord, fond, aide):
        lst = g[sens]
        actifs = [x for x in lst if not x.get("sortie")]
        prets = [x for x in actifs if x["phase"] == "pret"]
        corps = "".join(ligne(x) for x in lst) or '<div class="empty">Aucun prospect de ce côté en ce moment.</div>'
        titre_s = "LONG" if sens == "long" else "SHORT"
        return f"""<section class="card" aria-label="{e(titre)} {titre_s}" style="border-color:{bord};display:flex;flex-direction:column;gap:12px">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
<h2 style="display:flex;align-items:center;gap:10px"><span style="padding:4px 12px;border-radius:10px;background:{fond};color:{coul};border:1px solid {bord}">{"▲" if sens == "long" else "▼"} {titre_s}</span><span class="cnt" data-cnt="compte"></span></h2>
<span class="lbl">{aide} · <b style="color:#B6FF3B">{len(prets)} prêt(s)</b> · {len(actifs)} suivis · ordre fixe par entrée</span></div>
{fil(sens)}
<div class="scroll"><div style="display:flex;flex-direction:column;gap:8px">{entete}{corps}</div></div></section>"""

    m = g["manquants"]
    absents = (f' · absents chez BloFin : {e(", ".join(m[:8]))}{" …" if len(m) > 8 else ""}' if m else "")
    suivi = f"""<section class="card suivi" id="suivi-{nom}" data-gr="{nom}" hidden style="border-color:#B6FF3B;display:flex;flex-direction:column;gap:8px">
<h2 style="display:flex;align-items:center;gap:10px"><span style="padding:4px 12px;border-radius:10px;background:#12260A;color:#B6FF3B;border:1px solid #4C8A1C">★ Mon suivi</span></h2>
<span class="sub">Tes tokens étoilés, dans l’ordre où tu les as ajoutés. Gardés dans ce navigateur seulement.</span>
<div class="scroll"><div class="suivi-corps" style="display:flex;flex-direction:column;gap:8px"></div></div></section>"""
    return f"""<div style="display:flex;flex-direction:column;gap:10px" aria-label="{e(titre)}">
<div class="col"><span class="h" style="font-size:22px">{e(titre)}</span>
<span class="lbl">{g['ok']}/{g['nb']} tokens BloFin analysés · TRD-DIV V2.15 Heikin Ashi, smooth 1 (4H) / 4 (1H){absents}</span></div>
{suivi}
<div class="row2" style="align-items:stretch"><div style="flex:1 1 640px;min-width:0">{tableau("long", "#B6FF3B", "#4C8A1C", "#12260A", "vert 4H")}</div>
<div style="flex:1 1 640px;min-width:0">{tableau("short", "#FF6B8E", "#8A1C3A", "#2A0A14", "rouge 4H")}</div></div></div>"""


def meteo_liste_html(d):
    m = (d or {}).get("meteo")
    if not m:
        return '<div class="card"><span class="lbl">Météo de ta liste BloFin</span><span class="sub">indisponible</span></div>'
    coul = {"HAUSSIÈRE": ("#B6FF3B", "#0B1400"), "BAISSIÈRE": ("#FF3D6E", "#FFFFFF")}.get(m["sens"], ("#FFC53D", "#241800"))
    tot = max(m["pos"] + m["neg"], 1)
    return f"""<div class="card" style="display:flex;flex-direction:column;gap:10px"><span class="lbl">Météo de ta liste BloFin · 24 h</span>
<span class="h" style="align-self:flex-start;padding:8px 14px;border-radius:12px;background:{coul[0]};color:{coul[1]};font-size:18px">{m["sens"]}</span>
<span class="mono" style="font-size:16px"><span style="color:#B6FF3B">{m["pos"]} ▲</span> / <span style="color:#FF3D6E">{m["neg"]} ▼</span></span>
<div class="bar" style="flex:none;width:100%;background:#FF3D6E"><b style="width:{100 * m["pos"] / tot:.0f}%;background:#B6FF3B"></b></div>
<span class="sub" style="font-size:13px">Le camp le plus nombreux l’emporte · sert au point météo du score</span></div>"""


def v2_html(d, maintenant):
    if not d:
        return '<section class="card"><div class="empty">Carnet des prospects indisponible à ce scan (BloFin).</div></section>'
    leg = ('<span class="tfc" style="background:#10152A;border:2px solid #9C6BFF"><b>mauve</b> s’ouvrent</span>'
           '<span class="tfc" style="background:#10152A;border:2px solid #FFEB3B"><b>jaune</b> se referment</span>'
           '<span class="tfc" style="background:#2962FF;color:#fff;border:2px solid #2962FF"><b>bleu</b> squeeze lent (~12 h)</span>'
           '<span class="tfc" style="background:#FF9800;color:#1F1300;border:2px solid #FF9800"><b>orange</b> pincement rapide</span>'
           '<span class="tfc" style="background:#12260A;border:2px solid #4C8A1C;color:#B6FF3B"><b>↺</b> retournement probable</span>')
    regle = ('<div class="sub" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">'
             'Phases : Entrée en zone → Marche sur la bande (pente MSO 1H contre) → Attente de revirement (MSO 1H a fait son creux/sommet) '
             '→ PRÊT (mèche sur la BB 1H dans les 4 dernières bougies + pente avpch 1H qui tourne) → Sortie. Ordre fixe par entrée (#), la ligne s’allume quand elle passe PRÊT ; ☆ pour la mettre dans « Mon suivi ». '
             f'Survole ou touche une ligne pour sa chronologie. {leg}</div>')
    out = [regle]
    for nom, titre in (("reel", "Carnet des prospects"), ("demo", "Ma liste BloFin démo")):
        if nom in d["grilles"]:
            out.append(grille_html(nom, titre, d["grilles"][nom], maintenant))
    return "".join(out)


LISTES_NOM = {"carnet": "Carnet des prospects", "v2_long": "TRD-DIV · LONG prêt", "v2_short": "TRD-DIV · SHORT prêt", "bb_probable": "BB 4H · retournement probable",
              "bb_sans": "BB 4H · sans confirmation", "bb_marche": "BB 4H · marche sur la bande (contre)"}


def _ligne_stats(nom, st):
    if not st:
        return ""
    av = st["avance"]
    return (f'<tr><td>{e(nom)}</td><td class="mono">{st["n"]}</td>'
            f'<td class="mono" style="color:{couleur_pct(st["moy"])}">{num(st["moy"], 2, True)}%</td>'
            f'<td class="mono">{num(st["gagnants"], 0)}%</td>'
            f'<td class="mono" style="color:{couleur_pct(av)}">{num(av, 2, True) + "%" if av is not None else "—"}</td>'
            f'<td class="mono" style="color:#B6FF3B">{num(st["mfe"], 1, True)}%</td>'
            f'<td class="mono" style="color:#FF6B8E">{num(st["mae"], 1, True)}%</td></tr>')


def feuille_html(f):
    if not f:
        return ""
    h = f["horizons"].get("24", {})
    entete = ('<thead><tr><th></th><th>Signaux</th><th>Résultat moyen</th><th>Gagnants</th>'
              '<th>Avance vs marché</th><th>Meilleur moment</th><th>Pire moment</th></tr></thead>')
    lignes = [_ligne_stats("Score 4–5 (haut de liste)", h.get("haut")), _ligne_stats("Score 0–1 ou pénalité", h.get("bas"))]
    for sc in ("5", "4", "3", "2", "1", "0"):
        lignes.append(_ligne_stats(f"Score {sc}/5", h.get("par_score", {}).get(sc)))
    lignes.append(_ligne_stats("Avec pénalité", h.get("penalite")))
    for g, st in h.get("par_v2", {}).items():
        lignes.append(_ligne_stats(f"TRD-DIV prêt · {g}", st))
    for li, st in h.get("par_liste", {}).items():
        lignes.append(_ligne_stats(LISTES_NOM.get(li, li), st))
    for ph, st in h.get("par_phase", {}).items():
        lignes.append(_ligne_stats(f"Prospects · {ph}", st))
    corps = "".join(x for x in lignes if x)
    if not corps:
        corps = ('<tr><td colspan="7" class="empty">Les premiers résultats arrivent 24 h après les premiers signaux. '
                 'Il faut 1 à 2 semaines de journal pour que les chiffres veuillent dire quelque chose.</td></tr>')
    rates = "".join(
        f'<a class="chip" href="{tv(r["base"])}" target="_blank" rel="noopener" '
        f'style="background:#1A2340;border:1px solid #3A4670;color:#F5F7FF">{e(r["base"])} '
        f'<span style="color:{couleur_pct(r["pct24"])}">{num(r["pct24"], 0, True)}%</span></a>' for r in f.get("rates", []))
    return f"""<section class="card" aria-label="Feuille de match" style="display:flex;flex-direction:column;gap:12px">
<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px"><h2>Feuille de match</h2>
<span class="lbl">Résultat 24 h après le signal, dans le sens du setup · {f['jours']} derniers jours · {f['nb_signaux']} signaux · sans frais (≈ 0,12 %)</span></div>
<div class="scroll"><table>{entete}<tbody>{corps}</tbody></table></div>
<span class="lbl">Plus gros mouvements des dernières 24 h que le radar n'a pas mis en avant</span>
<div class="chips">{rates or '<span class="sub">Aucun</span>'}</div></section>"""


def generer(r):
    """r = résultats du run (voir main.py)."""
    me = r["meteo"]
    maj = r["maintenant"]
    regime, regime_txt = r["regime_btc"]
    reg_coul = {"Haussier": ("#B6FF3B", "#0B1400"), "Baissier": ("#FF3D6E", "#FFFFFF")}.get(regime, ("#FFC53D", "#241800"))
    verts = me.get("verts")
    v_coul = "#B6FF3B" if (verts or 0) >= 50 else "#FF3D6E"
    e50 = me.get("ema50")
    e_coul = "#B6FF3B" if (e50 or 0) >= 50 else "#FF3D6E"
    f_moy = me.get("funding_moy")
    oi_d = me.get("oi_d24_pct")

    p = []
    p.append(f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="{config.PAGE_RECHARGE_SEC}">
<title>{config.NOM}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><div class="wrap">""")

    # ─── En-tête ────────────────────────────────────────────────────────────
    p.append(f"""<header style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px">
<div style="display:flex;align-items:center;gap:14px">
<div style="width:44px;height:44px;border-radius:14px;background:#B6FF3B;display:flex;align-items:center;justify-content:center">
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B1400" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/></svg></div>
<div style="display:flex;flex-direction:column"><span class="h" style="font-size:26px;letter-spacing:-.5px">{config.NOM}</span>
<span class="lbl">Perps USDT Bitget · {r['nb_crypto']} crypto · {r['nb_tradfi']} TradFi</span></div></div>
<div style="display:flex;flex-wrap:wrap;gap:10px">
<a class="pill" href="mode-emploi.html" style="background:#0D1220;border:1px solid #263155;color:#22D3EE;text-decoration:none">Mode d’emploi</a>
<span class="pill" style="background:#0E1A12;border:1px solid #2E5A1A;color:#B6FF3B"><span style="width:8px;height:8px;border-radius:50%;background:#B6FF3B"></span>À jour · {heure(maj)} Toronto</span>
<span class="pill" style="background:#0D1220;border:1px solid #263155;color:#DCE2FF">Scan auto ≈ aux 15 min</span>
</div></header>""")

    # ─── Filtres ────────────────────────────────────────────────────────────
    btns = ['<button type="button" class="on" data-f="Tout">Tout</button>',
            '<button type="button" data-f="Crypto">Crypto</button>',
            '<button type="button" data-f="TradFi">TradFi</button>']
    for s in r["secteurs_filtres"]:
        btns.append(f'<button type="button" data-f="{e(s)}">{e(s)}</button>')
    p.append(f'<nav class="filters" aria-label="Filtres">{"".join(btns)}</nav><div id="fbanner" class="fbanner" role="status"></div>')

    # ─── Météo ──────────────────────────────────────────────────────────────
    p.append(f"""<section class="grid4" aria-label="Météo du marché">
<div class="card" style="display:flex;align-items:center;gap:18px">{anneau(verts, v_coul)}
<div style="display:flex;flex-direction:column;gap:4px"><span class="lbl">Tokens verts 24 h</span>
<span class="h" style="font-size:22px;color:{v_coul}">{"Marché vert" if (verts or 0) >= 50 else "Marché rouge"}</span>
<span style="font-size:13px">{delta(me.get('verts_d4'))} en 4 h</span><span style="font-size:13px">{delta(me.get('verts_d24'))} en 24 h</span></div></div>
<div class="card" style="display:flex;flex-direction:column;gap:8px"><span class="lbl">Au-dessus de l'EMA50 4H</span>
<div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><span class="mono" style="font-size:36px;font-weight:700">{num(e50, 0)}%</span>
<span style="font-size:13px">{delta(me.get('ema50_d24'))} 24 h</span></div>{courbe(me.get('historique_ema50', []), e_coul)}</div>
{meteo_liste_html(r.get("v2"))}<div class="card" style="display:flex;flex-direction:column;gap:10px"><span class="lbl">Funding moyen · OI total</span>
<div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap"><span class="mono" style="font-size:28px;font-weight:700;color:#22D3EE">{num(f_moy * 100 if f_moy is not None else None, 4, True)}%</span>
<span class="mono" style="font-size:18px;color:#A78BFA">OI {num(oi_d, 1, True) + " %" if oi_d is not None else "—"} 24 h</span></div>
<span class="sub" style="font-size:13px">{"Foule plutôt longue" if (f_moy or 0) > 0.0001 else ("Foule plutôt courte" if (f_moy or 0) < -0.0001 else "Foule équilibrée")}</span></div>
</section>""")

    # ─── V2 : classement TRD-DIV ────────────────────────────────────────────
    p.append(v2_html(r.get("v2"), r["maintenant"]))

    # ─── Rotation des secteurs ──────────────────────────────────────────────
    tiles = []
    for s in r["rotation"]:
        up = s["pct"] >= 0
        bg, bd, fg = ("#12260A", "#4C8A1C", "#B6FF3B") if up else ("#2A0A14", "#8A1C3A", "#FF6B8E")
        g = "tradfi" if s["tradfi"] else "crypto"
        tiles.append(f'<div class="tile" data-g="{g}" data-s="{e(s["nom"])}" style="background:{bg};border:1px solid {bd};color:{fg}">'
                     f'<span style="font-size:13px;font-weight:600">{e(s["nom"])}</span>'
                     f'<span class="mono" style="font-size:22px;font-weight:700">{num(s["pct"], 1, True)}%</span>'
                     f'<span style="font-size:12px">{s["nb"]} {("contrat" if s["tradfi"] else "token") + ("s" if s["nb"] > 1 else "")}</span></div>')
    p.append(f"""<section class="card" aria-label="Rotation des secteurs" style="display:flex;flex-direction:column;gap:14px">
<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px"><h2>Rotation des secteurs<span class="cnt" data-cnt="compte"></span></h2><span class="lbl">Variation moyenne 24 h</span></div>
<div class="tiles">{"".join(tiles) or '<div class="empty">Aucun secteur.</div>'}</div></section>""")

    comp = "".join(f'<a class="chip" {_attr(c["token"])} href="{tv(c["token"]["base"])}" target="_blank" rel="noopener" title="Largeur = {num(c["ratio"] * 100, 0)} % du minimum 90 j" '
                   f'style="background:#1B1036;border:1px solid #5B3BB0;color:#D9CCFF">{e(c["token"]["base"])}</a>' for c in r["compression"])
    nouv = "".join(f'<a class="chip" {_attr(n)} href="{tv(n["base"])}" target="_blank" rel="noopener" '
                   f'style="background:#062027;border:1px solid #0E7490;color:#7DEBFF">{e(n["base"])} · {n["jours"]} j '
                   f'<span style="color:{couleur_pct(n["pct24"])}">{num(n["pct24"], 0, True)}%</span></a>' for n in r["nouveaux"])
    cote = f"""<div style="display:flex;flex-direction:column;gap:14px">
<section class="card" aria-label="Compression et nouveaux" style="display:flex;flex-direction:column;gap:12px">
<h2>Compression 90 j et nouveaux<span class="cnt" data-cnt="compte"></span></h2><span class="sub" style="font-size:13px">BB 4H au plus serré : un mouvement s'en vient, le sens reste à voir</span>
<div class="chips">{comp or '<span class="sub">Aucun token au plus serré</span>'}</div>
<h2 style="margin-top:6px;font-size:17px">Nouveaux contrats</h2><span class="sub" style="font-size:13px">Lancés depuis moins de {config.JOURS_NOUVEAU} jours</span>
<div class="chips">{nouv or '<span class="sub">Aucun</span>'}</div></section></div>"""
    p.append(cote)

    p.append(feuille_html(r.get("feuille")))

    # ─── TradFi ─────────────────────────────────────────────────────────────
    lignes = []
    for t in r["tradfi"]:
        ferme = '<span class="chip" style="padding:2px 8px;background:#1A2340;color:#DCE2FF">Marché fermé</span>' if t["m"]["ferme"] else ""
        lignes.append(f'<tr {_attr(t)}><td><a class="h" href="{tv(t["base"])}" target="_blank" rel="noopener">{e(t["base"])}</a> {ferme}</td>'
                      f'<td>{e(t["secteur"])}</td><td class="mono">{prix(t["last"])}</td>'
                      f'<td class="mono" style="color:{couleur_pct(t["pct24"])}">{num(t["pct24"], 2, True)}%</td>'
                      f'<td><div class="col">{mso_badge(t["m"]["mso4h"])}</div></td></tr>')
    p.append(f"""<section class="card" aria-label="TradFi" style="display:flex;flex-direction:column;gap:12px">
<div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px"><h2>TradFi<span class="cnt" data-cnt="compte"></span></h2><span class="lbl">Actions, indices, métaux, énergie · hors météo crypto</span></div>
<div class="scroll"><table><thead><tr><th>Contrat</th><th>Secteur</th><th>Prix</th><th>24 h</th><th>MSO 4H</th></tr></thead>
<tbody>{"".join(lignes) or '<tr><td colspan="5" class="empty">Aucun contrat TradFi trouvé.</td></tr>'}</tbody></table></div></section>""")

    p.append(f"""<footer class="sub" style="text-align:center;padding-top:8px">{config.NOM} V{config.VERSION} · classement TRD-DIV : BloFin · reste : Bitget (OI : OKX) · {r['nb_ok']} tokens analysés en {r['duree']:.0f} s · la page se recharge seule toutes les {config.PAGE_RECHARGE_SEC // 60} min</footer>""")
    p.append(f"</div><script>{JS}</script></body></html>")

    os.makedirs(config.DOSSIER_SITE, exist_ok=True)
    guide = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide", "mode-emploi.html")
    if os.path.exists(guide):                      # mode d'emploi publié avec la page
        shutil.copy(guide, os.path.join(config.DOSSIER_SITE, "mode-emploi.html"))
    chemin = os.path.join(config.DOSSIER_SITE, "index.html")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("".join(p))
    return chemin

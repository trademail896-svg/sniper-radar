"""
SNIPER RADAR — Page HTML (dark mode 2026)
=========================================
Génère site/index.html : une seule page autonome (CSS + petit JS de filtres).
"""
import html
import json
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


TV_LAYOUT = ""   # V3.04 : mise en page TradingView de Dave (réglages « tv_layout »)


def tv(base, prefixe=None):
    # V3.05 : lien générique (ouvre pour tout le monde) ; le mode « 🖥 Desktop » du navigateur
    # de Dave le transforme au clic en lien vers sa mise en page TV_LAYOUT, copié dans le presse-papiers.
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
.v2r{display:grid;grid-template-columns:160px 150px 76px 74px minmax(150px,1fr) 150px;gap:12px;align-items:center;padding:12px 14px;border-radius:14px;background:#10152A;border:1px solid #1E2A4A;min-width:860px}
.v2r.sortie{opacity:.55}
.v2r.lit{border:2px solid #B6FF3B;box-shadow:0 0 0 3px #B6FF3B33,0 0 22px #B6FF3B55;background:#121C10}
.numr{font:700 12px 'JetBrains Mono',monospace;color:#7A86B8}
.star{flex:none;width:30px;height:30px;border-radius:8px;border:1px solid #263155;background:#0D1220;color:#7A86B8;font-size:16px;cursor:pointer;line-height:1}
.star.on{color:#0B1400;background:#B6FF3B;border-color:#B6FF3B}
.filw{background:#0A0E1C;border:1px solid #1E2A4A;border-radius:14px;padding:10px 12px;display:flex;flex-direction:column;gap:6px}
.fil{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px;font-size:13px}
.evt-fort{background:#2A1A00;border-radius:6px;padding:1px 6px;margin-left:-6px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:middle}
.v2r.big{border:2px solid #FF2BD6;box-shadow:0 0 0 3px #FF2BD633,0 0 24px #FF2BD655}
.bigb{font-weight:800}
.grp{font:700 12px 'JetBrains Mono',monospace;color:#B9C2FF;padding:6px 4px 0;text-transform:none}
.hz{display:flex;align-items:center;gap:8px;padding:6px 10px;border:1px solid #263155;border-radius:10px;background:#0D1220}
.jauge{position:relative;height:14px;border-radius:7px;background:linear-gradient(90deg,#3a3510,#10152A 35%,#10152A 65%,#101e3a)}
.jauge i{position:absolute;top:-3px;width:2px;height:20px;background:#4CAF50}
.jauge b{position:absolute;top:-4px;width:12px;height:22px;margin-left:-6px;border-radius:6px;border:2px solid #06070D}
.topr{display:grid;grid-template-columns:90px 140px 80px minmax(150px,1fr) minmax(190px,1fr);gap:12px;align-items:center;padding:10px 14px;border-radius:14px;background:#10152A;border:1px solid #1E2A4A;min-width:660px}
.topr.sortie{opacity:.6}
dialog#rg{max-width:min(1100px,96vw);width:100%;background:#0D1220;color:#F5F7FF;border:1px solid #263155;border-radius:20px;padding:0}
dialog#rg::backdrop{background:#000a}
.rgf{display:flex;flex-direction:column;gap:14px;padding:20px}
.rgg{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}
fieldset{border:1px solid #263155;border-radius:14px;padding:12px;display:flex;flex-direction:column;gap:8px}
legend{font-weight:700;padding:0 6px;color:#B6FF3B}
.rgc{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:13px}
.rgc input{width:100px;min-height:38px;font:16px 'JetBrains Mono',monospace;background:#06070D;color:#F5F7FF;border:1px solid #263155;border-radius:8px;padding:4px 8px}
.rgc input#rgtok{width:100%}
#dsktoast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);max-width:92vw;background:#12260A;border:1px solid #B6FF3B;color:#F5F7FF;padding:10px 16px;border-radius:12px;font:14px Inter,sans-serif;box-shadow:0 8px 30px rgba(0,0,0,.5);display:none;z-index:50}
#dsktoast b{color:#B6FF3B}
.rgc input[type=text][data-k]{width:130px}
.rgb{background:#B6FF3B;color:#0B1400;border:0;cursor:pointer;font-weight:700}
.rgx{background:#10152A;color:#DCE2FF;border:1px solid #263155;cursor:pointer}
@media(max-width:600px){.rgc{flex-direction:column;align-items:stretch}.rgc input{width:100%}}
.v2r{cursor:pointer}.chrono{display:none;grid-column:1/-1;font:500 13px 'JetBrains Mono',monospace;color:#DCE2FF;background:#0A0E1C;border:1px solid #263155;border-radius:10px;padding:8px 10px;white-space:normal}
.v2r.open .chrono{display:block}
@media(max-width:600px){.v2r{min-width:0;grid-template-columns:auto minmax(0,1fr) auto;grid-template-areas:"ph tk pct" "sc pa pa" "sub sub dp" "ch ch ch";gap:8px 10px;padding:12px}
.v2r.hd{display:none}.c-ph{display:contents}.c-ph>span:first-child{grid-area:ph;display:flex;flex-direction:column;gap:4px;align-items:flex-start}.c-ph>.phase{grid-area:ph}.c-ph>.sub{grid-area:sub;align-self:center}
.c-tk{grid-area:tk;flex-direction:row;align-items:center;gap:6px;flex-wrap:wrap}.c-pct{grid-area:pct;text-align:right}
.c-sc{grid-area:sc}.c-pa{grid-area:pa;align-self:center}.c-dp{grid-area:dp;text-align:right;white-space:normal}.chrono{grid-area:ch}}
.v2r.hd{background:none;border:none;padding:0 14px;font-size:12px;color:#B9C2FF}
.etat{align-self:flex-start;padding:4px 10px;border-radius:8px;font:700 13px 'JetBrains Mono',monospace}
.etat.pret{background:#B6FF3B;color:#0B1400}.etat.att{background:#1A2340;color:#DCE2FF}
.tfc{display:inline-flex;gap:5px;align-items:center;padding:3px 9px;border-radius:9px;font-size:12px}
.ltag{display:inline-block;margin-right:4px;padding:0 6px;border-radius:6px;background:#1A2340;color:#B9C2FF;font-size:11px}
.lfilt{display:flex;gap:6px}.lfilt button{min-height:40px;padding:0 14px;border-radius:999px;font:600 13px Inter,sans-serif;cursor:pointer;background:#0D1220;color:#DCE2FF;border:1px solid #263155}
.pal{display:grid;grid-template-columns:40px minmax(0,1fr) auto auto;gap:10px;align-items:center;padding:9px 12px;border-radius:12px;background:#10152A;border:1px solid #1E2A4A}
@media(max-width:600px){.pal{gap:8px;padding:8px 10px;grid-template-columns:30px minmax(0,1fr) auto auto}}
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
(function(){var b=document.getElementById('dskbtn');if(!b)return;var on=false;
 on=true;try{on=localStorage.getItem('radar_desktop')!=='0';}catch(e){}
 function maj(){b.textContent='📋 Copier : '+(on?'ON':'OFF');b.setAttribute('aria-pressed',on?'true':'false');
  b.style.color=on?'#0B1400':'#8A93B8';b.style.background=on?'#B6FF3B':'#0D1220';}
 maj();b.addEventListener('click',function(){on=!on;try{localStorage.setItem('radar_desktop',on?'1':'0');}catch(e){}maj();});
 var tt=document.getElementById('dsktoast'),tid=null;
 function toast(h){tt.innerHTML=h;tt.style.display='block';clearTimeout(tid);tid=setTimeout(function(){tt.style.display='none';},4500);}
 function copier(x){if(navigator.clipboard&&window.isSecureContext){return navigator.clipboard.writeText(x);}
  return new Promise(function(ok,ko){var a=document.createElement('textarea');a.value=x;a.style.position='fixed';a.style.opacity='0';document.body.appendChild(a);a.select();
   try{document.execCommand('copy')?ok():ko();}catch(e){ko(e);}document.body.removeChild(a);});}
 document.addEventListener('click',function(ev){if(!on)return;var a=ev.target.closest('a[href^="https://www.tradingview.com/chart/?symbol="]');if(!a)return;
  ev.preventDefault();var sym=decodeURIComponent(a.href.split('symbol=')[1]||'');
  copier(sym).then(function(){toast('<b>'+sym+'</b> copié : dans TradingView, clique sur le <b>nom du symbole</b> en haut à gauche, <b>Ctrl+V</b>, puis <b>Entrée</b>.');},
   function(){toast('Copie impossible dans ce navigateur. Symbole : <b>'+sym+'</b>');});},true);
})();
(function(){var d=document.getElementById('rg');if(!d)return;var tok=document.getElementById('rgtok'),msg=document.getElementById('rgmsg');
 try{tok.value=localStorage.getItem('radar_gh_token')||'';}catch(e){}
 var DEF=JSON.parse(document.getElementById('rgdefauts').textContent);
 function remplir(o){d.querySelectorAll('input[data-k]').forEach(function(i){var g=i.dataset.rg,v=g?(o[g]||{})[i.dataset.k]:o[i.dataset.k];if(v!==undefined&&v!==null)i.value=v;});}
 function lireGitHub(){var h={'Accept':'application/vnd.github.raw+json'};var t=tok.value.trim();if(t)h.Authorization='Bearer '+t;
  return fetch('https://api.github.com/repos/trademail896-svg/sniper-radar/contents/data/reglages.json?ref=main&_='+Date.now(),{headers:h,cache:'no-store'})
   .then(function(r){if(r.status===404)return null;if(!r.ok)throw new Error(r.status);return r.json();})
   .then(function(o){if(o){remplir(o);msg.textContent='Valeurs enregistrées sur GitHub affichées.';}})
   .catch(function(){});}
 lireGitHub();
 document.querySelectorAll('[onclick*="showModal"]').forEach(function(b){b.addEventListener('click',lireGitHub);});
 document.getElementById('rgdef').addEventListener('click',function(){d.querySelectorAll('input[data-k]').forEach(function(i){var g=i.dataset.rg;i.value=g?DEF[g][i.dataset.k]:DEF[i.dataset.k];});msg.textContent='Valeurs par défaut remises dans le formulaire : clique « Enregistrer » pour les appliquer.';});
 document.getElementById('rgsave').addEventListener('click',async function(){
  var t=tok.value.trim();if(!t){msg.textContent='Colle d’abord ta clé GitHub.';return;}
  try{localStorage.setItem('radar_gh_token',t);}catch(e){}
  var o={};d.querySelectorAll('input[data-k]').forEach(function(i){if(i.type==='text'){o[i.dataset.k]=i.value.trim();return;}var v=parseFloat(i.value);if(isNaN(v))return;var g=i.dataset.rg;if(g){o[g]=o[g]||{};o[g][i.dataset.k]=v;}else o[i.dataset.k]=v;});
  var url='https://api.github.com/repos/trademail896-svg/sniper-radar/contents/data/reglages.json',h={'Authorization':'Bearer '+t,'Accept':'application/vnd.github+json'};
  msg.textContent='Enregistrement…';
  try{var sha=null,r=await fetch(url+'?ref=main',{headers:h});if(r.ok){sha=(await r.json()).sha;}else if(r.status!==404){throw new Error('lecture '+r.status);}
   var corps={message:'Réglages modifiés depuis le menu ⚙',content:btoa(unescape(encodeURIComponent(JSON.stringify(o,null,1)))),branch:'main'};if(sha)corps.sha=sha;
   r=await fetch(url,{method:'PUT',headers:h,body:JSON.stringify(corps)});
   if(!r.ok)throw new Error('écriture '+r.status);
   msg.textContent='Enregistré ✓ — appliqué au prochain scan (à la prochaine heure).';}
  catch(err){msg.textContent='Échec ('+err.message+'). Vérifie ta clé : accès « Contents : Read and write » au dépôt sniper-radar.';}
 });})();
function favLire(){try{var b=localStorage.getItem('radar_favoris');if(b!==null)return JSON.parse(b)||[];
 var l=[];for(var i=0;i<localStorage.length;i++){var k=localStorage.key(i);if(k&&k.indexOf('radar_suivi_')===0){JSON.parse(localStorage.getItem(k)||'[]').forEach(function(s){if(l.indexOf(s)<0)l.push(s);});}}
 favEcrire(l);return l;}catch(e){return favMem;}}
var favMem=[];function favEcrire(l){favMem=l;try{localStorage.setItem('radar_favoris',JSON.stringify(l));}catch(e){}}
function suiviRendre(){var l=favLire();document.querySelectorAll('section.suivi').forEach(function(sec){var g=sec.dataset.gr,corps=sec.querySelector('.suivi-corps'),nb=0;corps.innerHTML='';
 l.forEach(function(sym){var r=document.querySelector('.v2r[data-gr="'+g+'"][data-sym="'+sym+'"]:not(.copie)');if(!r||r.closest('#sortis'))return;nb++;var c=r.cloneNode(true);c.classList.add('copie');c.classList.remove('hide');corps.appendChild(c);});
 sec.hidden=nb===0;sec.style.display=nb?'flex':'none';});
 var sortis=document.getElementById('sortis');if(sortis){var n=0;sortis.querySelectorAll('.v2r[data-sym]').forEach(function(r){var on=l.indexOf(r.dataset.sym)>=0;r.classList.toggle('lhide',!on);if(on)n++;});sortis.querySelector('.empty').style.display=n?'none':'block';}
 document.querySelectorAll('.star').forEach(function(b){var on=l.indexOf(b.dataset.sym)>=0;b.classList.toggle('on',on);b.textContent=on?'★':'☆';});}
document.addEventListener('click',function(ev){var b=ev.target.closest('.star');if(!b)return;ev.stopPropagation();var l=favLire(),i=l.indexOf(b.dataset.sym);if(i>=0)l.splice(i,1);else l.push(b.dataset.sym);favEcrire(l);suiviRendre();},true);
window.addEventListener('storage',function(ev){if(ev.key==='radar_favoris')suiviRendre();});
suiviRendre();
document.addEventListener('click',function(ev){var r=ev.target.closest('.v2r');if(!r||r.classList.contains('hd')||ev.target.closest('a'))return;r.classList.toggle('open');});
document.querySelectorAll('.filters button').forEach(function(b){b.addEventListener('click',function(){appliquer(b.dataset.f);});});
(function(){var f='Tout';try{f=localStorage.getItem('radar_filtre')||'Tout';}catch(e){}
 if(!document.querySelector('.filters button[data-f="'+f+'"]'))f='Tout';appliquer(f);})();
"""


def _attr(t):
    return f'data-g="{"tradfi" if t["tradfi"] else "crypto"}" data-s="{e(t["secteur"])}"'


SQ_COUL = {"blanc": "#F5F7FF", "bleu": "#673AB7"}   # V3.08 : couleurs TRD-DIV de Dave
SQ_TXT = {"blanc": ("#06070D", "tight", "tight squeeze : peut durer longtemps avant que les bandes s’écartent"),
          "bleu": ("#FFFFFF", "speed", "speed squeeze : la bande tombe vite, ça part vite")}
BANDE_COUL = {"mauve": "#4CAF50", "jaune": "#F23645"}   # clés internes : mauve = ouvertes (vert), jaune = se referment (rouge)
TRD_COUL = {"vert": "#FFEB3B", "rouge": "#2962FF"}   # clés internes : vert = attend LONG (jaune), rouge = attend SHORT (bleu)


def tf_chip(nom, lec):
    """Pastille d'un horizon : point = couleur TRD-DIV, bordure = bandes, fond = squeeze."""
    if not lec:
        return f'<span class="tfc" title="{nom} : données insuffisantes" style="background:#10152A;border:2px solid #263155;color:#7A86B8"><b>{nom}</b> —</span>'
    sq, bd, et = lec["squeeze"], lec["bandes"], lec["etat"]
    fond = SQ_COUL.get(sq, "#10152A")
    txt, sq_txt, sq_tip = SQ_TXT.get(sq, ("#F5F7FF", "", ""))
    point = (f'<i class="dot" style="background:{TRD_COUL[et]};margin:0"></i>' if et
             else '<i class="dot" style="background:#3A4670;margin:0"></i>')
    tip = (f"{nom} : {('JAUNE · attend un LONG (avpch sous la bande)' if et == 'vert' else 'BLEU · attend un SHORT (avpch au-dessus de la bande)') if et else 'neutre (entre les bandes)'}"
           f" · bandes {'qui se referment (rouges)' if bd == 'jaune' else 'ouvertes (vertes)'}"
           f" · {sq_tip if sq else 'pas de squeeze'} · avpch {lec['avpch']:+.3f} / bande ±{lec['rms']:.3f}")
    return (f'<span class="tfc" title="{e(tip)}" style="background:{fond};color:{txt};border:2px solid {BANDE_COUL[bd]}">'
            f'{point}<b>{nom}</b>{(" " + sq_txt) if sq_txt else ""}</span>')


ETAT_V3 = {"pret": ("PRÊT", "#B6FF3B", "#0B1400"), "attente": ("EN ATTENTE", "#1A2340", "#DCE2FF"),
           "tight": ("TIGHT SQUEEZE 1H", "#F5F7FF", "#06070D"),
           "marche": ("MARCHE SUR LA BANDE", "#4CAF50", "#04140A"),      # vieilles chronologies seulement
            "sortie": ("Sortie", "#3A4670", "#DCE2FF")}
FORCE_COUL = {"4H+1H": ("#B6FF3B", "#12260A"), "4H": ("#7DEBFF", "#062027"), "speed squeeze 1H": ("#9DB8FF", "#0B1640"),
              "4H ligne zéro": ("#FFC53D", "#241800"), "rebond ligne zéro": ("#06070D", "#FFC53D"),
              "avant revirement": ("#FFFFFF", "#0E7490")}
GROUPE_TITRE = {1: "PRÊT — rebond ligne zéro 4H", 2: "PRÊT — couleur 4H", 3: "PRÊT — avant revirement",
                4: "Avantage speed squeeze 4H", 5: "Avantage speed squeeze 1H", 6: "En attente",
                7: "TIGHT SQUEEZE 1H — « avant revirement » bloqué", 9: "Sorties récentes"}


def date_heure(ts):
    return f"{date_courte(ts)} {heure(ts)}"


def quand(ts, maintenant):
    """Heure écrite : « 19:07 » aujourd'hui, sinon « 5 déc 19:07 »."""
    return heure(ts) if date_courte(ts) == date_courte(maintenant) else date_heure(ts)


def etat_badges(x):
    nom, bg, fg = ETAT_V3[x["etat"]]
    return f'<span class="phase" style="background:{bg};color:{fg}">{nom}</span>'


def force_tag(x):
    fc, fb = FORCE_COUL[x["force"]]
    nom = x["force"]
    if x.get("type") == "rebond":
        nom = "REBOND LIGNE ZÉRO" + (" + TIGHT SQUEEZE" if x.get("reb_tight") else "")
    return f'<span class="ltag" style="background:{fb};color:{fc}">{nom}</span>'


def mso_txt(x):
    """MSO court terme : 1H (GO) avec son niveau de bascule, puis 4H (côté)."""
    d, ex = x["mso1_pente"], x.get("mso1_ext", np.nan)
    t = "" if np.isnan(x["mso1"]) else (f'MSO 1H {x["mso1"]:.0f} ' + ("↑" if d > 0 else "↓" if d < 0 else "→")
        + ("" if np.isnan(ex) or d == 0 else f' (bascule {"↓ sous" if d > 0 else "↑ au-dessus de"} {max(0.0, min(100.0, ex)):.0f})'))
    m4 = x.get("mso4", np.nan)
    if not np.isnan(m4):
        t += (" · " if t else "") + f'MSO 4H {m4:.0f} ' + {1: "↑", -1: "↓"}.get(x["mso4_dir"], "plat")
    return t


def ligne_carnet(x, nom, maintenant, avec_etoile=True):
    t = x["token"]
    histo = " → ".join(f"{ETAT_V3.get(p, (p.capitalize(),))[0].capitalize()} {date_heure(ts)}" for p, ts in x["histo"])
    nom_et = ETAT_V3[x["etat"]][0]
    depuis = f'{nom_et} depuis {quand(x["phase_ts"], maintenant)} · entré le {date_heure(x["entree_ts"])}'
    lien = (f'<span class="numr">#{x["num"]}</span><a class="h" style="font-size:16px" href="{tv(t["base"], config.V2_TV_PREFIXE)}" '
            f'target="_blank" rel="noopener">{e(t["base"])}</a>')
    etoile = (f'<button type="button" class="star" data-sym="{e(t["symbol"])}" aria-label="Suivre {e(t["base"])}">☆</button>'
              if avec_etoile else "")
    ident = f'data-sym="{e(t["symbol"])}" data-gr="{nom}"'
    if x.get("sortie"):
        return f"""<div class="v2r sortie" {_attr(t)} {ident} title="{e(histo)}"><div class="col c-ph">{etat_badges(x)}<span class="sub">{e(x.get("raison") or "sorti du carnet")}</span></div>
<div class="col c-tk"><span style="display:flex;align-items:center;gap:6px">{lien}</span></div>
<span class="mono c-pct" style="color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span><span class="c-sc"></span><span class="c-pa"></span>
<span class="c-dp" style="font-size:13px">{depuis}</span><div class="chrono">{e(histo)}</div></div>"""
    tags = force_tag(x)
    if x.get("av4") or x.get("av1"):          # V3.09 : avantage = speed squeeze (mauve), couleur des bandes indiquée
        _tf = "4H" if x.get("av4") else "1H"
        _bd = x.get("bandes4" if x.get("av4") else "bandes1")
        _bt = "bandes rouges" if _bd == "jaune" else "bandes vertes"
        tags += f'<span class="ltag" style="background:#673AB7;color:#fff">avantage speed {_tf} · {_bt}</span>'
    _tp = x.get("top") or {}
    if _tp.get("cote"):                       # V3.10 : rang dans le top (meilleur rang atteint · rang actuel)
        _g = _tp["cote"] == "g"
        _rt = f' · #{_tp["rang"]} maintenant' if _tp.get("rang") else ""
        tags += (f'<span class="ltag" style="background:{"#12260A" if _g else "#2A0A14"};color:{"#B6FF3B" if _g else "#FF6B8E"}">'
                 f'{"gainer" if _g else "loser"} #{_tp.get("meilleur_rang")}{_rt}</span>')
    if x.get("surveiller"):
        tags += '<span class="ltag" style="background:#F5F7FF;color:#06070D">👁 à surveiller · gros mouvement probable</span>'
    ret = ('<span class="tfc" title="Retournement probable : touche BB 4H puis clôture dedans, dans les 6 dernières bougies 4H" '
           'style="background:#12260A;border:2px solid #4C8A1C;color:#B6FF3B"><b>↺</b></span>' if x["retournement"] else "")
    mso = mso_txt(x)
    detail = " · ".join(x["manque"]) if x["manque"] else "toutes les conditions sont réunies"
    cls = " lit" if x["etat"] == "pret" else ""
    return f"""<div class="v2r{cls}" {_attr(t)} {ident} title="{e(histo)}"><div class="col c-ph"><span style="display:flex;gap:6px;flex-wrap:wrap">{etat_badges(x)}</span><span class="sub">{e(detail)}</span></div>
<div class="col c-tk"><span style="display:flex;align-items:center;gap:6px">{etoile}{lien}</span><span style="display:flex;gap:4px;flex-wrap:wrap">{tags}</span></div>
<span class="mono c-pct" style="font-size:16px;font-weight:700;color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span>
<div class="c-sc">{score_html(x['score'])}</div>
<div class="c-pa" style="display:flex;gap:6px;flex-wrap:wrap">{tf_chip("D", x.get("td"))}{tf_chip("4H", x["t4"])}{tf_chip("1H", x["t1"])}{ret}<span class="sub" style="width:100%">{mso}</span></div>
<span class="c-dp" style="font-size:13px;color:#DCE2FF">{depuis}</span><div class="chrono">{e(histo)}</div></div>"""


EVT_COUL = {"entree": "#22D3EE", "phase": "#DCE2FF", "sortie": "#7A86B8", "sq_blanc": "#F5F7FF", "sq_bleu": "#9575CD",
            "rebond": "#FFC53D", "groupe": "#DCE2FF"}
ENTETE = ('<div class="v2r hd"><span>État</span><span>★ # Token · force</span><span>24 h</span><span>Score</span>'
          '<span>D · 4H · 1H · ↺</span><span>Depuis</span></div>')


def grille_html(nom, titre, g, maintenant):
    """Une grille TRD-DIV : fil des changements + tableau LONG + tableau SHORT (groupes, ordre fixe)."""
    def fil(sens):
        ev = [x for x in g.get("evts", []) if x["sens"] == sens][::-1]
        if not ev:
            return '<div class="sub" style="padding:2px 4px">Ce qui a changé · 24 h : rien encore.</div>'
        def un(x):
            c = EVT_COUL.get(x["type"], "#DCE2FF")
            pt = '<i class="dot" style="background:#F5F7FF"></i>' if x["type"] == "sq_blanc" else (
                 '<i class="dot" style="background:#673AB7"></i>' if x["type"] == "sq_bleu" else "")
            fort = " evt-fort" if x["type"] in ("rebond", "sq_bleu") or "PRÊT" in x["txt"] else ""
            return (f'<li class="evt{fort}"><span class="mono">{heure(x["ts"])}</span> <b>#{x["num"]} <a href="{tv(x["base"], config.V2_TV_PREFIXE)}" target="_blank" rel="noopener" style="color:inherit">{e(x["base"])}</a></b> '
                    f'<span style="color:{c}">{pt}{e(x["txt"])}</span></li>')
        tete, reste = ev[:8], ev[8:]
        plus = (f'<details><summary class="sub" style="cursor:pointer">+ {len(reste)} autres changements</summary>'
                f'<ul class="fil">{"".join(un(x) for x in reste)}</ul></details>' if reste else "")
        return f'<div class="filw"><span class="lbl">Ce qui a changé · 24 h</span><ul class="fil">{"".join(un(x) for x in tete)}</ul>{plus}</div>'

    def tableau(sens, coul, bord, fond, aide):
        lst = g[sens]
        actifs = [x for x in lst if not x.get("sortie")]
        prets = [x for x in actifs if x["etat"] == "pret"]
        corps, gr_prec = [], None
        for x in lst:
            if x["groupe"] != gr_prec:
                gr_prec = x["groupe"]
                corps.append(f'<div class="grp">{GROUPE_TITRE[gr_prec]}</div>')
            corps.append(ligne_carnet(x, nom, maintenant))
        corps = "".join(corps) or '<div class="empty">Aucun prospect de ce côté en ce moment.</div>'
        titre_s = "LONG" if sens == "long" else "SHORT"
        return f"""<section class="card" aria-label="{e(titre)} {titre_s}" style="border-color:{bord};display:flex;flex-direction:column;gap:12px">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
<h2 style="display:flex;align-items:center;gap:10px"><span style="padding:4px 12px;border-radius:10px;background:{fond};color:{coul};border:1px solid {bord}">{"▲" if sens == "long" else "▼"} {titre_s}</span><span class="cnt" data-cnt="compte"></span></h2>
<span class="lbl">{aide} · <b style="color:#B6FF3B">{len(prets)} prêt(s)</b> · {len(actifs)} suivis</span></div>
{fil(sens)}
<div class="scroll"><div style="display:flex;flex-direction:column;gap:8px">{ENTETE}{corps}</div></div></section>"""

    m = g["manquants"]
    absents = (f' · absents chez BloFin : {e(", ".join(m[:8]))}{" …" if len(m) > 8 else ""}' if m else "")
    suivi = f"""<section class="card suivi" id="suivi-{nom}" data-gr="{nom}" hidden style="border-color:#B6FF3B;display:flex;flex-direction:column;gap:8px">
<h2 style="display:flex;align-items:center;gap:10px"><span style="padding:4px 12px;border-radius:10px;background:#12260A;color:#B6FF3B;border:1px solid #4C8A1C">★ Mon suivi</span></h2>
<span class="sub">Tes favoris présents dans cette section. Les mêmes étoiles servent sur toutes les pages. Gardées dans ce navigateur seulement.</span>
<div class="scroll"><div class="suivi-corps" style="display:flex;flex-direction:column;gap:8px"></div></div></section>"""
    hors = g.get("hors", [])
    def ligne_hors(h):
        t, tp = h["token"], h.get("top") or {}
        _g = tp.get("cote") == "g"
        lien = (f'<a class="h" style="font-size:15px" href="{tv(t["base"], config.V2_TV_PREFIXE)}" target="_blank" rel="noopener">{e(t["base"])}</a>')
        rang = (f'<span class="ltag" style="background:{"#12260A" if _g else "#2A0A14"};color:{"#B6FF3B" if _g else "#FF6B8E"}">'
                f'{"gainer" if _g else "loser"} #{tp.get("meilleur_rang")}</span>' if tp.get("cote") else "")
        L = t.get("lect") or {}
        return (f'<div class="hz" {_attr(t)}>{lien}{rang}<span class="mono" style="color:{couleur_pct(t["pct24"])}">{num(t["pct24"], 1, True)}%</span>'
                f'<span style="display:flex;gap:4px">{tf_chip("D", L.get("td"))}{tf_chip("4H", L.get("t4"))}{tf_chip("1H", L.get("t1"))}</span></div>')
    hors_html = (f'<section class="card" style="display:flex;flex-direction:column;gap:8px;border-color:#3A4670">'
                 f'<span class="lbl">Hors zone (4H neutre) · {len(hors)} token(s) du top</span>'
                 f'<div style="display:flex;flex-wrap:wrap;gap:8px">{"".join(ligne_hors(h) for h in hors)}</div></section>' if hors else "")
    if not g["nb"]:                            # V3.10 : section 48 h / 72 h pas encore remplie
        return (f'<div style="display:flex;flex-direction:column;gap:10px" aria-label="{e(titre)}">'
                f'<span class="h" style="font-size:22px">{e(titre)}</span>'
                f'<section class="card"><div class="empty">Vide pour l’instant : cette section se remplit au roulement de 20:00 (Toronto).</div></section></div>')
    vide = ""
    return f"""<div style="display:flex;flex-direction:column;gap:10px" aria-label="{e(titre)}">
<div class="col"><span class="h" style="font-size:22px">{e(titre)}</span>
<span class="lbl">{g['nb']} tokens affichés{f" sur {g['cumul']} passés dans le top" if g.get("cumul", 0) > g["nb"] else ""} · liste {g.get('ok_liste', 0)}/{g.get('nb_liste', 0)} tokens BloFin analysés · TRD-DIV V2.15 Heikin Ashi{absents}</span></div>
{vide}
{suivi}
<div class="row2" style="align-items:stretch"><div style="flex:1 1 640px;min-width:0">{tableau("long", "#FFEB3B", "#8A7A1C", "#262109", "Regarder pour un LONG")}</div>
<div style="flex:1 1 640px;min-width:0">{tableau("short", "#5B8CFF", "#1C3A8A", "#0A142A", "Regarder pour un SHORT")}</div></div>
{hors_html}</div>"""


def btc_html(d):
    t = (d or {}).get("btc")
    L = (t or {}).get("lect") or {}
    t4 = L.get("t4")
    if not t4:
        return '<div class="card"><span class="lbl">BTC vs TRD-DIV 4H</span><span class="sub">indisponible à ce scan</span></div>'
    rms, av = t4["rms"], t4["avpch"]
    ech = max(rms * 1.8, abs(av) * 1.1, 1e-9)
    pos = max(0.0, min(100.0, 50 + 50 * av / ech))
    b_haut, b_bas = 50 + 50 * rms / ech, 50 - 50 * rms / ech
    et = t4["etat"]
    lib = {"vert": ("JAUNE · attend un LONG", "#FFEB3B"), "rouge": ("BLEU · attend un SHORT", "#5B8CFF")}.get(et, ("NEUTRE · entre les bandes", "#B9C2FF"))
    return f"""<div class="card" style="display:flex;flex-direction:column;gap:8px"><a class="lbl" href="{tv('BTC', config.V2_TV_PREFIXE)}" target="_blank" rel="noopener" style="color:inherit;text-decoration:none">BTC vs TRD-DIV 4H ↗</a>
<div style="display:flex;align-items:baseline;gap:10px;flex-wrap:wrap"><span class="mono" style="font-size:24px;font-weight:700">{num(t['last'], 0)}</span>
<span class="mono" style="color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span></div>
<span class="h" style="font-size:15px;color:{lib[1]}">{lib[0]}</span>
<div class="jauge" title="avpch 4H {av:+.3f} · bandes ±{rms:.3f}"><i style="left:{b_bas:.1f}%"></i><i style="left:{b_haut:.1f}%"></i><b style="left:{pos:.1f}%;background:{lib[1]}"></b></div>
<span class="sub" style="font-size:12px">avpch {av:+.2f} · bandes ±{rms:.2f}</span>
<div style="display:flex;gap:6px;flex-wrap:wrap">{tf_chip("D", L.get("td"))}{tf_chip("4H", t4)}{tf_chip("1H", L.get("t1"))}</div></div>"""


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


def v2_html(d, maintenant, liste="reel"):
    if not d:
        return '<section class="card"><div class="empty">Carnet des prospects indisponible à ce scan (BloFin).</div></section>'
    leg = ('<span class="tfc" style="background:#10152A;border:2px solid #263155"><i class="dot" style="background:#FFEB3B;margin:0"></i><b>jaune</b> attend un LONG</span>'
           '<span class="tfc" style="background:#10152A;border:2px solid #263155"><i class="dot" style="background:#2962FF;margin:0"></i><b>bleu</b> attend un SHORT</span>'
           '<span class="tfc" style="background:#10152A;border:2px solid #4CAF50"><b>vert</b> bandes ouvertes</span>'
           '<span class="tfc" style="background:#10152A;border:2px solid #F23645"><b>rouge</b> bandes qui se referment</span>'
           '<span class="tfc" style="background:#F5F7FF;color:#06070D;border:2px solid #F5F7FF"><b>tight squeeze</b> (blanc)</span>'
           '<span class="tfc" style="background:#673AB7;color:#fff;border:2px solid #673AB7"><b>speed squeeze</b> (mauve)</span>'
           '<span class="tfc" style="background:#12260A;border:2px solid #4C8A1C;color:#B6FF3B"><b>↺</b> retournement probable</span>')
    regle = ('<div class="sub" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">'
             '<b>Côté :</b> 4H jaune + MSO 4H plat ou ↑ = LONG ; 4H bleu + MSO 4H plat ou ↓ = SHORT. <b>Avant revirement :</b> 4H jaune + MSO 4H ↓ = SHORT ; 4H bleu + MSO 4H ↑ = LONG. '
             '<b>Rebond ligne zéro 4H :</b> l’avpch touche zéro et repart d’où il vient ; il passe avant la couleur. <b>PRÊT :</b> la pente MSO 1H va dans le même sens. '
             '<b>Tight squeeze :</b> le 4H ne bloque rien ; en 1H, seuls la couleur 4H et le rebond 4H sont acceptés. '
             f'Survole ou touche une ligne pour sa chronologie ; ☆ pour « Mon suivi ». {leg}</div>')
    out = [regle]
    nom_l = "Carnet des prospects" if liste == "reel" else "Démo"
    titres = {"24": f"{nom_l} · Top gainers / losers 24 h (jusqu’à 20:00)",
              "48": f"{nom_l} · Top 48 h (top 24 h de la veille)",
              "72": f"{nom_l} · Top 72 h (top 24 h de l’avant-veille)"}
    for jour in ("24", "48", "72"):
        sec = f"{liste}_{jour}"
        if sec in d["grilles"]:
            out.append(grille_html(sec, titres[jour], d["grilles"][sec], maintenant))
    return "".join(out)


CHAMPS_TRD = [("smooth", "Smooth (adoucissement)", 1), ("lookback", "Lookback (ALMA)", 1), ("offset", "ALMA offset", 0.01),
              ("sigma", "ALMA sigma", 0.1), ("bmult", "Multiplicateur de bande", 0.1), ("blen", "Longueur de bande", 1),
              ("blanc_pct", "Tight squeeze : bande sous X % de sa moyenne", 5), ("blanc_moy", "Tight squeeze : moyenne sur N bougies", 1),
              ("bleu_pct", "Speed squeeze : bande à X % ou moins de son plus haut", 5), ("bleu_len", "Speed squeeze : plus haut des N bougies", 1),
              ("jaune_bougies", "Bougies de suite avant le rouge (bandes qui se referment)", 1)]


RANG_TITRE = {1: "PRÊT — rebond ligne zéro 4H", 2: "PRÊT — couleur 4H", 3: "PRÊT — avant revirement",
              4: "En attente du GO (pente MSO 1H)", 5: "Les autres"}
TIGHT_CHAMPS = (("1d", "td", "Daily", 86400), ("4h", "t4", "4H", 14400), ("1h", "t1", "1H", 3600), ("15m", "t15", "15 min", 900))
ENTETE_TIGHT = ('<div class="v2r hd"><span>État</span><span>★ Token · côté</span><span>24 h</span><span>Durée</span>'
                '<span>D · 4H · 1H · 15 min</span><span>Squeeze depuis</span></div>')


def ligne_tight(x, cle, maintenant, gr="tight"):
    """Une ligne de la page TIGHT SQUEEZE. cle = horizon de la section, None = favori hors squeeze."""
    t, L = x["token"], x["token"]["lect"]
    if x["etat"]:
        badge = etat_badges(x)
        lg = x["sens"] == "long"
        cote = (f'<span class="ltag" style="background:{"#262109" if lg else "#0A142A"};color:{"#FFEB3B" if lg else "#8FB0FF"}">'
                f'{"▲ LONG" if lg else "▼ SHORT"}</span>{force_tag(x)}')
    else:
        badge = '<span class="phase" style="background:#1A2340;color:#DCE2FF">NEUTRE</span>'
        cote = '<span class="ltag">4H neutre</span>'
    detail = " · ".join(x["manque"]) or "toutes les conditions sont réunies"
    duree_, quand_ = "", ""
    if cle:
        nom, lec = next((n, L[k]) for c, k, n, _ in TIGHT_CHAMPS if c == cle)
        n = lec.get("tight_n")
        duree_ = f'{n} bougie{"s" if n > 1 else ""}' if n else "—"
        quand_ = f'depuis {quand(lec["tight_ts"], maintenant)}' if lec.get("tight_ts") else ""
        cote += "".join(f'<span class="ltag" style="background:#F5F7FF;color:#06070D">aussi {e(o)}</span>' for o in x["tfs"] if o != nom)
    else:
        fins = [(L[k]["tight_fin"], n, s_) for _, k, n, s_ in TIGHT_CHAMPS if L.get(k) and L[k].get("tight_fin")]
        fins = [f for f in fins if maintenant - f[0] <= 60 * f[2]]       # sorties des 60 dernières bougies
        quand_ = "<br>".join(f'sorti du tight {n} : {quand(ts, maintenant)}' for ts, n, _ in sorted(fins, reverse=True)) or "pas de tight squeeze récent"
    mso = mso_txt(x) if x["etat"] else ""
    chips = tf_chip("D", L.get("td")) + tf_chip("4H", L.get("t4")) + tf_chip("1H", L.get("t1")) + tf_chip("15m", L.get("t15"))
    return f"""<div class="v2r{' lit' if x['etat'] == 'pret' else ''}{'' if cle else ' lhide'}" {_attr(t)} data-sym="{e(t['symbol'])}" data-gr="{gr}"><div class="col c-ph"><span>{badge}</span><span class="sub">{e(detail)}</span></div>
<div class="col c-tk"><span style="display:flex;align-items:center;gap:6px"><button type="button" class="star" data-sym="{e(t['symbol'])}" aria-label="Suivre {e(t['base'])}">☆</button><a class="h" style="font-size:16px" href="{tv(t['base'], config.V2_TV_PREFIXE)}" target="_blank" rel="noopener">{e(t['base'])}</a></span><span style="display:flex;gap:4px;flex-wrap:wrap">{cote}</span></div>
<span class="mono c-pct" style="font-size:16px;font-weight:700;color:{couleur_pct(t['pct24'])}">{num(t['pct24'], 1, True)}%</span>
<span class="c-sc mono" style="font-size:13px">{duree_}</span>
<div class="c-pa" style="display:flex;gap:6px;flex-wrap:wrap">{chips}<span class="sub" style="width:100%">{mso}</span></div>
<span class="c-dp" style="font-size:13px;color:#DCE2FF">{quand_}</span></div>"""


def tight_html(d, maintenant, liste="reel"):
    """V3.15 : page TIGHT SQUEEZE — toute la liste blofin, par horizon. V3.16 : aussi la liste démo."""
    cle_d, gr = ("tight", "tight") if liste == "reel" else ("tight_demo", "tightdemo")
    if not d or not d.get(cle_d):
        return '<section class="card"><div class="empty">Page TIGHT SQUEEZE indisponible à ce scan (BloFin).</div></section>'
    T = d[cle_d]
    nom_l = "toute ta liste blofin" if liste == "reel" else "ta liste démo"
    out = [f"""<div class="col"><span class="h" style="font-size:22px">TIGHT SQUEEZE · {nom_l}</span>
<span class="lbl">{T['nb']} tokens analysés · bougies fermées · mise à jour une fois par heure, le 15 min aussi · les étoiles sont les mêmes que sur la page principale</span></div>
<nav style="display:flex;gap:8px;flex-wrap:wrap" aria-label="Horizons">"""
           + "".join(f'<a class="pill" href="#t{c}" style="background:#0D1220;border:1px solid #263155;color:#F5F7FF">{n} · {len(T["sections"][c])}</a>' for c, _, n, _ in TIGHT_CHAMPS)
           + '<a class="pill" href="#sortis" style="background:#0D1220;border:1px solid #263155;color:#B6FF3B">★ Favoris sortis</a></nav>'
           + """<section class="card suivi" data-gr="{gr}" hidden style="border-color:#B6FF3B;display:flex;flex-direction:column;gap:8px"><h2>★ Mes favoris</h2>
<div class="scroll"><div class="suivi-corps" style="display:flex;flex-direction:column;gap:8px"></div></div></section>""".replace("{gr}", gr)]
    for c, _, n, _ in TIGHT_CHAMPS:
        lst, corps, prec = T["sections"][c], [], None
        for x in lst:
            if x["rang"] != prec:
                prec = x["rang"]
                corps.append(f'<div class="grp">{RANG_TITRE[prec]}</div>')
            corps.append(ligne_tight(x, c, maintenant, gr))
        prets = sum(x["etat"] == "pret" for x in lst)
        out.append(f"""<section class="card" id="t{c}" aria-label="Tight squeeze {n}" style="display:flex;flex-direction:column;gap:12px">
<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px"><h2>Tight squeeze {n}<span class="cnt" data-cnt="compte"></span></h2>
<span class="lbl"><b style="color:#B6FF3B">{prets} prêt(s)</b> · {len(lst)} token(s)</span></div>
<div class="scroll"><div style="display:flex;flex-direction:column;gap:8px">{ENTETE_TIGHT}{"".join(corps) or '<div class="empty">Aucun token en tight squeeze sur cet horizon.</div>'}</div></div></section>""")
    out.append(f"""<section class="card" id="sortis" style="display:flex;flex-direction:column;gap:12px;border-color:#4C8A1C"><h2>★ Favoris sortis du squeeze</h2>
<span class="sub">Tes favoris qui ne sont plus en tight squeeze sur aucun horizon. Ils restent ici tant que l’étoile est allumée.</span>
<div class="empty">Aucun favori sorti du squeeze.</div>
<div class="scroll"><div style="display:flex;flex-direction:column;gap:8px">{"".join(ligne_tight(x, None, maintenant, gr) for x in T["hors"])}</div></div></section>""")
    return "".join(out)


def _palm_col(lst, titre, coul, bord, fond, fige):
    """Une colonne Meilleurs ou Pires : rang · token · % (· % maintenant pour une journée figée)."""
    lignes = []
    for i, (t, v) in enumerate(lst, 1):
        lien = f'<a class="h" style="font-size:15px" href="{tv(t["base"], config.V2_TV_PREFIXE)}" target="_blank" rel="noopener">{e(t["base"])}</a>'
        now = (f'<span class="mono sub" title="Variation 24 h maintenant">maint. <span style="color:{couleur_pct(t["pct24"])}">{num(t["pct24"], 1, True)}%</span></span>'
               if fige else f'<span class="ltag">{e(t["secteur"])}</span>')
        lignes.append(f'<div class="pal" {_attr(t)}><span class="numr">#{i}</span>{lien}'
                      f'<span class="mono" style="font-weight:700;color:{couleur_pct(v)}">{num(v, 1, True)}%</span>{now}</div>')
    corps = "".join(lignes) or '<div class="empty">Aucun token.</div>'
    return (f'<section class="card" style="flex:1 1 420px;min-width:0;border-color:{bord};display:flex;flex-direction:column;gap:8px">'
            f'<h2><span style="padding:4px 12px;border-radius:10px;background:{fond};color:{coul};border:1px solid {bord}">{titre}</span>'
            f'<span class="cnt" data-cnt="compte"></span></h2>{corps}</section>')


def palmares_html(d, maintenant, liste="reel"):
    """V3.16 : meilleurs / pires de la liste selon le % seulement — live, journée 24 h figée, journée 72 h figée."""
    P = ((d or {}).get("palmares") or {}).get(liste)
    if not P:
        return '<section class="card"><div class="empty">Meilleurs / pires indisponibles à ce scan (BloFin).</div></section>'
    nom_l = "ta liste réelle" if liste == "reel" else "ta liste démo"
    nb_l = (d.get("nb_liste") or {}).get(liste, 0)
    out = [f"""<div class="col"><span class="h" style="font-size:22px">Meilleurs et pires · {nom_l}</span>
<span class="lbl">Classés selon le % seulement, aucune autre condition · {P['live']['nb']}/{nb_l} tokens BloFin avec un prix ·
une journée va de 20:00 à 20:00 (Toronto) et sa liste ne bouge plus après 20:00</span></div>
<nav style="display:flex;gap:8px;flex-wrap:wrap" aria-label="Horizons"><a class="pill" href="#plive" style="background:#0D1220;border:1px solid #263155;color:#F5F7FF">Live</a>
<a class="pill" href="#pj24" style="background:#0D1220;border:1px solid #263155;color:#F5F7FF">24 h</a>
<a class="pill" href="#pj72" style="background:#0D1220;border:1px solid #263155;color:#F5F7FF">72 h</a></nav>"""]
    def jour(ts_d, ts_f):
        return f"{date_courte(ts_d)} 20:00 → {date_courte(ts_f)} 20:00"
    blocs = (("live", "plive", "Live · variation 24 h en ce moment", f"mis à jour à chaque scan · {heure(maintenant)}", False),
             ("j24", "pj24", "24 h · dernière journée", None, True),
             ("j72", "pj72", "72 h · journée d’il y a 3 jours", None, True))
    for cle, ancre, titre, info, fige in blocs:
        b = P[cle]
        if fige:
            info = f"{jour(b['debut'], b['fin'])} · figée · {b['nb']} tokens avec l’historique complet"
        n = len(b["g"])
        out.append(f"""<div id="{ancre}" style="display:flex;flex-direction:column;gap:10px"><div class="col"><span class="h" style="font-size:19px">{titre}</span><span class="lbl">{e(info)}</span></div>
<div class="row2" style="align-items:stretch">{_palm_col(b["g"], f"▲ {n} meilleurs", "#B6FF3B", "#4C8A1C", "#12260A", fige)}{_palm_col(b["p"], f"▼ {len(b['p'])} pires", "#FF6B8E", "#8A1C3A", "#2A0A14", fige)}</div></div>""")
    return "".join(out)


def reglages_html(R):
    """Menu ⚙ : fenêtre de réglages. Enregistre data/reglages.json sur GitHub avec la clé de Dave."""
    from . import reglages as rg
    def champ(grp, cle, lib, pas):
        return (f'<label class="rgc"><span>{e(lib)}</span><input type="number" step="{pas}" data-rg="{grp}" data-k="{cle}" '
                f'value="{R[grp][cle]}"></label>')
    blocs = []
    for grp, titre in (("trd_15m", "TRD-DIV 15 min (page TIGHT SQUEEZE)"), ("trd_1h", "TRD-DIV 1H"), ("trd_4h", "TRD-DIV 4H"), ("trd_1d", "TRD-DIV daily")):
        blocs.append(f'<fieldset><legend>{titre}</legend>{"".join(champ(grp, k, l, p) for k, l, p in CHAMPS_TRD)}</fieldset>')
    blocs.append('<fieldset><legend>MSO, rebond et avantage</legend>'
                 + champ("mso_1h", "lissage", "MSO 1H court terme : lissage", 1) + champ("mso_1h", "seuil", "MSO 1H : pente se retourne après (points)", 0.5) + champ("mso_4h", "lissage", "MSO 4H : lissage", 1)
                 + champ("mso_4h", "seuil_plat", "MSO 4H : « plat » sous X points par bougie", 0.5)
                 + champ("rebond_4h", "tol_pct", "Rebond ligne zéro 4H : touche à ± X % de la bande", 1) + champ("rebond_4h", "valide", "Rebond ligne zéro 4H : valide N bougies 4H", 1)
                 + f'<label class="rgc"><span>Avantage speed squeeze : bougies avant la couleur</span><input type="number" step="1" data-k="avantage_blanc_bougies" value="{R["avantage_blanc_bougies"]}"></label>'
                 + f'<label class="rgc"><span>Mise en page TradingView ouverte au clic (code après /chart/)</span><input type="text" data-k="tv_layout" value="{e(R["tv_layout"])}"></label>'
                 + '</fieldset>')
    defauts = json.dumps(rg.DEFAUTS).replace("<", "\\u003c")
    return f"""<dialog id="rg" aria-label="Réglages"><form method="dialog" class="rgf" onsubmit="return false">
<div style="display:flex;justify-content:space-between;align-items:center;gap:10px"><span class="h" style="font-size:20px">⚙ Réglages du radar</span>
<button type="button" class="pill rgx" onclick="document.getElementById('rg').close()">Fermer</button></div>
<p class="sub">Les changements s’appliquent au scan suivant (à la prochaine heure). {'<b style="color:#FFC53D">Réglages modifiés en ce moment.</b>' if R.get('modifie') else 'Réglages par défaut en ce moment.'}</p>
<div class="rgg">{"".join(blocs)}</div>
<label class="rgc" style="max-width:520px"><span>Ta clé GitHub (gardée dans ce navigateur seulement)</span><input type="password" id="rgtok" autocomplete="off" placeholder="github_pat_…"></label>
<div style="display:flex;gap:10px;flex-wrap:wrap"><button type="button" class="pill rgb" id="rgsave">Enregistrer</button>
<button type="button" class="pill rgx" id="rgdef">Valeurs par défaut</button></div>
<p id="rgmsg" class="sub" role="status"></p></form>
<script type="application/json" id="rgdefauts">{defauts}</script></dialog>"""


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


PAGES = (("tight", "index.html", "Squeeze"), ("palmares", "palmares.html", "Meilleurs / pires"),
         ("tightdemo", "squeeze-demo.html", "Squeeze démo"), ("palmaresdemo", "palmares-demo.html", "Meilleurs / pires démo"))
ANCIENNES = {"tight.html": "index.html", "demo.html": "palmares-demo.html"}   # vieux favoris du navigateur


def generer(r):
    """V3.16 (spec Dave 29-12-2026) : 4 pages — squeeze réel (accueil), meilleurs/pires réel, squeeze démo,
    meilleurs/pires démo. Le carnet TRD-DIV n'est plus affiché (toujours calculé pour la feuille de match)."""
    chemin = None
    for cle, fichier, _ in PAGES:
        c = _generer(r, cle, fichier)
        chemin = chemin or c
    for vieux, neuf in ANCIENNES.items():
        with open(os.path.join(config.DOSSIER_SITE, vieux), "w", encoding="utf-8") as f:
            f.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={neuf}">'
                    f'<title>{config.NOM}</title><a href="{neuf}">{config.NOM}</a>')
    return chemin


def _generer(r, liste, fichier):
    global TV_LAYOUT
    try:
        TV_LAYOUT = r["v2"]["reglages"].get("tv_layout", "") or ""
    except (KeyError, TypeError, AttributeError):
        TV_LAYOUT = ""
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
<title>{config.NOM} · {next(n for c, _, n in PAGES if c == liste)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><div class="wrap">""")

    def lien_page(cle, href, nom):
        actif = cle == liste
        return (f'<a class="pill" href="{href}"{" aria-current=page" if actif else ""} style="background:{"#FFC53D" if actif else "#0D1220"};'
                f'border:1px solid #263155;color:{"#241800" if actif else "#FFC53D"};text-decoration:none">{nom}</a>')
    nav_demo = "".join(lien_page(c, f, n) for c, f, n in PAGES)
    # ─── En-tête ────────────────────────────────────────────────────────────
    p.append(f"""<header style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px">
<div style="display:flex;align-items:center;gap:14px">
<div style="width:44px;height:44px;border-radius:14px;background:#B6FF3B;display:flex;align-items:center;justify-content:center">
<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0B1400" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/></svg></div>
<div style="display:flex;flex-direction:column"><span class="h" style="font-size:26px;letter-spacing:-.5px">{config.NOM}</span>
<span class="lbl">Perps USDT Bitget · {r['nb_crypto']} crypto · {r['nb_tradfi']} TradFi</span></div></div>
<div style="display:flex;flex-wrap:wrap;gap:10px">
<a class="pill" href="mode-emploi.html" style="background:#0D1220;border:1px solid #263155;color:#22D3EE;text-decoration:none">Mode d’emploi</a>
{nav_demo}
<button type="button" class="pill" onclick="document.getElementById('rg').showModal()" style="background:#0D1220;border:1px solid #263155;color:#F5F7FF;cursor:pointer">⚙ Réglages</button>
<button type="button" class="pill" id="dskbtn" aria-pressed="false" title="ON : un clic sur un token copie son symbole (ex. BLOFIN:SQDUSDT.P) à coller dans la recherche de TradingView. OFF : le clic ouvre un onglet TradingView. Réglage gardé dans ce navigateur seulement." style="background:#B6FF3B;border:1px solid #263155;color:#0B1400;cursor:pointer">📋 Copier : ON</button>
<span class="pill" style="background:#0E1A12;border:1px solid #2E5A1A;color:#B6FF3B"><span style="width:8px;height:8px;border-radius:50%;background:#B6FF3B"></span>À jour · {heure(maj)} Toronto</span>
<span class="pill" style="background:#0D1220;border:1px solid #263155;color:#DCE2FF">Scan auto chaque heure (HH:07, bougies fermées)</span>
</div></header>""")

    # ─── Filtres ────────────────────────────────────────────────────────────
    btns = ['<button type="button" class="on" data-f="Tout">Tout</button>',
            '<button type="button" data-f="Crypto">Crypto</button>',
            '<button type="button" data-f="TradFi">TradFi</button>']
    for s in r["secteurs_filtres"]:
        btns.append(f'<button type="button" data-f="{e(s)}">{e(s)}</button>')
    p.append(f'<nav class="filters" aria-label="Filtres">{"".join(btns)}</nav><div id="fbanner" class="fbanner" role="status"></div>')

    fin = (f"""<footer class="sub" style="text-align:center;padding-top:8px">{config.NOM} V{config.VERSION} · classement TRD-DIV : BloFin · reste : Bitget (OI : OKX) · {r['nb_ok']} tokens analysés en {r['duree']:.0f} s · la page se recharge seule toutes les {config.PAGE_RECHARGE_SEC // 60} min</footer>"""
           f'</div><div id="dsktoast" role="status" aria-live="polite"></div><script>var TVL={json.dumps(TV_LAYOUT)};</script><script>{JS}</script></body></html>')
    if liste != "palmares":                        # V3.16 : squeeze réel / démo et meilleurs-pires démo, sans le reste
        if liste in ("tight", "tightdemo"):
            p.append(tight_html(r.get("v2"), maj, "reel" if liste == "tight" else "demo"))
        else:
            p.append(palmares_html(r.get("v2"), maj, "demo"))
        if r.get("v2"):
            p.append(reglages_html(r["v2"]["reglages"]))
        return _ecrire(p, fin, fichier)

    p.append(palmares_html(r.get("v2"), maj, "reel"))   # V3.16 : meilleurs / pires en premier, le reste dessous

    # ─── Météo ──────────────────────────────────────────────────────────────
    p.append(f"""<section class="grid4" aria-label="Météo du marché">
<div class="card" style="display:flex;align-items:center;gap:18px">{anneau(verts, v_coul)}
<div style="display:flex;flex-direction:column;gap:4px"><span class="lbl">Tokens verts 24 h</span>
<span class="h" style="font-size:22px;color:{v_coul}">{"Marché vert" if (verts or 0) >= 50 else "Marché rouge"}</span>
<span style="font-size:13px">{delta(me.get('verts_d4'))} en 4 h</span><span style="font-size:13px">{delta(me.get('verts_d24'))} en 24 h</span></div></div>
{btc_html(r.get("v2"))}
{meteo_liste_html(r.get("v2"))}<div class="card" style="display:flex;flex-direction:column;gap:10px"><span class="lbl">Funding moyen · OI total</span>
<div style="display:flex;align-items:baseline;gap:14px;flex-wrap:wrap"><span class="mono" style="font-size:28px;font-weight:700;color:#22D3EE">{num(f_moy * 100 if f_moy is not None else None, 4, True)}%</span>
<span class="mono" style="font-size:18px;color:#A78BFA">OI {num(oi_d, 1, True) + " %" if oi_d is not None else "—"} 24 h</span></div>
<span class="sub" style="font-size:13px">{"Foule plutôt longue" if (f_moy or 0) > 0.0001 else ("Foule plutôt courte" if (f_moy or 0) < -0.0001 else "Foule équilibrée")}</span></div>
</section>""")

    # ─── V2 : le carnet TRD-DIV n'est plus affiché (V3.16), seulement les réglages ─
    if r.get("v2"):
        p.append(reglages_html(r["v2"]["reglages"]))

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

    return _ecrire(p, fin, fichier)


def _ecrire(p, fin, fichier):
    p.append(fin)
    os.makedirs(config.DOSSIER_SITE, exist_ok=True)
    guide = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide", "mode-emploi.html")
    if os.path.exists(guide):                      # mode d'emploi publié avec la page
        shutil.copy(guide, os.path.join(config.DOSSIER_SITE, "mode-emploi.html"))
    chemin = os.path.join(config.DOSSIER_SITE, fichier)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("".join(p))
    return chemin

"""Render local-only HTML for human review. All generated content is text."""

import json
import os
import tempfile
from pathlib import Path


def render(path, report, rows):
    source = {(row["url"], row["paragraph"]): row["text"] for row in rows}

    def include_text(ref):
        return {**ref, "text": source[ref["url"], ref["paragraph"]]}

    view = {**report, "candidates": [
        {**candidate, "evidence": list(map(include_text, candidate["evidence"])),
         "opposing": list(map(include_text, candidate["opposing"]))}
        for candidate in report["candidates"]
    ]}
    payload = json.dumps(view, ensure_ascii=False).replace("<", r"\u003c")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        file = Path(tmp) / path.name
        file.write_text(PAGE.replace("REPORT_DATA", payload), encoding="utf-8")
        os.replace(file, path)


PAGE = """<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>BrainForge · Revisión de modelos mentales</title>
<style>
*{box-sizing:border-box}body{background:#f6f5ef;color:#172e30;font:16px/1.55 system-ui;margin:0}
header{background:#102f31;color:#f8fcfa;padding:30px 6vw}h1,h2{font:clamp(26px,3vw,42px)/1.1 Georgia;margin:10px 0}
small,h3{font:600 12px/1.5 monospace;letter-spacing:.07em;text-transform:uppercase}small{color:#97e1c6}
main{display:grid;grid-template-columns:minmax(230px,1fr) 2.4fr;gap:4vw;max-width:1280px;margin:30px auto;padding:0 4vw}
button,input{font:inherit;color:inherit;width:100%;text-align:left;border:0;border-bottom:1px solid #d6ddd8;
padding:12px;background:none;font-size:15px}input{background:white;border-radius:6px;margin-bottom:12px}
button,summary{cursor:pointer}button:hover,button.active{background:#cbe9dc}
h2{font-size:32px}h3{color:#37675d;margin:20px 0 6px}p{margin:5px 0}
article{padding:24px;background:white;border-left:4px solid #408878}article p{font:22px/1.4 Georgia}
details{padding:12px 16px;background:#e9eee9;margin:8px 0;overflow-wrap:anywhere}details p{color:#344d4b;font-size:15px}
a{display:inline-block;color:#0d645a;margin:9px 0}footer{margin:20px 0;color:#49605f;font-size:14px}
aside{padding:12px 15px;background:#f6e5c8;margin:18px 0}section{min-width:0}
@media(max-width:750px){main{display:block}nav{max-height:200px;overflow:auto;margin-bottom:20px}}
</style>
<header><small>BrainForge · Revisión local</small><h1>Modelos mentales candidatos</h1><p id="totals"></p></header>
<main><div><input type="search" placeholder="Buscar principio o canal" aria-label="Buscar principio o canal"><nav></nav></div>
<section aria-live="polite"></section></main>
<script>
const report=REPORT_DATA;
const section=document.querySelector("section"), nav=document.querySelector("nav");
const make=(parent,tag,text)=>{const el=document.createElement(tag);el.textContent=text;parent.append(el);return el};
const label=(n,word)=>n.toLocaleString("es-MX")+" "+word;
document.querySelector("#totals").textContent=[label(report.windows,"unidades"),label(report.videos,"videos"),
label(report.proposals,"propuestas iniciales"),label(report.candidates.length,"candidatos")].join("   ·   ");
function evidence(title,items){
 if(!items.length)return;
 make(section,"h3",title+" · "+items.length);
 for(const e of items){
 const box=make(section,"details",""),s=Math.floor(e.start_ms/1000);
 const time=Math.floor(s/60)+":"+String(s%60).padStart(2,"0");
 make(box,"summary",e.channel+" · "+time+" · párrafo "+e.paragraph);
 const link=make(box,"a","Abrir el video en este punto ↗");
 link.href=e.url;link.target="_blank";link.rel="noreferrer";
 make(box,"p",e.text);
 }}
function show(item,button){
 for(const b of nav.children)b.classList.toggle("active",b===button);
 section.replaceChildren();
 if(!item){make(section,"p","No hay resultados.");return}
 make(section,"h2",item.name);
 make(section,"aside",item.opposing.length?"Posible conflicto. Revisa los pasajes opuestos.":"Pendiente de revisión. No se ha verificado quién habla.");
 const principle=make(section,"article","");make(principle,"p",item.principle);
 make(section,"h3","Límite propuesto");make(section,"p",item.boundary);
 make(section,"h3","Cómo ponerlo a prueba");make(section,"p",item.test);
 if(item.related){make(section,"h3","Modelo editorial relacionado");make(section,"p",item.related)}
 make(section,"h3","Qué debilitaría la hipótesis");make(section,"p",item.falsifier);
 evidence("Pasajes de apoyo",item.evidence);evidence("Posible discrepancia",item.opposing);
 make(section,"footer","Síntesis automática de "+report.model+". Los pasajes son subtítulos automáticos en inglés. Canales distintos pueden reutilizar una misma entrevista. Los ejemplos y pruebas requieren revisión antes de su uso.");
}
const norm=s=>s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
function filter(q){
 nav.replaceChildren();
 for(const item of report.candidates){
 if(!norm(JSON.stringify(item)).includes(norm(q)))continue;
 const b=make(nav,"button",item.name);b.onclick=()=>show(item,b);
 }
 if(nav.firstChild)nav.firstChild.click();else show(null,null);
}
document.querySelector("input").oninput=e=>filter(e.target.value);filter("");
</script></html>"""

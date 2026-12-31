"use strict";

async function councilPage() {
  view.innerHTML = '<div id="council-page"><p>Recuperando el historial…</p></div>';
  const page = $("council-page");
  const labels = {proposed:"Propuesta",open:"En curso",blocked:"Bloqueado",done:"Completado",cancelled:"Cancelado"};
  const kinds = {forecast:"Predicción",outcome:"Evaluación",meeting:"Acta",commitment:"Compromiso",review:"Revisión semanal"};
  const fmt = n => n == null ? "Sin dato" : n.toLocaleString("es-MX", {maximumFractionDigits: 3});
  const dateLabel = iso => iso ? new Date(iso+"T12:00:00").toLocaleDateString("es-MX", {day:"numeric",month:"short",year:"numeric"}) : "Sin fecha";
  const expert = id => getExpert(id)?.name || id;
  const para = value => `<p class="minutes">${esc(value)}</p>`;
  let state;
  function outcomeText(o) {
    if (!o) return "";
    if (o.mode==="unused") return "No aplicada";
    if (o.mode==="uncertain") return "Sin comparación válida";
    return (o.hit?"Meta alcanzada":"Meta no alcanzada")+(o.concern?" · Con efectos adversos":"");
  }
  function assessment(o) {
    if (!o) return "";
    if (o.target!=null) return para(o.context)+para(o.metric+" · Base "+fmt(o.baseline)+" · Meta "+(o.direction==="min"?"≥ ":"≤ ")+fmt(o.target)+" · "+dateLabel(o.due))+
      para("Fuente inicial · "+o.baseline_source)+(o.confidence!=null?para("Probabilidad estimada · "+o.confidence+"%"):"");
    return `<b>${outcomeText(o)}</b>`+
      (o.actual!=null?para(dateLabel(o.day)+" · Resultado "+fmt(o.actual)+" · Cambio respecto a la base "+fmt(o.delta)+" · Resultado menos meta "+fmt(o.gap)):"")+
      para(o.advice)+para("Lección · "+o.lesson)+para(o.reviewer+" · "+o.evidence)+
      (o.meeting?para("Fuente · Acta #"+o.meeting):"")+
      (o.difference?para("Diferencia con el acta · "+o.difference):"")+
      (o.reason?para("Corrección de #"+o.replaces+" · "+o.reason):"");
  }
  function summary(l) {
    if(!l) return "";
    const due=l.pending.filter(t=>t.due_now).length;
    return `<div class="panel"><h3>Evaluación del consejo</h3>
      <p>${l.total ? l.hits+" de "+l.total+" metas alcanzadas · "+l.misses+" incumplidas · "+l.adverse+" con efectos adversos" : "Todavía no hay resultados comparables."}</p>
      <small>${l.pending.length} pendientes · ${due} para revisar · ${l.excluded} sin comparación válida</small>
      ${l.lessons.slice(0,3).map(t=>`<details><summary>${esc(t.metric)} · ${outcomeText(t)}</summary>${para(t.context)}${para(t.lesson)}${para(t.advice)}</details>`).join("")}
      ${l.scored?`<details><summary>Error de probabilidad (Brier) · ${l.brier} · ${l.scored} pronósticos</summary><p>Promedio del error al cuadrado entre probabilidad y resultado binario. Cero es el mínimo y uno el máximo. Con pocos casos evita extrapolar.</p></details>`:""}
      <small>El cumplimiento describe resultados observados. No demuestra que la acción los haya causado.</small></div>`;
  }
  function trialView(t) {
    const c=t.candidate;
    return `<div class="panel"><small>Predicción #${t.id} · ${esc(expert(t.expert)||"Consejo")} · ${esc(t.owner)}</small>
      <b>${esc(t.task)}</b>${assessment(t)}
      ${t.result?assessment(t.result):c?`<p class="note">Acta #${c.revision} · ${dateLabel(c.day)} · ${fmt(c.actual)} · ${c.hit?"Alcanza la meta":"No alcanza la meta"} · Pendiente de validar</p>`:
      para(t.due>state.today?"Medición prevista del "+dateLabel(t.due)+" al "+dateLabel(t.end):
      "Falta evidencia para el periodo del "+dateLabel(t.due)+" al "+dateLabel(t.end))}
      <button class="text" data-eval="${t.id}">${t.result?"Corregir evaluación":"Registrar resultado"}</button></div>`;
  }
  function prediction() {
    const eligible=state.items.filter(a=>!["cancelled","done"].includes(a.status));
    if(!eligible.length) return modal("<p>Registra primero un compromiso vigente.</p>");
    const select=state.review.metrics.map(m=>`<option>${esc(m.label)}</option>`).join("");
    modal(`<h2>Fijar una predicción</h2><p>Registrar la prueba no autoriza la ejecución. La meta y el plazo quedan fijos.</p>
      <form id="record-form" class="form">
      <label>Recomendación del plan o compromiso<select name="item">${eligible.map(a=>`<option value="${esc(a.id)}">${esc(a.task)}</option>`).join("")}</select></label>
      <label>Indicador<select name="metric">${select}</select></label>
      <div id="precedents"></div>
      <label>Hipótesis y contexto comparable<textarea name="context" maxlength="600" required></textarea></label>
      <div class="chair-grid"><label>Valor inicial<input name="baseline" step="any" type="number" required></label>
      <label>Fuente y fecha inicial<input name="baseline_source" maxlength="600" required></label></div>
      <div class="chair-grid"><label>Condición<select name="direction"><option value="min">Al menos (≥)</option><option value="max">Como máximo (≤)</option></select></label>
      <label>Meta<input type="number" step="any" name="target" required></label></div>
      <label>Inicio de evaluación (7 días)<input type="date" name="due" required></label>
      <label>Probabilidad de alcanzar la meta en % (opcional)<input type="number" min="0" max="100" step="any" name="confidence"></label>
      <p role="alert"></p><button type="submit" class="primary">Guardar predicción</button></form>`);
    const form=$("record-form");
    const recall=()=>{
      const item=eligible.find(a=>a.id===form.elements.namedItem("item").value);
      const m=state.review.metrics.find(x=>x.label===form.elements.metric.value);
      const prior=state.review.learning.lessons.filter(x=>x.item===item.id||x.metric===m.label);
      const refs=state.library?.by_metric?.[m.label] || [];
      const linked=state.library?.cards.filter(c=>refs.includes(c.id)) || [];
      $("precedents").innerHTML=para(item.test)+institutionalBrief(linked)+(m.value!=null?para("Última acta · "+dateLabel(state.review.last)+" · "+fmt(m.value)):"")+
        prior.slice(0,3).map(t=>`<div class="note"><b>Antecedente #${t.id} · ${outcomeText(t)}</b>${para(t.context)}${para(t.lesson)}${para(t.advice)}</div>`).join("");
    };
    form.elements.namedItem("item").onchange=recall;
    form.elements.metric.onchange=()=>{
      form.elements.baseline.value=form.elements.baseline_source.value=form.elements.target.value="";
      recall();
    };
    recall();
    save("forecast",v=>({...v,baseline:Number(v.baseline),target:Number(v.target),confidence:v.confidence===""?null:Number(v.confidence)}));
  }
  function outcome(t) {
    const c=t.candidate;
    modal(`<h2>Evaluar la recomendación</h2>${para(t.task)}${assessment(t)}
      <p>Usa únicamente resultados reales del ${dateLabel(t.due)} al ${dateLabel(t.end)}. Si el caso fue simulado, selecciona «Sin comparación válida».</p>
      <form class="form" id="record-form">
      <label>Aplicación<select name="mode" required><option value="">Seleccionar…</option>
      ${state.today>=t.due?'<option value="applied">Aplicada con datos reales comparables</option>':""}
      <option value="uncertain">Sin comparación válida</option><option value="unused">No se aplicó</option></select></label>
      <div id="measurement"></div>
      <label>Evidencia o motivo documentado<input name="evidence" required maxlength="600"></label>
      <label>Lección para la próxima sesión y factores externos<textarea name="lesson" required maxlength="600"></textarea></label>
      <label>Responsable de la revisión<input name="reviewer" required maxlength="120"></label>
      ${t.result?'<label>Motivo de la corrección<input name="reason" maxlength="600" required></label>':""}
      <p role="alert"></p><button class="primary" type="submit">Guardar evaluación</button></form>`);
    const form=$("record-form");
    form.elements.mode.onchange=()=>{
      $("measurement").innerHTML=form.elements.mode.value!=="applied"?"":`
        <label>Fuente<select name="source">${c?`<option value="minutes">Acta #${c.revision} · ${dateLabel(c.day)} · ${fmt(c.actual)}</option>`:""}
        <option value="manual">Medición documentada</option></select></label><div id="manual-reading"></div>
        <label>Efectos adversos<select required name="concern"><option value="">Seleccionar…</option><option value="no">Sin efectos adversos observados</option><option value="yes">Se detectaron efectos adversos</option></select></label>`;
      if(!form.elements.source) return;
      form.elements.source.onchange=()=>{
        $("manual-reading").innerHTML=form.elements.source.value==="manual"?`
          <label>Fecha observada<input type="date" required min="${t.due}" max="${t.end<state.today?t.end:state.today}" name="observed"></label>
          <label>Valor observado<input type="number" step="any" name="actual" required></label>
          ${c?'<label>Si difiere del acta, explica por qué<input name="difference" maxlength="600"></label>':""}`:"";
      };
      form.elements.source.onchange();
    };
    save("outcome",v=>({...v,forecast:t.id,meeting:c?.revision,actual:Number(v.actual),concern:v.concern==="yes"}));
  }
  function reportBlock(r) {
    return `<div class="note"><b>Revisión de estrategia · ${esc(expert(r.chairman))}</b>
      <p>${esc(r.strategy)}</p>
      ${r.last ? `<small>Última acta · ${dateLabel(r.last)}</small>${para(r.decision)}
      <b>Prioridad acordada</b>${para(r.focus)}${r.dissent ? "<b>Disenso</b>"+para(r.dissent) : ""}` :
        "<p>Todavía no se ha registrado la reunión inicial.</p>"}
      ${r.warnings.map(w=>`<p><b>•</b> ${esc(w)}</p>`).join("")}
      <details><summary>Preguntas para la próxima sesión</summary><ol>${r.agenda.map(q=>`<li>${esc(q)}</li>`).join("")}</ol></details></div>
      ${institutionalBrief(r.institution)}
      ${summary(r.learning)}
      <div class="panel"><h3>Indicadores semanales</h3>
      <p>Último registro comparado con el último disponible de una semana previa.</p>
      <div class="council-scroll"><table><thead><tr><th>Indicador</th><th>${r.previous ? dateLabel(r.previous) : "Anterior"}</th><th>${r.last ? dateLabel(r.last) : "Actual"}</th><th>Cambio</th></tr></thead>
      <tbody>${r.metrics.map(m=>`<tr><td>${esc(m.label)}</td><td>${fmt(m.previous)}</td><td>${fmt(m.value)}</td><td>${m.delta==null?"—":(m.delta>0?"+":"")+fmt(m.delta)}</td></tr>`).join("")}</tbody></table></div></div>`;
  }
  function actionRow(a,day,edit=false) {
    const late=["open","blocked"].includes(a.status) && a.due < day;
    return `<div class="panel"><small>${esc(labels[a.status])} · ${esc(a.owner)} · ${a.due?dateLabel(a.due):"Día "+a.day} ${late?"· Vencido":""}</small>
      <b>${esc(a.task)}</b>${para(a.test)}${a.evidence ? para(a.evidence) : ""}
      ${edit?`<button class="text" data-action-id="${esc(a.id)}">${a.status==="proposed"?"Revisar propuesta":"Actualizar compromiso"}</button>`:""}</div>`;
  }
  function render(data) {
    state=data;
    const r=data.review;
    const priority = a => a.status==="blocked"?0:a.status==="open"?1:a.status==="proposed"?2:3;
    const sorted=[...data.items].sort((a,b)=>priority(a)-priority(b)||a.due.localeCompare(b.due));
    page.innerHTML=head(data.name,"Preside "+expert(r.chairman)+" · "+data.members.length+" perfiles documentales · Próxima revisión "+dateLabel(data.next))+
      `<div class="tools"><button class="primary" id="meeting-add">Registrar reunión</button>
      <button class="secondary" id="action-add">Nuevo compromiso</button>
      <button class="text" data-go="chair">Estrategia y simulador</button></div>
      <div class="council-counts">${[[r.active,"Activos"],[r.overdue.length,"Vencidos"],[r.blocked.length,"Bloqueados"],[r.upcoming.length,"Vencen en 7 días"]].map(([n,t])=>`<div class="panel"><strong>${n}</strong><small>${t}</small></div>`).join("")}</div>
      <div class="tools">${[["agenda","Revisión"],["tasks","Compromisos"],["learn","Aprendizaje"],...(data.library?[["library",libraryLabel("Memoria institucional","Institutional memory")]]:[]),["log","Memoria"]].map(([id,label])=>`<button class="secondary" data-tab="${id}">${label}</button>`).join("")}</div>
      <section id="agenda">${reportBlock(r)}
      <h2>Para resolver</h2>${sorted.filter(a=>priority(a)<2).map(a=>actionRow(a,data.today,true)).join("")||"<p>Sin compromisos activos.</p>"}
      ${r.proposed?`<button class="text" data-tab="tasks">Revisar ${r.proposed} propuestas del plan de 90 días</button>`:""}</section>
      <section id="tasks"><p>Las propuestas del plan requieren responsable y fecha antes de contabilizarse. Los cambios conservan el historial.</p>
      ${sorted.map(a=>actionRow(a,data.today,true)).join("")}</section>
      <section id="learn"><p>Define cómo comprobar una recomendación antes de conocer el resultado. El consejo recuperará los antecedentes del indicador o compromiso en pruebas posteriores.</p>
      <button class="primary" id="predict">Fijar una predicción</button>${summary(r.learning)}
      ${state.trials.map(trialView).join("")}</section>
      <section id="library"></section>
      <section id="log"><div class="tools"><input type="search" id="council-search" placeholder="Buscar en títulos y fechas" aria-label="Buscar en títulos y fechas"></div>
      <div class="list">${data.history.map(h=>`<button data-log="${h.revision}"><div><small>${dateLabel(h.day)} · ${kinds[h.kind]}</small><strong>${esc(h.title)}</strong></div></button>`).join("")||"<p>Aquí aparecerán las actas, las revisiones y los cambios de compromisos.</p>"}</div></section>`;
    libraryPage(data.library, page.querySelector("#library"));
    $("predict").onclick=prediction;
    page.querySelectorAll("[data-eval]").forEach(b=>b.onclick=()=>outcome(data.trials.find(t=>t.id===Number(b.dataset.eval))));
    $("meeting-add").onclick=meeting;
    $("action-add").onclick=()=>commitment();
    $("council-search").oninput=e=>page.querySelectorAll("[data-log]").forEach(b=>b.hidden=!norm(b.textContent).includes(norm(e.target.value)));
    page.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
    page.querySelectorAll("[data-action-id]").forEach(b=>b.onclick=()=>commitment(data.items.find(a=>a.id===b.dataset.actionId)));
    page.querySelectorAll("[data-log]").forEach(b=>b.onclick=async()=>{
      try {
        const row=await api("council/detail",{revision:Number(b.dataset.log)});
        modal(`<small>${dateLabel(row.day)}</small><h2>${esc(row.title)}</h2>
          ${row.report ? reportBlock(row.report) : ""}${assessment(row.assessment)}${institutionalBrief(row.institution)}
          ${row.notes ? `<b>Participantes</b>${para(row.participants)}<b>Objetivo</b>${para(row.objective)}
            <b>Discusión</b>${para(row.notes)}<b>Decisión</b>${para(row.decision)}
            <b>Próxima prioridad</b>${para(row.focus)}${row.dissent ? "<b>Disenso</b>"+para(row.dissent):""}
            ${Object.entries(row.metrics).map(([k,v])=>para(k+" · "+fmt(v))).join("")}` : ""}
          <h3>Compromisos al registrar</h3>${row.items.filter(a=>!row.changed||a.id===row.changed).map(a=>actionRow(a,row.day)).join("")}`);
      } catch(err) {modal(problem(err));}
    });
    tab("agenda");
  }
  function tab(id) {
    page.querySelectorAll("section").forEach(el=>el.hidden=el.id!==id);
    page.querySelectorAll(".tools [data-tab]").forEach(b=>b.className=b.dataset.tab===id?"primary":"secondary");
  }
  function taskFields(a,optional=false) {
    const required=optional?"":"required";
    return `${a?para(a.task)+para(a.test):`<label>Compromiso<input name="task" maxlength="600" ${required}></label><label>Criterio para cerrarlo<input name="test" maxlength="600" ${required}></label>`}
    <div class="chair-grid"><label>Responsable<input name="owner" value="${esc(a?.owner)}" maxlength="100" ${required}></label>
    <label>Vencimiento<input type="date" name="due" value="${esc(a?.due)}" ${required}></label></div>`;
  }
  function save(action,make) {
    const form=$("record-form");
    const revision=state.revision;
    form.onsubmit=async e=>{
      e.preventDefault();
      const submit=form.querySelector("[type=submit]");
      submit.disabled=true;
      try {
        const values=Object.fromEntries(new FormData(form));
        const result=await api("council/"+action,{...make(values),revision});
        if (page.isConnected) {render(result);tab(action==="meeting"?"log":action==="commitment"?"tasks":"learn");}
        if(form.isConnected)popup.close();
      } catch(err) {form.querySelector("[role=alert]").textContent=err.message;submit.disabled=false;}
    };
  }
  function commitment(a) {
    modal(`<h2>${a?"Revisar compromiso":"Nuevo compromiso"}</h2><form class="form" id="record-form">${taskFields(a)}
    <label>Estado<select name="status">${["open","blocked","done","cancelled"].map(k=>`<option value="${k}" ${a?.status===k?"selected":""}>${labels[k]}</option>`).join("")}</select></label>
    <label>Evidencia o motivo del cambio<textarea maxlength="600" name="evidence" placeholder="Obligatorio para bloquear, completar o cancelar"></textarea></label>
    <p role="alert"></p><button class="primary" type="submit">Guardar compromiso</button></form>`);
    save("commitment",v=>({...v,id:a?.id}));
  }
  function meeting() {
    const r=state.review;
    modal(`<h2>Registrar reunión</h2>
      ${state.last ? "<b>Decisión anterior</b>"+para(state.last.decision)+"<b>Prioridad pendiente</b>"+para(state.last.focus):""}
      ${institutionalBrief(r.institution)}
      ${summary(r.learning)}
      ${r.dissent ? "<b>Disenso por revisar</b>"+para(r.dissent):""}
      <p>${r.active} compromisos activos · ${r.overdue.length} vencidos · ${r.blocked.length} bloqueados</p>
      ${state.items.filter(a=>["open","blocked"].includes(a.status)).map(a=>para(a.owner+" · "+dateLabel(a.due)+" · "+a.task)).join("")}
      <form class="form" id="record-form">
      <label>Fecha<input type="date" name="day" required value="${state.today}" min="${state.last?.day||""}" max="${state.today}"></label>
      <label>Título<input name="title" maxlength="160" required></label>
      <label>Participantes reales<input name="participants" maxlength="500" required></label>
      <label>Discusión y evidencias<textarea name="notes" maxlength="5000" required></textarea></label>
      <label>Decisión o asunto aplazado<textarea name="decision" maxlength="2500" required></textarea></label>
      <label>Disenso pendiente<textarea name="dissent" maxlength="1200"></textarea></label>
      <label>Prioridad para la próxima sesión<input name="focus" maxlength="900" required></label>
      <details><summary>Indicadores de esta semana</summary>
      <p>Deja vacías las mediciones desconocidas.</p>
      <div class="chair-grid">${r.metrics.map((m,i)=>`<label>${esc(m.label)}<input type="number" step="any" name="m${i}"></label>`).join("")}</div>
      <div id="legacy-controls"></div></details>
      <details><summary>Añadir un compromiso al acta</summary>${taskFields(null,true)}</details>
      <p>El acta se conserva como registro histórico. Las correcciones se anotan en otra sesión.</p>
      <p role="alert"></p><button class="primary" type="submit">Guardar acta</button></form>`);
    save("meeting",v=>({...v,metrics:r.metrics.map((_,i)=>v["m"+i]===""?null:Number(v["m"+i])),
      followup:v.task||v.test||v.owner||v.due?{task:v.task,test:v.test,owner:v.owner,due:v.due}:null}));
    importMetrics();
  }
  async function importMetrics() {
    const controls=$("legacy-controls");
    try {
      const data=await api("chair",{scenario:true});
      const p=data.scenario;
      const old=JSON.parse(localStorage.getItem("bf-chair-v1/"+JSON.stringify([data.objective,data.session.chairman,p.actions]))||"{}");
      const weeks=Array.from({length:13},(_,i)=>i+1).filter(w=>p.metrics.some((_,j)=>old["w"+w+"-"+j]));
      if (!weeks.length || !controls.isConnected) return;
      controls.innerHTML="<p>Rellenar campos vacíos con valores del plan de 90 días de este navegador</p>"+weeks.map(w=>`<button type="button" class="text" data-week-import="${w}">Semana ${w}</button>`).join(" ");
      controls.querySelectorAll("button").forEach(b=>b.onclick=()=>p.metrics.forEach((_,i)=>{
        const input=controls.closest("form").elements["m"+i];
        if(!input.value)input.value=old["w"+b.dataset.weekImport+"-"+i]||"";
      }));
    } catch { /* The existing notebook remains optional. */ }
  }
  try { render(await api("council/state")); } catch(err) {page.innerHTML=problem(err);}
}


// The bilingual controls never translate internal source text or company names.
function libraryLabel(es, en) {
  return document.documentElement.lang === "en" ? en : es;
}

function institutionalKind(code) {
  const names = {
    tension:["Criterios por conciliar","Reconcile before deciding"],
    historical:["Antecedente histórico","Historical record"],
    proposal:["Propuesta","Proposal"],
    open:["Pendiente de validar","Needs validation"],
    synthetic:["Simulación · sin valor operativo","Simulation only"],
    superseded:["Versión anterior","Earlier version"]
  };
  return libraryLabel(...names[code]);
}

function institutionalCards(cards, expand=false) {
  if (!cards?.length) return "";
  return cards.map(c=>`<details class="panel" ${expand?"open":""}>
    <summary><small>${institutionalKind(c.kind)}</small><b>${esc(c.title)}</b></summary>
    <p>${esc(c.summary)}</p><b>${esc(c.question)}</b>
    ${c.citations.map(ref=>`<div class="source-note"><small>${esc(ref.name)} · ${esc(ref.locator)}</small>
    ${ref.excerpt ? `<p>${esc(ref.excerpt)}</p>`:""}
    <small>SHA-256 · ${esc(ref.sha256.slice(0,12))}</small></div>`).join("")}
    </details>`).join("");
}

function institutionalBrief(cards) {
  if (!cards?.length) return "";
  return `<details class="panel"><summary><b>${libraryLabel("Contexto institucional","Institutional context")} · ${cards.length}</b></summary>
    <p>${libraryLabel("Referencias para contrastar. Confirma vigencia y autoridad antes de actuar.","Check currency and approval authority before acting.")}</p>
    ${institutionalCards(cards)}</details>`;
}

function libraryPage(library, target) {
  if(!library || !target) return;
  const t=libraryLabel;
  if(library.error) {
    target.textContent=t("Biblioteca retenida. Revisa el archivo de configuración local.","Library unavailable. Check its local configuration.");
    return;
  }
  const {sources,cards,withheld}=library;
  const kinds=[...new Set(cards.map(c=>c.kind))];
  target.innerHTML=`<div class="panel form">
    <h2>${t("Memoria institucional","Institutional memory")}</h2>
    <p>${cards.length} ${t("fichas disponibles","available records")} · ${sources.length} ${t("archivos locales","local files")} · ${withheld} ${t("fichas retenidas","withheld records")}</p>
    <small>${t("Las fuentes se comprueban al abrir el consejo. Las propuestas requieren validación. Simulaciones y versiones anteriores quedan fuera de la agenda.","Sources are checked on opening the council. Proposals need validation. Simulations and older versions are excluded from the agenda.")}</small>
    <details><summary>${t("Estado de los originales","Original file status")}</summary>
    ${sources.map(s=>`<p>${esc(s.name)} · ${s.status==="verified"?t("Coincide","Matched"):s.status==="changed"?t("Cambió","Changed"):t("No disponible","Missing")}</p>`).join("")}</details>
    <div class="chair-grid"><label>${t("Buscar tema o documento","Search topics or files")}<input id="library-search" type="search" maxlength="300"></label>
    <label>${t("Tipo de referencia","Record type")}<select id="library-kind"><option value="">${t("Todos","All")}</option>
    ${kinds.map(k=>`<option value="${k}">${institutionalKind(k)}</option>`).join("")}</select></label></div></div>
    <div id="library-results" aria-live="polite"></div>`;
  const query=target.querySelector("#library-search"), kind=target.querySelector("#library-kind");
  function search() {
    const words=norm(query.value).trim().split(/\s+/).filter(Boolean);
    const hits=cards.filter(c=>{
      const content=norm([c.title,c.tags,c.summary,c.question,...c.citations.map(s=>s.name+" "+s.locator)].join(" "));
      return (!kind.value||c.kind===kind.value)&&words.every(w=>content.includes(w));
    });
    target.querySelector("#library-results").innerHTML=institutionalCards(hits,hits.length===1)||
      `<p>${t("Ninguna ficha coincide.","No matching record.")}</p>`;
  }
  query.oninput=kind.onchange=search;
  search();
}

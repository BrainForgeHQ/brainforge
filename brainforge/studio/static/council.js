"use strict";

async function councilPage() {
  view.innerHTML = '<div id="council-page"><p>Recuperando el historial…</p></div>';
  const page = $("council-page");
  const labels = {proposed:"Propuesta",open:"En curso",blocked:"Bloqueado",done:"Completado",cancelled:"Cancelado"};
  const kinds = {meeting:"Acta",commitment:"Compromiso",review:"Revisión semanal"};
  const fmt = n => n == null ? "Sin dato" : n.toLocaleString("es-MX", {maximumFractionDigits: 3});
  const dateLabel = iso => iso ? new Date(iso+"T12:00:00").toLocaleDateString("es-MX", {day:"numeric",month:"short",year:"numeric"}) : "Sin fecha";
  const expert = id => getExpert(id)?.name || id;
  const para = value => `<p class="minutes">${esc(value)}</p>`;
  let state;
  function reportBlock(r) {
    return `<div class="note"><b>Revisión de estrategia · ${esc(expert(r.chairman))}</b>
      <p>${esc(r.strategy)}</p>
      ${r.last ? `<small>Última acta · ${dateLabel(r.last)}</small>${para(r.decision)}
      <b>Prioridad acordada</b>${para(r.focus)}${r.dissent ? "<b>Disenso</b>"+para(r.dissent) : ""}` :
        "<p>Todavía no se ha registrado la reunión inicial.</p>"}
      ${r.warnings.map(w=>`<p><b>•</b> ${esc(w)}</p>`).join("")}
      <details><summary>Preguntas para la próxima sesión</summary><ol>${r.agenda.map(q=>`<li>${esc(q)}</li>`).join("")}</ol></details></div>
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
      <div class="tools">${[["agenda","Revisión"],["tasks","Compromisos"],["log","Memoria"]].map(([id,label])=>`<button class="secondary" data-tab="${id}">${label}</button>`).join("")}</div>
      <section id="agenda">${reportBlock(r)}
      <h2>Para resolver</h2>${sorted.filter(a=>priority(a)<2).map(a=>actionRow(a,data.today,true)).join("")||"<p>Sin compromisos activos.</p>"}
      ${r.proposed?`<button class="text" data-tab="tasks">Revisar ${r.proposed} propuestas del plan de 90 días</button>`:""}</section>
      <section id="tasks"><p>Las propuestas del plan requieren responsable y fecha antes de contabilizarse. Los cambios conservan el historial.</p>
      ${sorted.map(a=>actionRow(a,data.today,true)).join("")}</section>
      <section id="log"><div class="tools"><input type="search" id="council-search" placeholder="Buscar en títulos y fechas" aria-label="Buscar en títulos y fechas"></div>
      <div class="list">${data.history.map(h=>`<button data-log="${h.revision}"><div><small>${dateLabel(h.day)} · ${kinds[h.kind]}</small><strong>${esc(h.title)}</strong></div></button>`).join("")||"<p>Aquí aparecerán las actas, las revisiones y los cambios de compromisos.</p>"}</div></section>`;
    $("meeting-add").onclick=meeting;
    $("action-add").onclick=()=>commitment();
    $("council-search").oninput=e=>page.querySelectorAll("[data-log]").forEach(b=>b.hidden=!norm(b.textContent).includes(norm(e.target.value)));
    page.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
    page.querySelectorAll("[data-action-id]").forEach(b=>b.onclick=()=>commitment(data.items.find(a=>a.id===b.dataset.actionId)));
    page.querySelectorAll("[data-log]").forEach(b=>b.onclick=async()=>{
      try {
        const row=await api("council/detail",{revision:Number(b.dataset.log)});
        modal(`<small>${dateLabel(row.day)}</small><h2>${esc(row.title)}</h2>
          ${row.report ? reportBlock(row.report) : ""}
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
        if (page.isConnected) {render(result);tab(action==="meeting"?"log":"tasks");}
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

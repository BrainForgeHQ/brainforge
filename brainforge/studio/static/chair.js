"use strict";

function chairPage() {
  const options = db.experts.map(e =>
    `<option value="${esc(e.id)}" ${e.id === "harnish" ? "selected" : ""}>${esc(e.name)}</option>`).join("");
  view.innerHTML = head("Board Chairman", "Elige quién dirige la sesión. BrainForge propone participantes, contrasta criterios y prepara un plan de 90 días.") +
    `<details class="panel form" ${db.strategy ? "" : "open"}><summary>Preparar otra sesión</summary>
    <form class="form" id="chair-form">
    <label>Presidencia<select id="chair-id">${options}</select></label>
    <label>Objetivo<textarea id="chair-goal" maxlength="1200" required>¿Cómo escalar la oferta, proteger la caja y medir la rentabilidad sin deteriorar la experiencia del cliente?</textarea></label>
    <label>Máximo de participantes, incluida la presidencia<input id="chair-size" type="number" min="2" max="8" value="5"></label>
    <label class="tick"><input type="checkbox" id="chair-signed">Solo fuentes firmadas</label>
    <div class="tools"><button class="primary">Convocar por objetivo</button>
    ${db.strategy ? '<button id="strategy" type="button" class="secondary">Volver al ejercicio local</button>' : ""}</div></form></details>
    <div id="chair-output" aria-live="polite"></div>`;
  const output = $("chair-output");
  if (db.council) output.insertAdjacentHTML("beforebegin", '<div class="tools"><button class="primary" data-go="council">Abrir consejo permanente</button></div>');
  let request = 0;
  async function prepare(data) {
    const id = ++request;
    output.innerHTML = '<p class="busy">Consultando evidencia…</p>';
    try {
      const result = await api("chair", data);
      if (id === request && output.isConnected) renderChair(output, result);
    } catch (err) {
      if (id === request) output.innerHTML = problem(err);
    }
  }
  $("chair-form").onsubmit = event => {
    event.preventDefault();
    prepare({chairman: $("chair-id").value, objective: $("chair-goal").value,
      size: Number($("chair-size").value), signed: $("chair-signed").checked});
  };
  if (db.strategy) {
    $("strategy").onclick = () => prepare({scenario:true});
    prepare({scenario:true});
  }
}

function renderChair(output, data) {
  const {session:s, scenario:p, positions} = data;
  const name = id => esc(getExpert(id)?.name || id);
  const money = n => n.toLocaleString("en-US", {style:"currency", currency:"USD", maximumFractionDigits:0});
  const header = `<div class="panel"><small>PRESIDENCIA · ${name(s.chairman)} · ${positions.length} participantes</small>
    <h2>${esc(p?.title || "Agenda del board")}</h2><p>${esc(data.objective)}</p>
    <small>Simulación editorial de BrainForge. Las preguntas y tareas son propuestas para revisión humana.</small></div>`;
  if (s.missing.length) {
    output.innerHTML = header + `<p class="note">Falta evidencia para ${s.missing.map(name).join(", ")}. Ajusta el objetivo o revisa el filtro. No se emitió un plan.</p>`;
    return;
  }
  const rows = p?.actions || s.actions.map(a => [a.expert,a.due,a.owner,a.task,a.indicator]);
  const lead = positions.find(v => v.expert === s.chairman).guidance[0];
  output.innerHTML = header + institutionalBrief(data.institution) +
    `<div class="note"><b>Pregunta de apertura</b><p class="big">${esc(s.opening)}</p>
    <p>${esc(p?.stance || lead.application)}</p>
    <details><summary>Fuentes de la presidencia</summary>${lead.sources.map(noteLink).join("")}</details></div>` +
    (p ? `<div class="chair-grid">${p.pillars.map(([k,v])=>`<div class="panel"><h3>${esc(k)}</h3><p>${esc(v)}</p></div>`).join("")}</div>
    <div id="scenario-model" class="panel"></div>` : "") +
    `<h2>Preguntas para la mesa</h2><p>Abre cada intervención para comparar su prueba con la pregunta de presidencia.</p>
    ${s.agenda.map(a => `<details class="panel"><summary><b>${name(a.expert)}</b> · ${esc(p?.questions[a.expert] || a.check)}</summary>
    <p>${esc(a.proposal)}</p><b>Comprobación</b><p>${esc(a.check)}</p><b>Réplica de ${name(s.chairman)}</b>
    <p>${esc(a.countercheck)}</p>${institutionalCards(a.institution)}${a.sources.map(noteLink).join("")}</details>`).join("")}
    ${p ? '<h2>Cómo resolver desacuerdos</h2>' + p.conflicts.map(([k,v,r])=>`<div class="panel"><h3>${esc(k)}</h3><small>${esc(v)}</small><p>${esc(r)}</p></div>`).join("") : ""}
    <h2>Plan de 90 días</h2><p>${esc(p?.cadence || "Revisión semanal de resultados y bloqueos. La última sesión define la acción siguiente.")}</p>
    <p>${esc(s.rule)}</p>
    <small>Registra el resultado y su evidencia. Los cambios se guardan solo en este navegador y no modifican el catálogo.</small>
    ${p?.metrics ? weeklyInputs(p.metrics) : ""}
    <div id="chair-actions">${rows.map(([id,day,owner,task,indicator],i)=>`<div class="panel form">
      <small>DÍA ${day} · ${name(id)}</small><b>${esc(task)}</b><p>${esc(indicator)}</p>
      ${data.memory?.[task] ? `<div class="note"><b>Memoria del consejo · #${data.memory[task].revision}</b>
        <p>${esc(data.memory[task].context)}</p><p>${esc(data.memory[task].lesson)}</p>
        <p>${esc(data.memory[task].advice)}</p><b>${esc(data.memory[task].question)}</b></div>` : ""}
      <div class="chair-grid"><label>Responsable<input maxlength="90" data-key="owner${i}" value="${esc(owner)}"></label>
      <label>Resultado<select data-key="state${i}"><option value="">Pendiente</option><option value="ok">Cumple</option><option value="fail">No cumple</option><option value="conflict">En disputa</option></select></label></div>
      <label>Evidencia y fecha<input data-key="note${i}" maxlength="600" placeholder="Documento, medición y fecha de revisión"></label>
    </div>`).join("")}</div>
    <div class="note" id="chair-result" role="status"></div>
    <div class="tools"><button class="secondary" id="chair-print">Imprimir o guardar PDF</button>
    ${p ? '<button class="primary" id="chair-brief">Resumen de una página</button>' : ""}</div>
    <small>${esc(p?.source || "Las comprobaciones se basan en los casos documentales seleccionados.")}</small>`;
  const fields = [...output.querySelectorAll("[data-key]")];
  const storage = "bf-chair-v1/" + JSON.stringify([data.objective,s.chairman,rows]);
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(storage) || "{}") || {}; } catch {}
  if (p?.metrics) {
    const week = $("week-choice");
    week.onchange = () => output.querySelectorAll("[data-week]").forEach(el => {
      el.hidden = el.dataset.week !== week.value;
    });
    week.onchange();
  }
  function assess() {
    const values = Object.fromEntries(fields.map(el=>[el.dataset.key,el.value.trim()]));
    let count=0, fail=false, conflict=false;
    rows.forEach((row,i)=>{
      const status = values["state"+i], owner = values["owner"+i];
      if (status === "fail") fail=true;
      if (status === "conflict") conflict=true;
      if (status && owner && owner !== "Por asignar" && values["note"+i]) count++;
    });
    let message = fail ? "Corregir antes de ampliar. Repetir las pruebas que fallaron." :
      conflict ? "Dejar abierta la decisión. Contrastar los resultados en condiciones comparables." :
      count === rows.length ? "Lista para revisión humana. Validar las referencias antes de aprobar." :
      "Mantener abierta la decisión. Faltan responsables, resultados o evidencia.";
    try { localStorage.setItem(storage,JSON.stringify(values)); } catch { message+=" No se pudo guardar en el navegador."; }
    $("chair-result").textContent = count+" de "+rows.length+" controles documentados. "+message;
  }
  fields.forEach(el=>{
    if (typeof saved[el.dataset.key] === "string") el.value=saved[el.dataset.key];
    el.oninput=assess;
  });
  assess();
  $("chair-print").onclick=()=>window.print();
  if (p) {
    scenarioModel(p,money);
    $("chair-brief").onclick = () => {
      const brief = document.createElement("article");
      brief.id="chair-brief-print";
      brief.innerHTML = `<small>BrainForge · ${name(s.chairman)} · Propuesta para discusión</small>
        <h1>${esc(p.title)}</h1><p>${esc(data.objective)}</p><b>${esc(p.stance)}</b>
        ${p.pillars.map(([k,v])=>`<p><b>${esc(k)}</b> · ${esc(v)}</p>`).join("")}
        <h2>Escenario base del plan</h2><p>${esc(p.note)}</p>
        <h2>Controles de 90 días</h2>
        ${rows.map(([,day,,,indicator],i)=>`<p><b>Día ${day} · ${esc(output.querySelector('[data-key="owner'+i+'"]').value)}</b> · ${esc(indicator)}</p>`).join("")}
        <p>${esc(p.cadence)}</p><small>${esc(p.source)}</small>`;
      document.body.appendChild(brief);
      try { window.print(); } finally { brief.remove(); }
    };
  }
}

function scenarioModel(p,money) {
  const m=p.model, root=$("scenario-model");
  const params=[
    ["first","Cargas al mes · "+m.firstLabel,m.volume,500],["second","Cargas al mes · "+m.secondLabel,m.volume,500],
    ["extra","Cargas nuevas · cuentas actuales",m.existing,500],["accounts","Cuentas de servicios adicionales",m.accounts,500],
    ["collect","Días para cobrar",m.collect,365],["pay","Días para pagar al transportista",m.pay,365]
  ];
  root.innerHTML = `<h2>Escenario al mes 24 · USD</h2><p>Base anual ${money(m.base)} · Meta superior a ${money(m.goal)} · ${money(m.ticket)} por carga · ${money(m.fee)} por cuenta al año.</p>
    <div class="chair-grid form">${params.map(([k,label,v,max])=>`<label>${esc(label)}<input id="sim-${k}" type="number" min="0" max="${max}" required value="${v}"></label>`).join("")}</div>
    <div class="tools"><button class="secondary" id="sim-reset">Restablecer supuestos</button></div>
    <div id="sim-values" aria-live="polite"></div><small>${esc(p.note)}</small>`;
  function compute() {
    const target=$("sim-values");
    if (params.some(([k])=>!$("sim-"+k).validity.valid)) {
      target.textContent="Completa todos los campos con enteros dentro del intervalo permitido.";
      return;
    }
    const read=k=>Number($("sim-"+k).value);
    const volume=read("first")+read("second")+read("extra");
    const sales=m.base+volume*m.ticket*12+read("accounts")*m.fee;
    const gap=Math.max(0,read("collect")-read("pay"));
    const cash=volume*m.ticket*(1-m.margin)*gap/30;
    const needed=Math.max(0,Math.floor((m.goal-sales)/(m.ticket*12))+1);
    target.innerHTML=`<div class="chair-grid">
      <div class="note"><small>VENTAS ANUALIZADAS</small><h2>${money(sales)}</h2><p>${needed ? "Faltan "+money(m.goal-sales)+" para igualar la meta. Para superarla se requieren "+needed+" cargas mensuales adicionales al mismo precio." : "El escenario supera la meta de ingresos."}</p></div>
      <div class="note"><small>FLOTACIÓN INCREMENTAL ESTIMADA</small><h2>${money(cash)}</h2><p>${gap} días de desfase · ${money(Math.max(0,cash-m.reserve))} por cubrir sobre la reserva prevista de ${money(m.reserve)}.</p></div></div>
      <p>${volume} cargas nuevas al mes × ${money(m.ticket)} × 12 + ${money(read("accounts")*m.fee)} en servicios + base anual.</p>
      <p>Flotación aproximada = cargas nuevas × precio × ${Math.round(100*(1-m.margin))}% de coste supuesto × días de desfase ÷ 30. Supone actividad uniforme. Excluye comisiones, impuestos, retrasos y picos. Validar el coste del transportista con pagos reales.</p>`;
  }
  root.oninput=compute;
  $("sim-reset").onclick=()=>{params.forEach(([k,,v])=>$("sim-"+k).value=v);compute();};
  compute();
}


function weeklyInputs(metrics) {
  const weeks = Array.from({length:13},(_,i)=>i+1);
  return `<details class="panel form"><summary>Seguimiento semanal · 13 semanas</summary>
    <label>Semana<select id="week-choice">${weeks.map(i=>`<option>${i}</option>`).join("")}</select></label>
    ${weeks.map(i=>`<div data-week="${i}"><div class="chair-grid">
    ${metrics.map((label,j)=>`<label>${esc(label)}<input data-key="w${i}-${j}" type="number" step="any"></label>`).join("")}
    </div><label>Decisión, responsable y fecha<input maxlength="500" data-key="w${i}-next"></label></div>`).join("")}
    </details>`;
}

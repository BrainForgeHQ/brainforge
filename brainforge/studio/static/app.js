"use strict";
const $ = (id) => document.getElementById(id);
const view = $("view"),
  popup = $("popup"),
  content = $("content");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (ch) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        ch
      ],
  );
const paths = {
  home: "M3 10L12 3L21 10V21H15V14H9V21H3Z",
  plus: "M12 5V19M5 12H19",
  menu: "M3 6H21M3 12H21M3 18H21",
  people:
    "M15 21V19Q15 15 11 15H6Q2 15 2 19V21M12 7A3.5 3.5 0 1 1 5 7A3.5 3.5 0 1 1 12 7M16 4Q22 7 16 10M18 15Q22 16 22 21",
  layers: "M2 7L12 2L22 7L12 12ZM2 12L12 17L22 12M2 17L12 22L22 17",
  history: "M3 11A9 9 0 1 1 5 18M3 4V11H9M12 7V12L16 14",
  building: "M3 21H21M5 21V3H15V21M15 9H20V21M9 7H11M9 11H11M9 15H11",
  help: "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M9 9C9 5 16 6 14 10Q12 12 12 13M12 17V17.1",
  panel: "M3 4H21V20H3ZM9 4V20",
  search: "M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10M15 15L21 21",
  arrow: "M4 12H20M14 6L20 12L14 18",
  chev: "M9 5L16 12L9 19",
  up: "M6 18L18 6M6 6H18V18",
  x: "M6 6L18 18M6 18L18 6",
  file: "M5 3H14L19 8V21H5ZM14 3V8H19M9 12H15M9 16H15",
  mesh: "M12 3L21 8V17L12 22L3 17V8ZM3 8L12 13L21 8M12 13V22M7 6L17 10",
  spark: "M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2V8M16 5H22",
  board: "M9 3H3V9H9ZM21 3H15V9H21ZM15 15H9V21H15ZM6 9V12H18V9M12 12V15",
};
function icon(id, n = 19) {
  return (
    '<svg width="' +
    n +
    '" height="' +
    n +
    '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
    paths[id] +
    '"/></svg>'
  );
}
document
  .querySelectorAll("[data-icon]")
  .forEach((node) => (node.outerHTML = icon(node.dataset.icon)));
$("mark").innerHTML = Array.from(
  { length: 10 },
  (_, i) =>
    '<path transform="rotate(' +
    i * 36 +
    ' 20 20)" fill="currentColor" d="M19 15L16 4L21 0L23 10Z"/>',
).join("");
function wave() {
  let svg =
    '<svg viewBox="0 0 1000 260" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="thread"><stop stop-color="#8091fa" stop-opacity="0"/><stop offset=".32" stop-color="#a597dc"/><stop offset=".65" stop-color="#ff977b"/><stop offset="1" stop-color="#ff5629"/></linearGradient><radialGradient id="glow"><stop stop-color="#f16a41" stop-opacity=".23"/><stop offset="1" stop-color="#cd4a45" stop-opacity="0"/></radialGradient></defs><ellipse cx="879" cy="108" rx="245" ry="145" fill="url(#glow)"/>';
  for (let k = 0; k < 2; k++)
    for (let i = 0; i < 54; i++) {
      let t = i / 53;
      let d = k
        ? "M380 197 C 615 " +
          (10 + 200 * t) +
          " 730 " +
          (328 - 200 * t) +
          " 1080 " +
          (-50 + 155 * t)
        : "M385 " +
          (138 + 42 * t) +
          " C 604 " +
          (9 + 330 * t) +
          " 692 " +
          (220 - 357 * t) +
          " 859 " +
          (75 + 88 * t) +
          " S 1030 " +
          (212 - 350 * t) +
          " 1130 " +
          (65 + 130 * t);
      svg +=
        '<path d="' +
        d +
        '" fill="none" stroke="url(#thread)" stroke-width=".95" opacity="' +
        (k ? 0.39 : 0.69) +
        '"/>';
    }
  for (let i = 1; i <= 160; i++)
    svg +=
      '<circle cx="' +
      (517 + ((i * 179) % 491)) +
      '" cy="' +
      ((i * i * 43) % 257) +
      '" r="' +
      (i % 5 ? 0.8 : 1.5) +
      '" fill="#ffb393" opacity="' +
      (0.14 + (i % 6) * 0.1) +
      '"/>';
  return svg + "</svg>";
}
let db,
  pending = false;
const titles = {
  home: "Inicio",
  council: "Consejo permanente",
  chair: "Board Chairman",
  practice: "Caso práctico",
  experts: "Expertos",
  library: "Conocimiento",
  history: "Decisiones",
  team: "Expertos internos",
  reviews: "Revisión de fuentes",
  board: "Nuevo board",
  help: "Guía de Studio",
};
const getExpert = (id) => db.experts.find((e) => e.id === id);
const portrait = (id) =>
  ["jensen", "bezos"].includes(id)
    ? `<img class="avatar" alt="" src="/${id}.jpg">`
    : `<span class="circle">${icon("people")}</span>`;
const description = (e) =>
  ({ jensen: "Tecnología e IA", bezos: "Estrategia empresarial", mcneill: "Operaciones · The Algorithm",
     hormozi: "Ofertas y adquisición", dunford: "Posicionamiento", damodaran: "Valoración y capital" })[e.id] ||
  e.topic || "Perfil documental";
const head = (title, sub) =>
  `<h1>${esc(title)}</h1><p class="intro">${esc(sub)}</p>`;
function section(name, go, action) {
  return `<div class="section"><h2>${esc(name)}</h2>${go ? `<button data-go="${go}">${esc(action)} ${icon("arrow", 16)}</button>` : ""}</div>`;
}
async function api(path, data = {}) {
  const res = await fetch("/api/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const body = await res.json();
  if (!res.ok)
    throw Error(body.error || "Studio no pudo completar la solicitud.");
  return body;
}
async function refresh() {
  db = await api("workspace");
  $("council-nav").hidden = !db.council;
  $("username").textContent = db.user;
  $("initial").textContent = db.user.slice(0, 1);
  db.experts.sort((a, b) => b.id.localeCompare(a.id));
}
function person(e) {
  return `<div class="row">${portrait(e.id)}<div><h3>${esc(e.name)}</h3><p>${esc(description(e))}</p></div>${icon("up", 17)}</div>`;
}
function cards(experts = db.experts) {
  return `<div class="grid">${experts.map((e) => `<button class="card" data-expert="${esc(e.id)}">${person(e)}<div class="meta">${icon("mesh", 16)} ${Object.keys(e.models).length} modelos mentales<i></i>${icon("file", 16)} ${Object.keys(e.evidence).length} notas</div></button>`).join("")}<button class="add" data-go="team"><span class="circle">${icon("plus", 20)}</span>Agregar experto<small>De tu organización</small></button></div>`;
}
function historyList(items) {
  return `<div class="list">${items.map((d) => `<button data-decision="${d.id}"><span class="circle">${icon("board")}</span><div><strong>${esc(d.objective)}</strong><small>${esc(d.category)} · ${new Date(d.recorded).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric" })} · ${d.observations ? d.observations + " observaciones" : "Sin resultados registrados"}</small></div><div class="avatars">${d.members.map(portrait).join("")}</div><span class="badge ${d.review_pending ? "draft" : ""}">${d.review_pending ? "Por revisar" : "Revisada"}</span>${icon("chev", 16)}</button>`).join("") || '<p class="empty">No hay decisiones para mostrar.</p>'}</div>`;
}
function home() {
  view.innerHTML = `<div class="hero">${wave()}<h1>¿Qué quieres decidir hoy?</h1><p>Plantea tu objetivo y BrainForge reunirá a los expertos adecuados.</p>
 <form class="prompt" id="start">${icon("spark", 22)}<input aria-label="Objetivo del board" required maxlength="1200" placeholder="Escribe tu pregunta o decisión…" id="goal"><button class="primary">Preparar board ${icon("arrow", 18)}</button></form></div>
 ${db.council ? `<div class="panel"><b>${esc(db.council)}</b><div class="tools"><button data-go="council" class="primary">Abrir consejo y seguimiento</button></div></div>` : ""}
 ${db.strategy ? '<div class="panel"><b>Board Chairman · Plan de 90 días</b><div class="tools"><button data-go="chair" class="primary">Abrir ejercicio estratégico</button></div></div>' : ""}
 ${db.practice ? '<div class="tools"><button data-go="practice" class="primary">Abrir caso práctico local</button></div>' : ""}
 ${section("Mis expertos", "experts", "Ver todos")}${cards(db.experts.slice(0, 6))}
 ${section("Decisiones recientes", "history", "Ver historial")}${historyList(db.decisions.slice(0, 3))}`;
  $("start").onsubmit = (e) => {
    e.preventDefault();
    go("board", $("goal").value);
    $("setup").requestSubmit();
  };
}
function modal(html) {
  content.innerHTML = html;
  if (!popup.open) popup.showModal();
  popup.scrollTop = 0;
}
function noteLink(e) {
  let name = "Fuente original",
    url = "";
  try {
    const parsed = new URL(e.url);
    if (parsed.protocol === "https:") {
      name = parsed.hostname;
      url = parsed.href;
    }
  } catch {}
  return (
    `<p>${esc(e.summary || e.quote)}<small>${esc({ signed_article: "Texto firmado", unverified_speaker: "Hablante sin verificar", commentary: "Comentario", interview: "Entrevista transcrita" }[e.source_type || e.kind] || "Documento")} · ` +
    (url
      ? `<a target="_blank" rel="noreferrer" href="${esc(url)}">${esc(name)} ↗</a>`
      : esc(e.source)) +
    `</small></p>`
  );
}
function models(e, search = "") {
  return Object.values(e.models)
    .filter((m) =>
      norm([e.name, m.name, m.principle, m.terms].join(" ")).includes(
        norm(search),
      ),
    )
    .map(
      (m) =>
        `<details><summary>${esc(m.name)}</summary><p>${esc(m.principle)}</p><b>Límite de aplicación</b><p>${esc(m.boundary)}</p><b>Pregunta de control</b><p>${esc(m.test)}</p><b>Evidencia</b>${m.sources.map((u) => noteLink(e.evidence[u])).join("")}</details>`,
    )
    .join("");
}
function profile(e) {
  modal(
    `${person(e)}<div class="note">${esc(e.question)}</div><h3>Modelos mentales · ${Object.keys(e.models).length}</h3>${models(e)}<p>Perfil documental. Las propuestas de BrainForge son simulaciones.</p>`,
  );
}
function challengeList(items) {
  return items?.length ? section("Preguntas críticas") +
   "<p>BrainForge contrasta cada propuesta con el criterio de otro participante. Son preguntas de prueba, no opiniones atribuidas.</p>" +
   items.map(c => `<details class="panel"><summary>${esc(getExpert(c.author)?.name || c.author)} → ${esc(getExpert(c.target)?.name || c.target)} · ${esc(c.question)}</summary>
   <b>Propuesta bajo revisión</b><p>${esc(c.proposal)}</p><b>Prueba original</b><p>${esc(c.target_check)}</p><p>${esc(c.follow_up)}</p></details>`).join("") : "";
}
function report(b) {
  return `<h2>${esc(b.objective)}</h2><div class="note"><b>Recomendación del board</b><p class="big">${esc(b.synthesis.recommendation)}</p><b>Prueba propuesta</b>${b.synthesis.experiment.split("\n").map(line => `<p>${esc(line)}</p>`).join("")}</div>
 ${section("Perspectivas")}${Object.entries(b.positions)
   .map(
     ([key, v]) =>
       `<div class="panel"><div class="row">${portrait(key)}<b>${esc(getExpert(key)?.name || v.name || key)}</b></div><p>${esc(v.proposal)}</p><b>Supuesto por comprobar</b><p>${esc(v.assumption)}</p><details><summary>Ver evidencia · ${v.evidence.length}</summary>${v.evidence.map(noteLink).join("")}</details></div>`,
   )
   .join("")}
 ${challengeList(b.challenges)}
 ${section("Revisiones cruzadas")}${b.reviews.map((r) => `<p><b>${esc(getExpert(r.author)?.name || r.author)} → ${esc(getExpert(r.target)?.name || r.target)} · ${esc({ agree: "Acuerdo", condition: "Condición", disagree: "Desacuerdo", uncertain: "Incertidumbre" }[r.stance])}</b><br>${esc(r.reason)}</p>`).join("")}<small>Simulación documental · ${esc(b.model)} · Requiere criterio humano.</small>`;
}
async function decision(id) {
  modal("<p>Cargando decisión…</p>");
  try {
    let record = await api("decision", { id });
    if (!popup.open) return;
    let latest = record.events.filter((e) => e.kind === "review").at(-1)?.data;
    modal(
      report(record.board) +
        (latest
          ? `<h3>Última revisión del agente</h3><p>${esc(latest.measurement)}</p><p>${esc(latest.limitation)}</p>`
          : "") +
        record.events
          .filter((e) => e.kind !== "review")
          .map(
            (e) =>
              `<h3>${e.kind === "action" ? "Acción registrada" : "Observación"}</h3><p>${esc(e.data.description || e.data.result)}</p>`,
          )
          .join(""),
    );
  } catch (e) {
    modal(esc(e.message));
  }
}
function norm(v) {
  return v
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}
function search() {
  modal(
    `<h2>Buscar en Studio</h2><input id="query" class="filter" aria-label="Buscar" placeholder="Experto, modelo o decisión"><div id="results"></div>`,
  );
  $("query").oninput = () => {
    let q = norm($("query").value);
    $("results").innerHTML =
      db.experts
        .map((e) => {
          let items = models(e, q);
          return items ? `<h3>${esc(e.name)}</h3>${items}` : "";
        })
        .join("") +
      section("Decisiones") +
      historyList(
        db.decisions.filter((d) => norm(d.objective + d.category).includes(q)),
      );
  };
  $("query").focus();
  $("query").oninput();
}
function library() {
  view.innerHTML =
    head(
      "Conocimiento",
      "Explora los modelos mentales, sus límites y las fuentes que respaldan cada uno.",
    ) +
    '<input class="filter" id="filter" placeholder="Buscar modelos o expertos…" aria-label="Filtrar"><div id="matches"></div>';
  $("filter").oninput = () => {
    $("matches").innerHTML =
      db.experts
        .map((e) => {
          const r = models(e, $("filter").value);
          return r ? `<div class="panel">${person(e)}${r}</div>` : "";
        })
        .join("") || "<p>Sin coincidencias.</p>";
  };
  $("filter").oninput();
}
const problem = (e) => `<p class="err" role="alert">${esc(e.message)}</p>`;
function board(goal) {
  view.innerHTML =
    head(
      "Nuevo board",
      "Prepara el grupo de expertos y revisa sus fuentes antes de iniciar la deliberación.",
    ) +
    `<form id="setup" class="panel form">
 <label>Objetivo<textarea id="objective" rows="3" maxlength="1200" required placeholder="¿Qué necesitas decidir?">${esc(goal)}</textarea></label>
 <button class="text" id="example" type="button">Usar ejemplo de infraestructura ${icon("arrow", 15)}</button>
 <button class="text" id="commercial" type="button">Probar el board comercial y financiero</button>
 <label>Categoría para consultar antecedentes<input id="category" maxlength="80" placeholder="Opcional, por ejemplo infraestructura"></label>
 <label class="tick"><input type="checkbox" id="signed">Solo fuentes firmadas</label>
 <label class="tick"><input type="checkbox" id="semantic">Interpretar sinónimos con Ollama si faltan expertos</label>
 <label class="tick"><input type="checkbox" id="remember">Guardar en decisiones si pasa la revisión</label>
 <div class="tools"><button class="primary">Preparar board ${icon("arrow", 17)}</button></div></form><div id="output" aria-live="polite"></div>`;
  const form = $("setup"),
    out = $("output");
  form.oninput = () => out.replaceChildren();
  $("commercial").onclick = () => {
    $("objective").value = "¿Cómo posicionar nuestra oferta y evaluar la reinversión necesaria?";
    $("category").value = "crecimiento";
    $("signed").checked = false;
    form.oninput();
  };
  $("example").onclick = () => {
    $("objective").value =
      "¿Qué comprobar antes de ampliar la infraestructura de IA para mejorar la experiencia del cliente?";
    $("category").value = "infraestructura";
    $("signed").checked = true;
    form.oninput();
  };
  async function run(path, data) {
    if (pending) return;
    pending = true;
    Array.from(form.elements).forEach((el) => (el.disabled = true));
    out.innerHTML = `<div class="busy">${path === "plan" ? "Verificando evidencia…" : "Deliberación local en curso. Las revisiones pueden tardar varios minutos."}</div>`;
    try {
      const r = await api(path, data);
      if (r.board?.decision_id) await refresh();
      if (r.board?.synthesis) {
        out.innerHTML = `<div class="panel">${r.board.decision_id ? '<p class="badge">Guardada en decisiones</p>' : ""}${report(r.board)}</div>`;
      } else if (r.status === "planned") {
        out.innerHTML = `<div class="panel"><h2>Board propuesto</h2>${Object.entries(
          r.selected,
        )
          .map(
            ([k, v]) =>
              `<div class="row">${portrait(k)}<div><b>${esc(getExpert(k)?.name || k)}</b><small>${v.cases.map((c) => esc(getExpert(k)?.models[c]?.name || c)).join(" · ")} · ${v.sources} notas</small></div></div>`,
          )
          .join(
            "",
          )}${challengeList(r.preview_challenges)}<p>${r.history.length} antecedentes compatibles. Ollama ejecutará la simulación en este equipo.</p><button id="run" class="primary">Iniciar deliberación ${icon("arrow", 17)}</button></div>`;
        out.querySelector("#run").onclick = () => run("run", data);
      } else if (r.status === "review_failed") {
        out.innerHTML = problem(
          Error(
            "El board retuvo la recomendación porque no superó la revisión. Precisa el objetivo y separa las hipótesis de los hechos.",
          ),
        );
        out.innerHTML += challengeList(r.preview_challenges);
      } else {
        out.innerHTML = problem(
          Error(
            "Se necesitan dos perspectivas con evidencia suficiente. Encontramos " +
              Object.keys(r.selected).length +
              ". Prueba con un objetivo que combine varias áreas o revisa el filtro de fuentes.",
          ),
        );
      }
    } catch (e) {
      out.innerHTML = problem(e);
    } finally {
      pending = false;
      Array.from(form.elements).forEach((el) => (el.disabled = false));
      out.scrollIntoView({ block: "nearest" });
    }
  }
  form.onsubmit = (ev) => {
    ev.preventDefault();
    if ($("remember").checked && !$("category").value.trim()) {
      out.innerHTML = problem(
        Error("Escribe una categoría para guardar la sesión."),
      );
      return;
    }
    run("plan", {
      objective: $("objective").value,
      category: $("category").value,
      signed: $("signed").checked,
      semantic: $("semantic").checked,
      remember: $("remember").checked,
    });
  };
}
const fields = {
  name: "Nombre o alias autorizado",
  team: "Organización y área",
  scope: "Decisiones que puede orientar y límites",
  audience: "Personas autorizadas para consultarlo",
  owner: "Responsable de validar y actualizar",
  source: "Fuente autorizada, versión y sección",
  example: "Caso, criterio utilizado y excepción",
};
function team() {
  view.innerHTML =
    head(
      "Expertos internos",
      "Documenta el criterio de una persona de tu organización con su autorización.",
    ) +
    `<div class="panel"><h2>Cómo incorporar a un experto</h2><ol><li><b>Definir el alcance.</b> Acordar el propósito, obtener el consentimiento de la persona y definir quién tendrá acceso.</li><li><b>Reunir conocimiento.</b> Entrevistar al experto sobre decisiones reales. Registrar fuentes autorizadas, versión y criterios de excepción.</li><li><b>Validar con el experto.</b> Revisar fuentes, excepciones, respuestas y preguntas ante las que debe abstenerse.</li><li><b>Autorizar el acceso.</b> Verificar permisos, fecha de revisión y mecanismo de retiro antes de publicar.</li></ol><div class="note">Esta versión guarda borradores locales sin cifrar. Los perfiles internos quedan fuera del board. Los permisos por organización y la publicación aún no están habilitados.</div>
 <div class="tools"><button id="create" class="primary">${icon("plus")} Crear borrador</button></div></div>
 ${section("Borradores locales")}<div class="list">${db.drafts.map((d, i) => `<button data-draft="${i}">${icon("people")}<div><strong>${esc(d.name)}</strong><small>${esc(d.team)}</small></div><span class="badge draft">Borrador</span></button>`).join("") || '<p class="empty">Aún no hay borradores en este equipo.</p>'}</div>`;
  if (db.skipped)
    view.insertAdjacentHTML(
      "beforeend",
      problem(Error("Hay borradores locales que no se pudieron leer.")),
    );
  $("create").onclick = () => {
    modal(
      `<h2>Nuevo experto interno</h2><p>Usa un alias y un caso anonimizado. Evita secretos y datos sensibles. La referencia no importa el documento.</p><form class="form" id="draft">${Object.entries(
        fields,
      )
        .map(
          ([k, label]) =>
            `<label>${label}${["scope", "example"].includes(k) ? `<textarea name="${k}" rows="2" maxlength="2000" required></textarea>` : `<input name="${k}" maxlength="250" required>`}</label>`,
        )
        .join(
          "",
        )}<label class="tick"><input required type="checkbox" name="authorized">Confirmo el consentimiento de la persona y el permiso para utilizar este material.</label><small>Se guardará en este equipo. Sin publicación ni acceso del board.</small><div id="message"></div><button class="primary">Guardar borrador</button></form>`,
    );
    $("draft").onsubmit = async (e) => {
      e.preventDefault();
      const form = e.target;
      form.querySelector("button").disabled = true;
      try {
        await api("draft", {
          ...Object.fromEntries(new FormData(form)),
          authorized: form.elements.authorized.checked,
        });
        await refresh();
        popup.close();
        team();
      } catch (err) {
        $("message").innerHTML = problem(err);
        form.querySelector("button").disabled = false;
      }
    };
  };
}
function help() {
  view.innerHTML =
    head(
      "Guía de Studio",
      "Esta instancia local está pensada para una sola persona.",
    ) +
    `<div class="panel"><h3>Convocar un board</h3><p>Escribe una decisión concreta. Studio verifica si al menos dos perfiles cuentan con evidencia y te permite revisar el grupo. La deliberación usa Ollama local. El mismo modelo interpreta los distintos perfiles.</p><button class="text" data-go="board">Probar con un ejemplo →</button><h3>Memoria</h3><p>La categoría limita qué antecedentes se consultan. Guardar una propuesta no registra una acción humana ni acredita resultados. Los datos quedan en el disco local.</p><h3>Perfiles documentales</h3><p>Las recomendaciones son hipótesis de BrainForge. No representan las opiniones actuales ni el aval de los expertos.</p><h3>Créditos</h3><p><a target="_blank" rel="noreferrer" href="https://commons.wikimedia.org/wiki/File:Jensen_Huang_Stanford_2026-04-30_010_%28cropped%29.jpg">Jensen Huang</a> · Anderseidesvik · <a target="_blank" rel="noreferrer" href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · Vista circular.<br><a target="_blank" rel="noreferrer" href="https://commons.wikimedia.org/wiki/File:260202-D-PM193-2205_SECWAR_Arsenal_of_Freedom_Tour_-_Florida_%283x4_cropped_on_Bezos_and_rotated%29.jpg">Jeff Bezos</a> · MC1 Alexander Kubitza · Dominio público.<br>Manrope · SIL Open Font License</p></div>`;
}
function go(key, goal = "") {
  if (pending) {
    modal(
      "<h2>Consulta en curso</h2><p>Espera a que finalice la revisión para cambiar de sección.</p>",
    );
    return;
  }
  popup.close();
  $("side").classList.remove("visible");
  $("where").textContent = titles[key];
  document
    .querySelectorAll("nav button")
    .forEach((el) => el.classList.toggle("active", el.dataset.go === key));
  if (key === "council") councilPage();
  if (key === "chair") chairPage();
  if (key === "practice") exercise();
  if (key === "home") home();
  if (key === "experts")
    view.innerHTML =
      head(
        "Expertos",
        "Perfiles documentales disponibles para tu próximo board.",
      ) +
      section("Catálogo") +
      cards();
  if (key === "library") library();
  if (key === "history")
    view.innerHTML =
      head(
        "Decisiones",
        "Propuestas guardadas, observaciones y revisiones del agente.",
      ) +
      section("Historial") +
      historyList(db.decisions);
  if (key === "board") board(goal);
  if (key === "team") team();
  if (key === "reviews") reviews();
  if (key === "help") help();
  window.scrollTo(0, 0);
}
document.addEventListener("click", async (e) => {
  if (!e.target.closest("aside,#menu")) $("side").classList.remove("visible");
  const b = e.target.closest("button");
  if (!b || !db) return;
  const d = b.dataset;
  if (d.go) go(d.go);
  if (d.expert) profile(getExpert(d.expert));
  if (d.decision) decision(d.decision);
  if (d.draft) {
    let draft;
    try {
      draft = await api("detail", { id: db.drafts[Number(d.draft)].id });
    } catch (err) {
      modal(problem(err));
      return;
    }
    modal(
      "<h2>Borrador local</h2>" +
        Object.entries(fields)
          .map(([k, v]) => `<h3>${v}</h3><p>${esc(draft[k])}</p>`)
          .join(""),
    );
  }
});
$("menu").onclick = () => $("side").classList.toggle("visible");
$("search").onclick = () => db && search();
$("close").onclick = () => popup.close();
document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && db) {
    e.preventDefault();
    search();
  }
  if (e.key === "Escape") $("side").classList.remove("visible");
});
refresh()
  .then(() => go(location.hash === "#council" && db.council ? "council" : location.hash === "#chair" ? "chair" : location.hash === "#practice" && db.practice ? "practice" : "home"))
  .catch((err) => (view.innerHTML = problem(err)));

window.addEventListener("hashchange", () => {
  if (db && ["#chair", "#practice", "#council"].includes(location.hash))
    go(location.hash.slice(1));
});

function reviews() {
  const heading = head("Revisión de fuentes", "Comprueba la autoría y el contenido antes de incorporarlos a tu organización.");
  view.innerHTML = heading + section("Acceso del responsable") +
    `<div class="panel"><h3>Selecciona tu credencial local</h3>
    <p>En el selector de macOS, pulsa ⇧⌘G y abre la carpeta .brainforge/keys del proyecto. Selecciona el archivo .owner de tu organización.</p>
    <input type="file" id="ownerFile" aria-label="Credencial del responsable">
    <div id="reviewError"></div></div>`;
  const picker = $("ownerFile");
  picker.onchange = async () => {
    const file = picker.files[0];
    if (!file) return;
    try {
      if (file.size > 160 || !file.name.endsWith(".owner")) throw Error("Selecciona un archivo .owner.");
      const credential = (await file.text()).trim();
      const data = await api("reviews", {credential});
      if (picker.isConnected) show(data, credential);
    } catch (err) {
      if (picker.isConnected) $("reviewError").innerHTML = problem(err);
    }
  };

  const priorities = {attention:"Requiere atención", novel:"Posible novedad", standard:"Coincidencia",
    local:"Revisión manual", reference:"Referencia verificada", pending:"Sin evaluar"};
  const priority = r => r.assessment?.priority || "pending";
  const criteria = {fidelity:"Fidelidad", quality:"Calidad", novelty:"Novedad frente al catálogo",
    application:"Aplicabilidad", evidence:"Evidencia"};
  const findings = {faithful:"Fiel al pasaje", overreach:"Excede el pasaje", uncertain:"Incierta",
    clear:"Clara", unclear:"Poco clara", new:"Posible novedad", overlap:"Coincidencia",
    context:"Otro contexto", conflict:"Posible contradicción", actionable:"Comprobable",
    vague:"Poco concreta", sufficient:"Suficiente", insufficient:"Insuficiente"};

  function supplement(report) {
    if (!report) return "";
    if (report.status !== "matched")
      return '<section class="assessment"><h3>Evidencia pendiente de verificación</h3><p>Algún pasaje cambió o no se pudo recuperar. Revisa la fuente original.</p></section>';
    const links = report.links.map(link => {
      const label = esc(link.title) + " · " + esc(link.position);
      const source = /^https:\/\//.test(link.url)
        ? `<a href="${esc(link.url)}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`
        : label;
      return `<li><small>${link.same_source ? "Misma publicación" : "Otra publicación"}</small>
        ${source}<p>${esc(link.finding)}</p></li>`;
    }).join("");
    return `<section class="assessment">
      <small>Evidencia revisada · ${esc(report.checked.slice(0, 10))}</small>
      <h3>Evidencia complementaria</h3><p>${esc(report.scope)}</p>
      <b>Límite de la propuesta</b><p>${esc(report.limit)}</p>
      <details><summary>Consultar ${report.links.length} pasajes</summary><ol>${links}</ol></details>
      <small>La decisión se aplica a la propuesta original.</small></section>`;
  }

  function correction(a) {
    const c = a.correction;
    if (!c) return "";
    if (c.status !== "draft")
      return `<h3>Sin corrección propuesta</h3><p>${esc(c.reason || "El pasaje no permitió formular una alternativa comprobable.")}</p>`;
    return `<h3>Borrador alternativo</h3><p>${esc(c.summary)}</p>
      <b>Prueba sugerida</b><p>${esc(c.test)}</p>
      <small>Segunda evaluación · ${esc(findings[c.assessment.novelty])}</small>
      <p>${esc(c.assessment.reason)}</p>
      <small>La alternativa es orientativa. La decisión de abajo se aplica al original.</small>`;
  }

  function assessment(r) {
    const a = r.assessment;
    if (!a) return "";
    return `<section class="assessment"><small>${a.model ? "Agente local" : "Control de procedencia"} · ${esc(a.checked)} UTC</small>
      <h3>${esc(priorities[priority(r)])}</h3><p>${esc(a.reason)}</p>
      ${a.objection ? `<p><b>Revisar en la propuesta</b> · «${esc(a.objection)}»</p>` : ""}
      ${a.model ? `<dl>${Object.entries(criteria).map(([k, title]) =>
        `<dt>${title}</dt><dd>${esc(findings[a[k]])}${k === "novelty" && a.related ? " · " + esc(a.related) : ""}</dd>`).join("")}</dl>
        <small>${esc(a.model)} · Evaluación orientativa</small>` : ""}${correction(a)}</section>`;
  }

  function show(state, credential, filter = "all") {
    const {org, items, meter} = state;
    const filters = {all:"Todas", attention:"Atención", models:"Modelos", evidence:"Con evidencia", drafts:"Alternativas", novel:"Novedades", local:"Manuales"};
    const matches = key => items.filter(r => {
      if (key === "all") return true;
      if (key === "models") return r.channel === "extraction";
      if (key === "drafts") return r.assessment?.correction?.status === "draft";
      if (key === "evidence") return r.assessment?.supplement?.status === "matched";
      return priority(r) === key;
    });
    if (!matches(filter).length) filter = "all";
    const rank = r => Object.keys(priorities).indexOf(priority(r));
    const visible = matches(filter).sort((a,b) => rank(a)-rank(b));
    const rules = items.filter(r => r.channel === "extraction").length;
    const refs = items.filter(r => r.channel === "discovery").length;
    view.innerHTML = heading +
      `<div class="tools"><b>${esc(org)} · ${items.length} pendientes</b><button id="lockReview">Cerrar revisión</button></div>
      <p class="intro">${refs} referencias bibliográficas · ${rules} modelos propuestos · ${items.length - refs - rules} notas</p>` +
      `<div class="reviewFilters" role="group" aria-label="Filtrar propuestas">${Object.entries(filters).map(([key, label]) =>
        `<button data-filter="${key}" aria-pressed="${key === filter}" ${matches(key).length ? "" : "disabled"}>${label} · ${matches(key).length}</button>`).join("")}</div>` +
      [...new Set(visible.map(r => r.expert))].map(id => {
        const rows = visible.filter(r => r.expert === id);
        if (!rows.length) return "";
        return section((getExpert(id)?.name || id) + " · " + rows.length) +
          `<div class="list">${rows.map(r => `<button data-review="${r.id}">${portrait(id)}
          <div><strong>${esc(r.payload.summary)}</strong><small>${r.channel === "discovery" ? "Referencia" : r.channel === "extraction" ? (r.blocked ? "Modelo en espera" : "Modelo propuesto") : "Nota"} · v${r.id} · <span class="priority" data-priority="${esc(priority(r))}">${esc(priorities[priority(r)])}</span></small></div>
          ${icon("chev")}</button>`).join("")}</div>`;
      }).join("") + (!items.length ? '<p class="empty">No quedan propuestas pendientes.</p>' : "") +
      section("Consumo · " + meter.month + " UTC") +
      `<div class="panel"><h3>${meter.used} consultas a expertos · ${meter.limit == null ? "Sin límite" : "Límite de " + meter.limit}</h3>
      <p>${meter.microusd == null ? "Sin costos registrados" : (meter.microusd / 1e6).toFixed(6) + " USD estimados para " + meter.priced + " consultas"}</p>
      ${meter.clients.map(c => `<small>${esc(c.actor)} · ${esc(c.expert)} · ${c.units}</small>`).join("")}</div>`;
    const lock = $("lockReview");
    lock.onclick = reviews;
    view.querySelectorAll("[data-filter]").forEach(btn => {
      btn.onclick = () => show(state, credential, btn.dataset.filter);
    });
    view.querySelectorAll("[data-review]").forEach(btn => {
      btn.onclick = () => {
        const r = items.find(x => x.id === Number(btn.dataset.review));
        const model = r.channel === "extraction" ? r.payload : null;
        const labels = {new:"Posible regla nueva", supports:"Coincidencia", different_context:"Contexto diferente",
          possible_contradiction:"Posible contradicción", missing_context:"Falta contexto"};
        const ref = r.channel === "discovery";
        modal(`<h2>${esc(getExpert(r.expert)?.name || r.expert)}</h2>
          <small>Versión ${r.id} · ${esc(r.author)} · ${esc(r.submitted)} UTC</small>
          <h3>${model ? "Modelo mental propuesto" : ref ? "Referencia bibliográfica" : "Nota de conocimiento"}</h3>
          ${noteLink({url:r.payload.locator, source:r.payload.locator, summary:r.payload.summary})}
          <p>${esc(r.payload.terms)}</p>
          ${supplement(r.assessment?.supplement)}
          ${assessment(r)}
          ${model ? `<h3>${esc(labels[model.relation])} · referencia v${model.parent}</h3>
          <p>${esc(model.reason)}</p>
          ${model.baseline ? `<small>Regla del catálogo · ${esc(model.related)}</small><p>${esc(model.baseline)}</p>` : ""}
          <h3>Prueba sugerida</h3><p>${esc(model.test)}</p>
          <small>Localizador · ${esc(model.position)}</small><p>«${esc(model.anchor)}…»</p>
          ${r.blocked ? problem(Error(r.blocked)) : "<p>Verifica la interpretación con el pasaje original antes de aprobar.</p>"}` :
          `<p>${ref ? "La referencia solo sugerirá una lectura. Su título no sustentará respuestas." : "La nota aprobada podrá aparecer en consultas de tu organización."}</p>`}
          <label class="tick"><input type="checkbox" id="verified">Verifiqué la fuente y autorizo este uso.</label>
          <div class="tools"><button id="rejectSource">Descartar</button><button class="primary" id="acceptSource" disabled>${r.assessment?.supplement || r.assessment?.correction?.status === "draft" ? "Aprobar original" : "Aprobar"}</button></div>
          <div id="reviewStatus"></div>`);
        const accept = $("acceptSource"), reject = $("rejectSource"), verified = $("verified");
        verified.disabled = Boolean(r.blocked);
        verified.onchange = () => { accept.disabled = !verified.checked; };
        async function decide(approve) {
          if (approve && !verified.checked) return;
          accept.disabled = reject.disabled = verified.disabled = true;
          try {
            const updated = await api("review", {credential, id:r.id, revision:r.revision, approve});
            if (lock.isConnected) show(updated, credential, filter);
            if (accept.isConnected) popup.close();
          } catch (err) {
            if (accept.isConnected) $("reviewStatus").innerHTML = problem(err);
          }
        }
        accept.onclick = () => decide(true);
        reject.onclick = () => decide(false);
        popup.addEventListener("close", () => {
          if (accept.isConnected) content.replaceChildren();
        }, {once:true});
      };
    });
  }
}
async function exercise() {
  view.innerHTML = "<p>Preparando las mesas…</p>";
  try {
    const p = await api("practice");
    if ($("where").textContent !== titles.practice) return;
    view.innerHTML = head(p.title, p.subtitle) +
      `<div class="panel"><h2>${esc(p.decision)}</h2>
      ${p.facts.map(f => `<p>${esc(f)}</p>`).join("")}
      <h3>Elige cómo actuarías</h3>
      <div class="tools">${p.options.map(([label], i) => `<button class="text" data-option="${i}">${esc(label)}</button>`).join("")}</div>
      <div role="status" id="feedback"></div></div>
      ${section("Mesas de trabajo")}
      <p>Aplicaciones propuestas por BrainForge. Revisa las fuentes de cada criterio antes de decidir.</p>
      <div class="tools">${p.groups.map((g,i) => `<button data-table="${i}">${esc(g.title)}</button>`).join("")}</div>
      <div id="round"></div>
      ${section("Cómo evaluar el piloto")}<div class="panel"><p>${esc(p.pilot)}</p><p>${esc(p.strategy)}</p>
      <small>${esc(p.sources)}</small></div>`;
    view.querySelectorAll("[data-option]").forEach(b => b.onclick = () => {
      $("feedback").innerHTML = `<p class="note">${esc(p.options[b.dataset.option][1])}</p>`;
    });
    function table(i) {
      const group = p.groups[i];
      view.querySelectorAll("[data-table]").forEach(b => {
        b.className = Number(b.dataset.table) === i ? "primary" : "text";
        b.setAttribute("aria-pressed", String(Number(b.dataset.table) === i));
      });
      $("round").innerHTML = `<div class="panel"><h2>${esc(group.title)}</h2><p>${esc(group.objective)}</p>
        ${Object.entries(group.seats).map(([id, r]) => `<h3>${esc(getExpert(id)?.name || id)}</h3>
        <p>${esc(r.proposal)}</p><b>${esc(r.check)}</b>
        <details><summary>Criterio y fuentes</summary><p>${esc(r.test)}</p>${r.evidence.map(noteLink).join("")}</details>`).join("")}
        ${Object.keys(group.withheld).length ? "<p>Hay perspectivas retenidas por falta de respaldo.</p>" :
        '<div class="tools"><button id="simulate" class="primary">Deliberar con el modelo local</button></div>'}</div>
        <div id="simulation"></div>${challengeList(group.challenges)}`;
      if ($("simulate")) $("simulate").onclick = async () => {
        const output = $("simulation");
        pending = true;
        view.querySelectorAll("[data-table],#simulate").forEach(b => b.disabled = true);
        output.innerHTML = '<p class="busy">Verificando propuestas y objeciones. Puede tardar varios minutos.</p>';
        try {
          const result = await api("practice-run", {index: i});
          output.innerHTML = result.synthesis ? report(result) :
            '<p class="note">La auditoría retuvo la recomendación. Puedes revisar las preguntas preliminares y las fuentes.</p>';
        } catch (err) {
          output.innerHTML = problem(err);
        } finally {
          pending = false;
          view.querySelectorAll("[data-table],#simulate").forEach(b => b.disabled = false);
        }
      };
    }
    view.querySelectorAll("[data-table]").forEach(b => b.onclick = () => table(Number(b.dataset.table)));
    table(0);
  } catch (err) {
    view.innerHTML = problem(err);
  }
}

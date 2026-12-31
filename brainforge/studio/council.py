"""Local, append-only minutes, action snapshots and weekly reviews for Studio."""

from contextlib import contextmanager
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
import re
import sqlite3
import uuid
from zoneinfo import ZoneInfo

from brainforge.studio import chair, institution, learning

ROOT = Path(".brainforge/councils")


def config():
    if not chair.available():
        raise ValueError("Falta la estrategia local.")
    plan = json.loads(chair.SCENARIO.read_text(encoding="utf-8"))
    if not re.fullmatch("[a-z0-9_-]{1,64}", plan.get("council", {}).get("id", "")):
        raise ValueError("No hay un consejo configurado.")
    return plan


@contextmanager
def ledger(plan):
    path = ROOT / (plan["council"]["id"] + ".sqlite")
    if path.resolve() != path.absolute() or ROOT.resolve() != ROOT.absolute():
        raise ValueError("Ruta no válida.")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS history (
                revision INTEGER PRIMARY KEY, kind TEXT, day TEXT, body TEXT)""")
            yield db
    finally:
        db.close()


def text(value, limit=600, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError("Revisa los campos obligatorios y su longitud.")
    return value.strip()


def seed(plan):
    return [dict(id=f"plan-{i}", expert=expert, day=offset, owner=owner, task=task,
                 test=test, status="proposed", due="", evidence="")
            for i, (expert, offset, owner, task, test) in enumerate(plan["actions"])]


def update(items, change):
    key = change.get("id")
    if key is None:
        item = dict(id=uuid.uuid4().hex, expert="", day=0,
                    task=text(change["task"]), test=text(change["test"]))
        items.append(item)
    else:
        item = next((a for a in items if a["id"] == key), None)
        if item is None:
            raise ValueError("Compromiso desconocido.")
    status = change["status"]
    if status not in ("open", "blocked", "done", "cancelled"):
        raise ValueError("Estado inválido.")
    if status != "open" and not str(change["evidence"]).strip():
        raise ValueError("Añade evidencia o el motivo del cambio para guardar este estado.")
    item.update(owner=text(change["owner"], 100), status=status,
                due=date.fromisoformat(change["due"]).isoformat(),
                evidence=text(change["evidence"], optional=status == "open"))
    return item


def readings(plan, raw):
    if not isinstance(raw, list) or len(raw) != len(plan["metrics"]):
        raise ValueError("Indicadores incompletos. Deja en blanco los que falten.")
    for number in raw:
        if number is not None and (type(number) not in (float, int) or abs(number) > 1e15
                                   or not math.isfinite(number)):
            raise ValueError("Medición inválida.")
    values = dict(zip(plan["metrics"], raw))
    for label, (low, high, whole) in plan["council"].get("bounds", {}).items():
        value = values.get(label)
        if value is not None and (value < low or (high is not None and value > high)
                                  or (whole and int(value) != value)):
            raise ValueError("Revisa el intervalo o la unidad del indicador " + label)
    return values


def review(plan, items, meetings, today):
    active = [a for a in items if a["status"] in ("open", "blocked")]
    last = meetings[0] if meetings else {}
    cutoff = date.fromisoformat(last["day"]) - timedelta(days=date.fromisoformat(last["day"]).weekday()) if last else today
    previous = next((r for r in meetings if date.fromisoformat(r["day"]) < cutoff), {})
    metrics = []
    for label in plan["metrics"]:
        now = last.get("metrics", {}).get(label)
        before = previous.get("metrics", {}).get(label)
        metrics.append(dict(label=label, value=now, previous=before,
                            delta=None if None in (now, before) else round(now - before, 6)))
    warnings = []
    for i, op, bound, title, message in plan["council"]["rules"]:
        value = metrics[i]["value"]
        if value is not None and ((op == "under" and value < bound) or (op == "over" and value > bound)):
            warnings.append(title + " · " + message)
    stale = not last or (today - date.fromisoformat(last["day"])).days >= 7
    if stale:
        warnings.append("Falta una sesión reciente. Actualizar los indicadores antes de decidir.")
    if previous and (cutoff - date.fromisoformat(previous["day"])).days > 7:
        warnings.append("La semana inmediatamente anterior no tiene registros. Verificar las fechas al comparar.")
    if any(m["value"] is None for m in metrics):
        warnings.append("Faltan mediciones. Los campos vacíos no equivalen a cero.")
    if last.get("dissent"):
        warnings.append("Revisar el disenso registrado en la última acta.")
    overdue = [a for a in active if a["due"] < today.isoformat()]
    blocked = [a for a in active if a["status"] == "blocked"]
    soon = [a for a in active if today.isoformat() <= a["due"] <= (today + timedelta(days=7)).isoformat()]
    return dict(as_of=today.isoformat(), last=last.get("day"), previous=previous.get("day"),
                decision=last.get("decision"), dissent=last.get("dissent"), metrics=metrics,
                warnings=warnings, overdue=overdue, blocked=blocked, upcoming=soon,
                proposed=sum(a["status"] == "proposed" for a in items), active=len(active),
                focus=last.get("focus"), strategy=plan["objective"], chairman=plan["chairman"],
                agenda=list(plan["council"]["topics"]))


def available():
    try:
        return config()["council"]["name"]
    except (KeyError, TypeError, ValueError, OSError):
        return None


def dispatch(action, data, *, now=None):
    plan = config()
    settings = plan["council"]
    moment = now or datetime.now(ZoneInfo(settings["timezone"]))
    today = moment.date()
    with ledger(plan) as db:
        if action == "detail":
            row = db.execute("SELECT body FROM history WHERE revision=?", (data["revision"],)).fetchone()
            if not row:
                raise ValueError("Registro desconocido.")
            return json.loads(row[0])
        library = institution.load(ROOT, settings["id"])
        rev = db.execute("SELECT coalesce(max(revision),0) FROM history").fetchone()[0]
        latest = db.execute("SELECT body FROM history WHERE kind!='review' ORDER BY revision DESC LIMIT 1").fetchone()
        items = json.loads(latest[0])["items"] if latest else seed(plan)
        # Retain the most recent earlier week even after many meetings this week.
        meetings = []
        for day, body in db.execute("SELECT day, body FROM history WHERE kind='meeting' ORDER BY revision DESC"):
            if not meetings:
                last_day = date.fromisoformat(day)
                monday = last_day - timedelta(days=last_day.weekday())
                meetings.append(json.loads(body))
            elif day < monday.isoformat():
                meetings.append(json.loads(body))
                break
        def current_report(trials):
            report = learning.enrich(review(plan, items, meetings, today), trials, today)
            return institution.enrich(report, library)

        if action in ("meeting", "commitment", "forecast", "outcome"):
            if type(data.get("revision")) is not int or data["revision"] != rev:
                raise ValueError("El consejo cambió en otra ventana. Recarga antes de guardar.")
            record = dict(items=items, recorded=moment.isoformat(), day=today.isoformat())
            if action in ("forecast", "outcome"):
                trials = learning.load(db, today)
                if action == "forecast":
                    value = learning.predict(plan, items, data, today, trials)
                    title = value["task"]
                    if library:
                        query = " ".join((title, value["context"], value["metric"]))
                        record["institution"] = [institution.snapshot(c) for c in institution.retrieve(library, query, 3)]
                else:
                    value = learning.evaluate(trials, data, today)
                    title = next(t["task"] for t in trials if t["id"] == value["forecast"])
                record.update(title=title, assessment=value)
            elif action == "meeting":
                day = date.fromisoformat(data["day"])
                if day > today or (meetings and day.isoformat() < meetings[0]["day"]):
                    raise ValueError("El acta debe ser posterior o igual a la última y no futura.")
                record.update(day=day.isoformat(), title=text(data["title"], 160),
                              notes=text(data["notes"], 5000), decision=text(data["decision"], 2500),
                              focus=text(data["focus"], 900), dissent=text(data["dissent"], 1200, True),
                              metrics=readings(plan, data["metrics"]), participants=text(data["participants"], 500),
                              board=plan["members"], objective=plan["objective"], chairman=plan["chairman"])
                if library:
                    query = " ".join(record[k] for k in ("title", "decision", "focus", "dissent"))
                    record["institution"] = [institution.snapshot(c) for c in institution.retrieve(library, query)]
                if data.get("followup"):
                    if not isinstance(data["followup"], dict):
                        raise ValueError("Compromiso no válido.")
                    update(items, {**data["followup"], "id": None, "status": "open", "evidence": ""})
                    record["followup"] = items[-1]["id"]
                meetings.insert(0, record)
            else:
                item = update(items, data)
                record.update(title=item["task"], changed=item["id"])
        elif action == "review":
            monday = today - timedelta(days=today.weekday())
            existing = db.execute("SELECT body FROM history WHERE kind='review' AND day>=? AND day<?",
                                  (monday.isoformat(), (monday + timedelta(days=7)).isoformat())).fetchone()
            if existing:
                return json.loads(existing[0])
            record = dict(day=today.isoformat(), recorded=moment.isoformat(), title="Revisión semanal",
                          report=current_report(learning.load(db, today)), items=items)
        elif action != "state":
            raise ValueError("Acción desconocida.")
        if action != "state":
            rev += 1
            db.execute("INSERT INTO history VALUES(?,?,?,?)",
                       (rev, action, record["day"], json.dumps(record, ensure_ascii=False)))
            if action == "review":
                return record
        history = [dict(revision=i, kind=k, day=d, title=t) for i,k,d,t in db.execute(
            "SELECT revision,kind,day,json_extract(body,'$.title') FROM history ORDER BY revision DESC")]
        friday = today + timedelta(days=(4 - today.weekday()) % 7)
        if friday == today and moment.hour >= 9:
            friday += timedelta(days=7)
        trials = learning.load(db, today)
        if library:
            topics = settings.get("metric_topics", {})
            library["by_metric"] = {
                label: [c["id"] for c in institution.retrieve(library, topics.get(label, label), 2)]
                for label in plan["metrics"]
            }
        return dict(trials=trials, name=settings["name"], objective=plan["objective"], members=plan["members"], today=today.isoformat(), next=friday.isoformat(),
                    revision=rev, history=history, items=items, last=meetings[0] if meetings else None,
                    library=library, review=current_report(trials))


if __name__ == "__main__":
    print(json.dumps(dispatch("review", {})["report"], ensure_ascii=False, indent=2))

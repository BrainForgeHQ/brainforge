"""Prospective local scorecards. No model training or changes to expert sources."""

from datetime import date, timedelta
import json
import math


def required(value, limit=600):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Indica el contexto, la fuente y las observaciones solicitadas.")
    return value.strip()


def number(value):
    if type(value) not in (int, float) or abs(value) > 1e15 or not math.isfinite(value):
        raise ValueError("Falta un valor numérico válido.")
    return value


def compare(forecast, actual):
    gap = actual - forecast["target"]
    hit = gap >= 0 if forecast["direction"] == "min" else gap <= 0
    return dict(actual=actual, delta=actual - forecast["baseline"], gap=gap, hit=hit)


def predict(plan, items, data, today, trials):
    item = next((i for i in items if i["id"] == data["item"]), None)
    if not item or item["status"] in ("done", "cancelled"):
        raise ValueError("Elige una propuesta o un compromiso vigente.")
    due = date.fromisoformat(data["due"])
    if due <= today:
        raise ValueError("La fecha de evaluación debe ser posterior a hoy.")
    metric = required(data["metric"])
    if metric not in plan["metrics"] or data["direction"] not in ("min", "max"):
        raise ValueError("Indicador o criterio desconocido.")
    if any(t["item"] == item["id"] and t["metric"] == metric and not t.get("result") for t in trials):
        raise ValueError("Ya hay una evaluación pendiente para ese compromiso e indicador.")
    confidence = data.get("confidence")
    if confidence is not None and not 0 <= number(confidence) <= 100:
        raise ValueError("Usa una probabilidad de 0 a 100.")
    return dict(item=item["id"], task=item["task"], expert=item["expert"], owner=item["owner"],
                test=item["test"], metric=metric, baseline=number(data["baseline"]),
                target=number(data["target"]), direction=data["direction"], confidence=confidence,
                baseline_source=required(data["baseline_source"]), context=required(data["context"]),
                start=today.isoformat(), due=due.isoformat(), end=(due+timedelta(days=6)).isoformat(),
                objective=plan["objective"], chairman=plan["chairman"])


def guidance(result):
    if result["mode"] == "unused":
        return "Revisar la barrera de ejecución antes de volver a proponer la acción."
    if result["mode"] == "uncertain":
        return "Acordar una medición comparable y repetir la prueba antes de sacar conclusiones."
    if not result["hit"]:
        return "Replantear el supuesto y probar una alternativa antes de ampliar."
    if result["concern"]:
        return "Se alcanzó la meta con reservas. Revisar los efectos adversos antes de repetir."
    return "Considerar otra prueba en condiciones similares. Comprobar que el resultado se repita."


def evaluate(trials, data, today):
    key = data["forecast"]
    trial = next((t for t in trials if t["id"] == key), None)
    if not trial or type(key) is not int:
        raise ValueError("Predicción desconocida.")
    mode = data["mode"]
    if mode not in ("applied", "uncertain", "unused"):
        raise ValueError("Indica si se aplicó la recomendación.")
    result = dict(forecast=key, mode=mode, evidence=required(data["evidence"]),
                  lesson=required(data["lesson"]), reviewer=required(data["reviewer"], 120))
    if trial.get("result"):
        result.update(replaces=trial["result"]["revision"], reason=required(data["reason"]))
    if mode == "applied":
        if data.get("source") == "minutes":
            candidate = trial.get("candidate")
            if not candidate or candidate["revision"] != data.get("meeting"):
                raise ValueError("Verifica el acta y su medición.")
            actual, day = candidate["actual"], candidate["day"]
            result["meeting"] = candidate["revision"]
        elif data.get("source") == "manual":
            day = date.fromisoformat(data["observed"]).isoformat()
            actual = number(data["actual"])
            if trial.get("candidate") and (actual != trial["candidate"]["actual"]
                                           or day != trial["candidate"]["day"]):
                result["difference"] = required(data.get("difference"))
        else:
            raise ValueError("Selecciona la procedencia del resultado.")
        if not trial["due"] <= day <= min(trial["end"], today.isoformat()):
            raise ValueError("La medición debe corresponder a la semana acordada y no ser futura.")
        if type(data["concern"]) is not bool:
            raise ValueError("Revisa los efectos adversos.")
        result.update(compare(trial, actual), day=day, concern=data["concern"])
    result["advice"] = guidance(result)
    return result


def load(db, today):
    trials = {}
    for rev, kind, raw in db.execute(
            "SELECT revision,kind,json_extract(body,'$.assessment') FROM history "
            "WHERE kind IN ('forecast','outcome') ORDER BY revision"):
        value = json.loads(raw)
        if kind == "forecast":
            trials[rev] = dict(value, id=rev)
        else:
            trials[value["forecast"]]["result"] = dict(value, revision=rev)
    for t in trials.values():
        if t["due"] > today.isoformat():
            continue
        # Freeze the first non-missing reading; never pick the best result retrospectively.
        rows = db.execute("SELECT revision,day,json_extract(body,'$.metrics') FROM history "
                          "WHERE kind='meeting' AND revision>? AND day BETWEEN ? AND ? "
                          "ORDER BY day,revision", (t["id"], t["due"], min(t["end"], today.isoformat())))
        for rev, day, raw in rows:
            value = json.loads(raw).get(t["metric"])
            if value is not None:
                t["candidate"] = dict(compare(t, value), revision=rev, day=day)
                break
    return list(reversed(trials.values()))


def summary(trials, today):
    lessons, pending, errors = [], [], []
    hits = total = adverse = 0
    for t in trials:
        result = t.get("result")
        common = {k:t[k] for k in ("id", "item", "expert", "task", "context", "metric",
                                    "direction", "baseline", "target", "due", "end")}
        if not result:
            pending.append(dict(common, due_now=t["due"] <= today.isoformat(),
                                candidate=t.get("candidate")))
            continue
        lessons.append(dict(common, **result))
        if result["mode"] == "applied":
            total += 1
            hits += int(result["hit"])
            adverse += int(result["concern"])
            if t["confidence"] is not None:
                errors.append((t["confidence"]/100 - int(result["hit"])) ** 2)
    lessons.sort(key=lambda r:r["revision"], reverse=True)
    return dict(total=total, hits=hits, misses=total-hits, adverse=adverse,
                excluded=len(lessons)-total, pending=pending, lessons=lessons,
                scored=len(errors), brier=round(sum(errors)/len(errors), 4) if errors else None)


def enrich(report, trials, today):
    stats = summary(trials, today)
    report["learning"] = stats
    for p in stats["pending"]:
        if p["due_now"]:
            report["agenda"].append(f"¿Qué evidencia hay para evaluar «{p['task']}» con {p['metric']}?")
    for lesson in stats["lessons"][:3]:
        report["agenda"].append(f"Al revisar «{lesson['task']}», ¿sigue siendo comparable "
                                f"el contexto «{lesson['context']}»? {lesson['advice']}")
    return report


def adapt(board, lessons):
    """Only affect the local case, never a generic board or the documentary model."""
    case = board.get("scenario")
    if not case:
        return board
    memory = {}
    priority = set()
    for expert, _, _, task, _ in case["actions"]:
        matching = [v for v in lessons if v["task"] == task and v["expert"] == expert]
        if not matching:
            continue
        comparable = [v for v in matching if v["mode"] == "applied"]
        concerns = [v for v in comparable if not v["hit"] or v["concern"]]
        if concerns:
            priority.add(expert)
        last = matching[0]
        check = ("¿Qué cambió desde el resultado adverso y qué prueba permitiría volver a intentarlo?"
                 if concerns else "¿Qué condiciones deben mantenerse para comprobar esta hipótesis otra vez?")
        memory[task] = dict(question=check, count=len(comparable), concerns=len(concerns),
                            lesson=last["lesson"], context=last["context"], revision=last["revision"],
                            advice=last["advice"], expert=expert)
    if memory:
        board["memory"] = memory
        session = board["session"]
        session["agenda"].sort(key=lambda a: a["expert"] not in priority)
        for a in session["agenda"]:
            questions = [m["question"] for m in memory.values() if m["expert"] == a["expert"]]
            if questions:
                a["countercheck"] += " " + questions[0]
        if session["chairman"] in priority:
            session["opening"] += " ¿Qué resultado adverso de la presidencia debemos revisar primero?"
    return board

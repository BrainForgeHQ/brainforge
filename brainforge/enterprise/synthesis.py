"""Optional local board synthesis. Keep inference outside the SQLite writer lock."""
from http.client import HTTPException

from brainforge.chairman import facilitate, select
from brainforge.deliberation import CROSS_CHECK
from brainforge.discovery import DEFAULT_MODEL, STRING
from brainforge.semantic import local_chat
from .store import session


def synthesize(question, board, chat):
    if board["plan"]["action"] != "compare_checks":
        return {"status": "insufficient_evidence"}
    checks = [board["checks"][i] for i in board["plan"]["check_order"][:12]]
    inputs = {"objective": question, "checks": [c["test"] for c in checks]}
    inputs["experiment"] = ("Compara la misma tarea antes y después de un piloto. "
                            "Registra por separado la respuesta a cada pregunta. "
                            + " ".join(inputs["checks"]))
    prompt = """Return one short question IN SPANISH for the board to resolve if the
    observed outcomes differ. Mention two specific checks in a hypothetical scenario.
    Do not assume a causal link or invent thresholds. No commentary. Start with ¿ and end with ?"""
    draft = chat(DEFAULT_MODEL, prompt, inputs, dict(tension=STRING))
    question_text = draft.get("tension")
    if (not isinstance(question_text, str) or not question_text.strip().startswith("¿")
            or not question_text.strip().endswith("?")
            or len(question_text) > 500):
        return {"status": "withheld"}
    draft = {"tension": question_text, "experiment": inputs["experiment"],
             "recommendation": board["plan"]["decision_rule"]}
    flags = ("unverified_shared_constraint", "confused_entities_or_units", "assumed_causal_link",
             "omitted_check", "unsupported_claim")
    audit = chat(DEFAULT_MODEL, CROSS_CHECK + """
    Identify the specific sentence that fails and explain why in reason, or explain why the
    comparisons are supported. Reject unsupported claims. Check coverage in the full experiment,
    not just the recommendation. Conditional proposals are not findings. Select the first
    applicable failure or none. Approve only if no failure applies.""",
                 {**inputs, "draft": draft}, {"reason": STRING,
                  "failure": {"type": "string", "enum": [*flags, "none"]}, "approved": {"type": "boolean"}})
    if audit.get("approved") is not True or audit.get("failure") != "none" or not audit.get("reason"):
        return {"status": "withheld"}
    return {"status": "reviewed", "origin": "BrainForge simulation", "checks": checks, **draft}


def consult(token, experts, question, signed_only=False, synthesize_board=False, *, chairman=None, chat=local_chat):
    if type(synthesize_board) is not bool:
        raise ValueError("Invalid synthesis flag")
    with session(token) as org:
        if chairman is not None:
            if not isinstance(chairman, str) or not isinstance(experts, list):
                raise ValueError("Invalid chair or participants")
            org.require(chairman)
            if not experts:
                allowed = {r["id"] for r in org.experts() if r["catalog"]}
                experts = select(chairman, question, allowed, signed_only)
            if chairman not in experts:
                raise ValueError("Include the chair in the board")
        board = org.board(experts, question, signed_only)
        if chairman is not None:
            board["session"] = facilitate(board["positions"], chairman)
            if board["session"]["missing"]:
                return board
    if synthesize_board:
        try:
            board["synthesis"] = synthesize(question, board, chat)
        except (ValueError, OSError, HTTPException):
            board["synthesis"] = {"status": "unavailable"}
        with session(token) as org:
            if [org._evidence(e, question, signed_only) for e in experts] != board["positions"]:
                raise ValueError("Board evidence changed. Retry.")
    return board

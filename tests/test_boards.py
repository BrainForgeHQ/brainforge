import json
from pathlib import Path

import pytest

from brainforge.boards import Catalog
from brainforge.cli.main import main


DEMO = Path(__file__).resolve().parents[1] / "examples" / "board"


def test_objective_selects_board_with_exact_evidence():
    catalog = Catalog(DEMO)
    result = catalog.board("Captar clientes con presupuesto y operaciones limitadas")
    assert result["status"] == "complete"
    assert [m["id"] for m in result["members"]] == ["finanzas", "operaciones", "ventas"]
    for member in result["members"]:
        evidence = member["evidence"]
        paragraphs = (DEMO / evidence["source"]).read_text().strip().split("\n\n")
        assert paragraphs[evidence["paragraph"] - 1] == evidence["quote"]
    other = catalog.board("Simplificar CONFIGURACION e integracion para clientes", size=1)
    assert other["members"][0]["id"] == "producto"


def test_no_match_or_unsupported_member():
    catalog = Catalog(DEMO)
    assert catalog.board("Explorar astronomía")["status"] == "no_match"
    result = catalog.board("Presupuesto", members=("ventas", "finanzas"))
    assert result["status"] == "partial"
    assert result["members"][0]["evidence"] is None
    assert result["members"][1]["id"] == "finanzas"


@pytest.mark.parametrize("args", [
    {"members": ("ventas", "ventas")}, {"members": ("missing",)}, {"size": 0}
])
def test_invalid_board(args):
    with pytest.raises(ValueError):
        Catalog(DEMO).board("Clientes", **args)


def test_source_boundaries_and_absence(tmp_path):
    profile = json.loads((DEMO / "ventas.json").read_text())
    for source, error in [("../outside.md", ValueError), ("absent.md", FileNotFoundError),
                          ("empty.md", None)]:
        profile["sources"] = [source]
        (tmp_path / "ventas.json").write_text(json.dumps(profile))
        catalog = Catalog(tmp_path)
        if error:
            with pytest.raises(error):
                catalog.board("Clientes")
        else:
            (tmp_path / source).write_text("  ")
            assert catalog.board("Clientes")["status"] == "insufficient_evidence"


def test_cli_json(capsys):
    main(["--catalog", str(DEMO), "board", "Presupuesto", "--member", "finanzas"])
    assert json.loads(capsys.readouterr().out)["members"][0]["evidence"]["paragraph"] == 3


def test_large_catalog_and_no_redundant_seats(tmp_path):
    (tmp_path / "text.md").write_text("Ventas y producto")
    for number in range(1000):
        profile = dict(name=str(number), topics=["producto" if number == 999 else "ventas"],
                       sources=["text.md"], question="¿Qué revisar?")
        (tmp_path / f"e{number}.json").write_text(json.dumps(profile))
    catalog = Catalog(tmp_path)
    assert len(catalog.experts) == 1000
    result = catalog.board("Ventas y producto")
    assert [m["id"] for m in result["members"]] == ["e0", "e999"]

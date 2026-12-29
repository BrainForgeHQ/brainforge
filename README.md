# Brainforge
Building the Cognitive Infrastructure for Digital Experts

## Assemble a review board locally

From the repository root with Python 3.11 or later, list profiles and submit an objective.

```sh
python3 -m brainforge.cli.main --catalog examples/board experts
python3 -m brainforge.cli.main --catalog examples/board board \
  "Captar clientes sin exceder el presupuesto ni saturar operaciones"
python3 -m brainforge.cli.main --catalog examples/board board \
  "Simplificar la configuración para clientes" --member producto --member ventas
```

After installation, `brainforge` replaces `python3 -m brainforge.cli.main`.
The example contains fictional pilot data. Each member supplies a prewritten
review question and at most one exact paragraph from a local document.
There is no model inference, deliberation or automated decision.

### Add a profile

Use a dedicated catalog directory with one JSON file per expert. The file stem
is the ID (lowercase ASCII letters, digits, underscores or hyphens). Copy
[the sales profile](examples/board/ventas.json) and edit its name, topics,
question and sources. Source paths point to UTF-8 Markdown or text files
inside the catalog. Separate paragraphs with blank lines. Use trusted local
files that the calling process has permission to share.

### Call from a process

```python
from pathlib import Path
from brainforge.boards import Catalog

catalog = Catalog(Path("examples/board"))
review = catalog.board("Revisar presupuesto y operaciones", size=2)
for member in review["members"]:
    print(member["name"], member["question"], member["evidence"])
```

Reuse the catalog for repeated calls. Reload it after changing profiles.
Automatic selection picks up to three profiles by default. At each step the
profile covering the most remaining objective keywords wins, with ties
broken by ID. Matching ignores case and accents and uses whole words.
Use `--size` to change the limit or repeat `--member` to fix the roster in order.

The CLI writes JSON to stdout. Check `status` before consuming results.

- `no_match` means no profiles matched.
- `insufficient_evidence` means no selected member returned a passage.
- `partial` means some selected members lack a passage.
- `complete` means every selected member returned a passage. It says nothing
  about factual accuracy, coverage of the objective or agreement.

A passage is ranked by distinct shared topic words. A tie keeps the first
passage in source order. Citations use one-based paragraph numbers in the
current documents. Missing or invalid files cause a nonzero CLI exit.
The catalog is an experimental application interface. It makes no assumptions
about permanent Expert or Brain ownership.

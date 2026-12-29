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

## BF-007 · Import one YouTube source

Run from the repository root with the optional dependency installed
(`python3 -m pip install -e '.[youtube]'` or an existing `yt-dlp` on PATH).
Only import material you have permission to process.

```sh
python3 -m brainforge.cli.main forge --brain jensen \
  --source https://youtu.be/PY6TSu3U1Rg --auto-captions
python3 -m brainforge.cli.main --catalog brains/jensen board "Aislamiento de agentes"
python3 -m brainforge.cli.main --catalog brains/jensen board "Energía e infraestructura"
```

The default requests manual English captions. Use `--language` for another
language. Explicit `--auto-captions` requests the original automatic track
(e.g. en-orig) instead. Availability depends on the video. The importer
requests JSON3 captions only. No audio or video is saved.

The local bundle in `brains/<brain>/assets/imports/<video>-<language>-<mode>/`
contains raw captions, normalized Markdown, JSON-compatible YAML metadata
and a derived evidence index. New runs validate and reuse the same bundle.
The index contains provisional statements and timestamp links, one per
roughly 30-second passage. Passage boundaries can split ideas or mix speakers.
Use the index for retrieval and check the original before attribution.
The counts printed by forge describe this source only. Historical placeholders
and brain.yaml are not a live inventory.

The Jensen board reads curated Spanish notes in `assets/research`, not raw
captions. The notes distinguish Huang's signed NVIDIA article from the
Dell conversation. The JSON quote field reproduces a local note, not a
verbatim quote from Huang. Additional imports require editorial review
before their findings are added to this profile. Full local bundles are
ignored by Git.

## Research with the Jensen profile

See the [source inventory](brains/jensen/assets/research/README.md) for
coverage, provenance and examples. The local transcript search returns
unverified speaker excerpts. Only reviewed notes participate in board selection.

## Experimental decision support

From the repository root, run these examples with Python 3.11 or newer.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen ask --expert jensen "¿Cómo reducir la latencia de agentes antes de comprar GPU?"
python3 -m brainforge.cli.main --catalog brains/jensen ask --expert jensen --signed-only "energía y redes"
python3 -m brainforge.cli.main --catalog brains/jensen board --with-advice "liderazgo y cultura"
python3 -m brainforge.cli.main --catalog brains/jensen candidates "inference tokens"
```

The first three commands work from the checked-in notes. The last command
requires local English caption bundles. It returns at most one sentence
candidate per bundle, with the surrounding caption window, its start time
and the character offset inside that window. Sentence boundaries are
heuristic. Candidates are unverified and never become advice automatically.
Keep this output local when it contains transcript material.

The [nine decision cases](brains/jensen/analysis/jensen.toml) are editorial
applications by BrainForge. Topic words select cases. The system cannot
interpret negation or answer arbitrary questions. Each case links to
[reviewed note excerpts](brains/jensen/analysis/notes.json). The excerpts
are paraphrases. Each record identifies a signed article, an unverified
speaker or third-party commentary. Multiple links may refer to the same work.

A case is withheld if a required note changes or is excluded by the signed
filter. After editorial review of an updated paragraph, update its exact
summary, URL, attribution and SHA-256 of the stripped UTF-8 paragraph.
The checksum identifies the local text only. It does not authenticate
the speaker or validate the linked source.

Check the advice status separately from board retrieval status. Supported
means that every matched case has its required references. Partial means
some cases were withheld. Insufficient evidence means all matched cases
were withheld. No match means no configured topic matched. Existing board
responses are unchanged unless callers opt into advice.

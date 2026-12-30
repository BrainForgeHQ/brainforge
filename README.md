# Brainforge
Building the Cognitive Infrastructure for Digital Experts

## BrainForge Studio

From the repository root, run `python3 -m brainforge.studio --open`.
The Spanish workspace runs at http://127.0.0.1:8765/ by default. Use
`--port` to change it. Stop the foreground server with Ctrl+C.

Browse expert profiles, evidence, mental models and decision history locally.
The board preview works offline with literal matches. Semantic expansion and
live deliberation use the local Ollama model. Saving a reviewed proposal
requires an explicit selection and category.

**Single-user prototype.** Loopback access does not isolate accounts or
local processes. Drafts and board records are unencrypted. Use anonymized
examples on a trusted device. Internal drafts under `.brainforge/drafts/`
are separate from active profiles. Audience and consent entries document
intent. Production publication requires identity and permission checks,
human approval, retention controls and revocation. Do not expose this
server over a network. See [asset credits](brainforge/studio/static/CREDITS.md).

## Orchestrate a documentary board

Run from the repository root. The first command previews selection offline.
The second runs a local Ollama deliberation and looks up compatible decisions.

```sh
python3 -m brainforge.cli.main orchestrate '¿Qué inversión en GPU?' --plan --signed-only
python3 -m brainforge.cli.main orchestrate \
  '¿Qué comprobar antes de ampliar la infraestructura de IA para mejorar la experiencia del cliente?' \
  --signed-only --category infraestructura
```

The default catalog root is `brains`. To change it, put `--catalog PATH`
before `orchestrate`. Each immediate subdirectory can provide one or more
documentary profiles with matching analysis files. Routing uses normalized
case terms and checks evidence, pending challenges and signature restrictions
before a seat is assigned. It prioritizes uncovered terms. A second supported
perspective with different evidence can complete the quorum on a shared topic.
Use `--size` for a limit between two and five, default three.

If direct matches do not reach quorum, `--semantic` allows a local Ollama
call even in preview mode. It links exact phrases from the objective to
existing case terms. Inspect `expansions` for ambiguous matches. The board
receives the original question. It can withhold a recommendation. The CLI
exits with status 1 on no match, insufficient support or failed review.

Supply `--category` to look up at most three recent records in that category
with matching participants, catalog paths, cases, tests, evidence and signature
mode. Use `memory show ID` to read a record. Imported records are pointers
only. For local runs, an explicit unhelpful or inconclusive human rating
can prompt the synthesis to recheck a participant's assumptions. Independent
proposals and peer reviews never receive history. Private observations do
not enter the deliberation prompt. Use `--no-memory` to skip retrieval.
To save the resulting board use `--remember` with a category. The decision
ID appears in `board.decision_id`. Preview and rejected runs never save a board.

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
The basic `board` command runs without a language model.

### Deliberate locally with Ollama

```sh
python3 -m brainforge.cli.main --catalog examples/board deliberate \
  "¿Cómo captar clientes sin exceder el presupuesto ni saturar operaciones?"
```

Use `--member` repeatedly for explicit seats or `--size` for automatic
selection. To combine catalogs, pass `--include-catalog PATH` for each
additional directory. IDs must be unique. The example profiles and pilot
data are fictional. Keep them separate from real operating data.

Each eligible member sees only the objective, its own question and source
material before the first round closes. Each then reviews every other
proposal separately. A local model proposes a synthesis and checks it
against the full record in another call. Mixed catalogs receive an extra
check for unsupported assumptions across contexts. Two to five supported members
require two to twenty directed reviews. The same model plays all roles.
Outputs are simulated perspectives and may contain factual errors.

Follow `author` and `target` from each review to `positions` for exact
source records. Plain profiles use the board paragraph. Configured profiles
require supported editorial advice and use its verified references. A
pending challenge on a matched model withholds that seat. No data is
imported into any profile. Check the JSON status before use.

- `reviewed` means the synthesis passed local review. Inspect `open_issues`
  for conditions, disagreements and uncertainties even when review passes.
- `partial` means at least two members contributed and others abstained.
- `no_match` or `insufficient_evidence` leaves the synthesis absent.
- `review_failed` suppresses the unverified discussion and synthesis.

### Convene the Jensen Huang and Jeff Bezos profiles

The [Bezos catalog](brains/bezos/README.md) draws on six shareholder
letters. Both profiles are documentary simulations. The following example
limits both seats to signed sources.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen deliberate \
  '¿Qué comprobar antes de ampliar la infraestructura de IA para mejorar la experiencia del cliente?' \
  --include-catalog brains/bezos --signed-only
```

The flag withholds an entire seat if any required premise lacks a signed
source. A plain paragraph alone cannot qualify. Check `withheld` and
`eligible` when fewer than two seats remain. Each position lists matched
case IDs, editorial tests and its own reference records. A documentary
board compares outcomes separately before proposing a shared experiment.

### Decision memory

Add `--remember CATEGORY` to a deliberation to retain the reviewed board
locally. Run `python3 -m brainforge.cli.main memory review --pending` for
an advisory review. The [decision review guide](docs/decision-review.md)
covers actions, observations, attribution, retention and review tests.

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

## Local semantic analysis and speaker attribution

Run from this checkout with Ollama on 127.0.0.1:11434 and an installed local
model supporting structured JSON responses. The tested default is
`qwen3.6:35b-a3b`. Select another installed model with `--model`.
The fixed-rule `ask` command remains available without a model.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen reason --expert jensen \
  "¿Cómo saber si una inversión en aceleradores resolvería las esperas?"
python3 -m brainforge.cli.main --catalog brains/jensen reason --expert jensen \
  --signed-only "¿Qué limita la capacidad si el suministro eléctrico es fijo?"
```

To use speaker-specific evidence, first import the Lex Fridman and Dwarkesh
Patel videos as described in the [inventory](brains/jensen/assets/research/README.md).
Then fetch their published transcripts and inspect the coverage.

```sh
python3 -m examples.align_jensen
python3 -m brainforge.cli.main --catalog brains/jensen speakers
python3 -m brainforge.cli.main --catalog brains/jensen reason --expert jensen \
  --speaker-only "¿Qué papel desempeña el ecosistema de desarrolladores en la adopción de CUDA?"
```

The alignment example downloads the pages from [Lex Fridman](https://lexfridman.com/jensen-huang-transcript/)
and [Dwarkesh Patel](https://www.dwarkesh.com/p/jensen-huang) into the ignored
local imports folder. It reuses those snapshots. The speaker command counts
matched text spans, not utterances or unique claims. Matching requires at
least nine consecutive normalized words unique within the publisher's
transcript. The match stays inside one labeled passage and one caption window.
The parser skips ambiguous overlaps and explicit speaker changes. Names are
publisher labels, not voice identification. Unmatched material stays unverified.
A link points to the start of the caption window. Character offsets address
the matching text inside the normalized paragraph. The publisher turn number
counts parsed text blocks. Local results may contain source excerpts.

The model expands a question into English search terms. Word overlap selects
up to eight aligned excerpts from distinct caption windows for the configured
speaker. By default the model also sees integrity-checked editorial notes,
including panel and third-party material. Use `--speaker-only` to restrict
analysis to matched spans or `--signed-only` for signed-article notes.
The application verifies reference IDs and asks the same model in a separate
call to review the synthesis against the cited material. This is a fallible
self-check. Read the sources before acting. Generated advice belongs to
BrainForge. It does not express the speaker's endorsement.

Callers should consume `basis`, `application`, `limitation` and `evidence`
only on `generated`. The other outcomes are `insufficient_evidence` and
`review_failed`. Service or configuration errors cause a nonzero CLI exit.
No generated response is added to the knowledge base automatically.

## Mental models, concept links and disagreement

The [Jensen graph](brains/jensen/analysis/jensen.graph.json) adds editorial
principles, limits and directed relationships to the decision cases. Every
relationship references a specific note. An absent or changed note removes
its edges and disables models that depend on them. No graph database is required.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen concepts --expert jensen --concept agentes --depth 2
python3 -m brainforge.cli.main --catalog brains/jensen ask --expert jensen "Costo de inferencia"
python3 -m brainforge.cli.main --catalog brains/jensen audit --expert jensen
```

The concepts command follows links in both directions for one to four hops
and preserves the original direction in the output. Omit the concept for the
full graph. Both concepts and audit support `--signed-only`. The latter
restricts the graph to notes based on signed articles.

A model consists of an editorial principle, a boundary condition and a test.
The board with `--with-advice` and the ask command return the model and links
alongside the proposed application. The reason command can use matching
models as guidance, never as evidence. Speaker-only mode excludes these hints.

Two checks have different roles.

- Structured comparisons group edges with the same subject, relation and
  object. Opposite polarities in identical explicit conditions produce a
  possible contradiction. Missing conditions require review. Different
  values for the same condition are reported as a context change. Conditions
  are curated categorical labels, without inference about overlapping ranges.
  The system withholds affected advice. A generated answer citing a flagged
  note returns `conflict_review` without the recommendation.
- The optional audit runs the local model once per distinct pair of notes
  sharing a model or concept. It returns explanations and references for
  review. Its findings do not change the graph or override a source.
  This review covers the selected notes, not all raw caption combinations.

## Discover recurring mental models

Run the following command after importing the English captions. Discovery
uses the local Ollama model configured for semantic analysis. Use `--model`
to select another installed model. Omit `--compare jensen` to skip the
optional comparison with the current editorial models.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen discover --compare jensen
```

The command analyzes the entire workspace's indexed automatic English caption
bundles. The comparison profile only affects the last step. The command
produces a JSON summary on stdout and writes the following local artifacts
under `brains/jensen/assets/imports/discovery/`, ignored by Git.

| File | Contents |
| --- | --- |
| `report.html` | Searchable Spanish review with English caption excerpts and video links |
| `report.json` | Provisional models, coverage, source references and checksums |
| `proposals.json` | Earlier single-window proposals, including ones without corroboration |

### How to interpret results

1. The importer validates the original captions, normalized paragraphs and
   timestamps against each evidence index. Each window enters one first-pass
   batch. Batches never mix videos. The prompt asks for up to three rules per
   batch, so coverage of the text does not imply exhaustive extraction.
2. The pipeline interleaves videos and asks the model to group similar
   decision mechanisms. It then merges related groups. A theme alone is
   insufficient to establish a rule.
3. A synthesis pass receives up to ten original windows from distinct videos
   and channels. A separate call to the same model checks the principle
   against these windows. At least two matching windows must survive both
   passes. The code rejects duplicate channels and normalized exact repeats.
   Separate channels may still represent the same conversation.
4. Candidates remain outside the expert's answers and graph. Review the
   passages and speakers before attribution. The boundary and test are
   generated hypotheses. A conflict flag concerns only the sampled passages.
   A missing related model does not establish novelty.

Repeat the command after an interruption. Stage caches are keyed by model
name, task instructions, input and schema. Use a distinct model tag if
changing weights. The HTML contains local transcript material, so keep it
private. The links seek to the beginning of a caption window.

## Incremental consolidation

From the repository root, reconcile an expert against local automatic English
caption indexes, or request consolidation after forging a source.

```sh
python3 -m brainforge.cli.main --catalog brains/jensen consolidate --expert jensen
python3 -m brainforge.cli.main forge --brain jensen --auto-captions \
  --source https://youtu.be/PY6TSu3U1Rg --consolidate jensen
```

The initial pass can reuse discovery proposals when the model, corpus and
cached batches match. Then it tracks each video separately. Every run checks
the local files. An unchanged source keeps its proposals and links, even when
new videos sort before it. A changed video is reprocessed locally. Removing a
bundle retires its links from the active view. A missing or modified candidate
anchor flags the candidate for review. Historical snapshots still contain
previous references. Consolidation does not erase private material.

The classifier compares only windows selected during extraction with existing
editorial principles and discovery candidates. It proposes at most one link
per window. A second pass checks that link. A blind pass must independently
agree and locate a unique 6–18 word span in the original paragraph. All passes
use the same model, so this can still miss links or produce false positives.
A link remains a suggestion, not a verified fact or speaker attribution.
Source timestamps point to the window. Character offsets are zero-based
and exclude the end. A new video is not necessarily independent evidence.

Each successful change writes a JSON snapshot and a Markdown review in
`brains/<brain>/assets/imports/consolidation/<expert>/history/`.
The atomic `current.json` pointer contains the full active state and the
parent revision. The command returns the report path, source and link deltas,
and the number of calls made during that run. The workspace uses an advisory
writer lock. Interrupted updates can reuse cached model responses. Raw source
material, reports and caches stay local. A model or rule change can invalidate
classifications. Use a new model tag when replacing model weights.

New proposals stay in the per-video ledger, even without a matching rule.
Run discovery separately to group them into new candidate principles. Neither
command edits approved models or automatically changes expert responses.

### Continuous expert evaluation

```sh
python3 -m brainforge.cli.main --catalog brains/jensen evaluate --expert jensen
python3 -m brainforge.cli.main --catalog brains/jensen evaluate --expert jensen --semantic
```

The CLI runs the editorial suite after `consolidate` and `forge --consolidate`
when `evaluation/<expert>.json` exists, including on unchanged imports.
A failed check exits with code 1 after printing the result. The consolidated
snapshot remains available for review. Candidate challenges and changed
anchors appear separately in `pending_review` and require human review.

Each question specifies an expected status, exact case and withheld lists,
and a minimum set of source URLs. Signed questions reject unsigned evidence.
The graph check flags opposing claims with overlapping or missing context
and checks that designated source pairs retain their distinct conditions.
The optional semantic suite calls local Ollama. Jensen's two signed-source
questions check citation and abstention behavior. They cannot establish
general accuracy or validate every claim in generated prose.

Local reports under `assets/imports/evaluations/<expert>/` include the
consolidation revision and individual results. Each question set, mode and
model tag has its own first-run baseline. The CLI compares against both
that baseline and the preceding run. Improvements and regressions count
changes in pass status. Other differences appear under `changed`.
Identical observations share one history file. The first run establishes
a reference even if some checks fail.

### Strategic decisions

```sh
python3 -m brainforge.cli.main --catalog brains/jensen strategy --expert jensen \
  '¿Conviene comprar más GPU para reducir la latencia de nuestros agentes o primero optimizar el costo de inferencia?'
python3 -m brainforge.cli.main --catalog brains/jensen evaluate --expert jensen --strategy
```

Strategy uses local Ollama to compose two to four editorial models. Direct
keyword matches are required. With fewer than two matches, the model may
select complementary principles from the eligible graph. With more than
four matches, narrow the question. Each contribution includes its editorial
boundary, test and original evidence records. The recommendation, assumption,
risk, experiment and reversal criterion are BrainForge hypotheses. Citations
document the premises. They do not attribute the recommendation to the expert.

A missing required premise, unresolved conflict or failed review withholds
the plan. The optional `--signed-only` filter currently leaves just one
eligible Jensen model, so it cannot support a composite decision. The first
version excludes digits in generated prose to prevent invented numerical
thresholds. The same local model reviews the draft in a second call and can
still miss errors. The separate strategy suite checks model selection,
sources, abstention and graph context. Review the actual reasoning before
acting on any proposal.

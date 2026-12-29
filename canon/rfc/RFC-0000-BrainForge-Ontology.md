# RFC-0000 — BrainForge Ontology

**Status:** Approved — Reconstructed

**Approval date:** 2026-12-29

**Reconstruction date:** 2026-12-29

**Intended location:** `canon/rfc/RFC-0000-BrainForge-Ontology.md`

**Related documents:** `canon/foundation/BrainForge-Manifesto.md`, `canon/foundation/NORTH_STAR.md`, `canon/rfc/RFC-0001-Knowledge-Extraction.md`

## 1. Purpose and status

Define a shared vocabulary for BrainForge: the concepts that describe evidence, knowledge, expertise, and the processes that connect them. The ontology should make it possible for human developers and AI engineering agents to reason about the same system without confusing its domain with its implementation technology.

This is a reconstruction of the missing RFC-0000, not its verbatim original. The historical handoff recovered the topic and a partial vocabulary, but not the complete original definitions or formal approval. This RFC distinguishes three kinds of statements:

- **Implemented:** observed in the inspected repository; this describes behavior, not necessarily the intended final design.
- **Existing specification:** a requirement or direction documented in RFC-0001 or NORTH_STAR. RFC-0001 itself is still a Draft.
- **Proposed:** a concept or principle included in the approved vocabulary whose technical adoption still requires separate review. It is not an authorization to modify the Core.

The words SHALL and SHALL NOT in quotations from RFC-0001 retain their original status as draft specification language. Approval covers the reconstructed ontology. Proposed technical rules require separate approval before they become normative.

## 2. Scope and non-goals

This RFC describes the conceptual domain, the existing minimum data model, relationships, and the distinction between acquisition, extraction and application of knowledge. It is independent of a specific model or persistence technology.

It does not select a database, graph engine, vector store, embedding strategy, LLM provider, serialization format, agent runtime, UI, API or CLI framework. It does not finalize a deduplication algorithm, versioning protocol, confidence formula or contradiction-resolution policy. Those choices require separate decisions when they become necessary.

## 3. Foundational concepts

### 3.1 Source

**Status:** Proposed conceptual definition; source fields implemented on Evidence.

The original origin of information: for example, a video, interview, publication, document, meeting or other identifiable record. A Source establishes where information came from. It is not itself a Knowledge Unit.

Source identity should be distinguishable from the identity of a local imported representation. A source may be referenced by a URL or another locator appropriate to its type. Public accessibility does not establish permission to store or redistribute its content.

No standalone `Source` class, source registry or canonical source identity policy is present in the inspected Core.

### 3.2 Evidence Asset (`EvidenceAsset`)

**Status:** Proposed concept; named in NORTH_STAR.

An acquired or imported representation of source material, together with information needed to identify and contextualize it. A transcript, document or other supported representation may be an Evidence Asset.

An asset is distinct from the source itself and from the smaller fragments extracted from it. It is intended to preserve the acquired material and metadata so that subsequent transformations can be traced to it.

A Markdown file and a separate YAML metadata file are the working convention in the Jensen workspace. This does not establish a general storage schema or a registered `EvidenceAsset` object. The metadata file for the selected video exists, but its `status: imported` is not supported by a non-empty transcript in the inspected remote tree.

### 3.3 Transcript

**Status:** Implemented as a local text input; proposed as an acquired asset representation.

A textual representation of audiovisual speech. Its content should retain the source's meaning and distinguish available original captions, automatically generated captions, and subsequent transformations where relevant. A transcript is not a summary or a set of verified factual claims.

The current `TranscriptForge` reads UTF-8 Markdown and splits it into paragraphs. Acquisition, timestamp preservation, caption normalization, language selection and validation are not implemented in that pipeline. The final transcript format and required locator scheme are open decisions.

### 3.4 Evidence Fragment (`EvidenceFragment`)

**Status:** Named in NORTH_STAR; basic fragment behavior implemented through `Evidence`; no separate class.

A bounded portion of an Evidence Asset that can support the extraction or verification of knowledge. The fragment should remain traceable to its asset and source, with enough context to preserve meaning.

A paragraph is the current provisional fragmentation unit. It is not a permanent ontological requirement. Other source types may need other boundaries. The historical proposal to introduce `EvidenceAsset` and rename or separate `EvidenceFragment` was deferred; this RFC does not mandate that refactor.

### 3.5 Evidence

**Status:** Implemented domain class.

Exact docstring from `brainforge/domain/evidence.py`:

> A source-backed piece of information that supports one or more Knowledge Units.

Evidence is the supporting information associated with a Knowledge Unit. In the current implementation an `Evidence` object also serves as a transcript fragment. A future separation between fragment representation and supporting evidence is possible, but its exact semantics have not been accepted.

Evidence establishes that information appears in a source. It does not, by itself, prove that a speaker's assertion is objectively true. Evidence can support, qualify or challenge a conclusion, subject to a future relationship and contradiction model.

### 3.6 Claim

**Status:** Proposed future concept; no class or RFC-0002 observed.

An assertion identifiable in evidence, kept sufficiently close to what the source actually states to distinguish the source's claim from later interpretation or synthesis. A single fragment may contain several claims; a claim may need more than one fragment for context.

A Claim layer was discussed as a way to separate extraction of assertions from construction of Knowledge Units. It is not required by the current deterministic pipeline or the next importer task. Its cardinalities, identity and relationship to Knowledge Units remain to be specified.

### 3.7 Knowledge Unit (`KnowledgeUnit`, KU)

**Status:** Implemented domain class; intended semantics described in RFC-0001.

Exact docstring from `brainforge/domain/knowledge_unit.py`:

> Smallest independent unit of expertise inside BrainForge.

A Knowledge Unit is intended to represent a meaningful statement of knowledge with its supporting Evidence and confidence. It may have tags, metadata and relationships to other Knowledge Units.

RFC-0001 requires that every Knowledge Unit reference one or more Evidence objects. Its statement must preserve factual accuracy, context and meaning. Unsupported conclusions and unrelated concepts must not be merged into a single unit.

The current `KnowledgeBuilder` creates one provisional KU per Evidence, copies the entire fragment as the statement, uses the first period-delimited segment truncated to 80 characters as the title, and assigns `confidence=0.80`. This demonstrates the pipeline contract, not semantic extraction, atomicity or validated trustworthiness. The title is a label, not a stable identity.

### 3.8 Relationship

**Status:** Field implemented; semantics proposed.

A connection between Knowledge Units that helps organize knowledge beyond isolated statements. Relationships may eventually express meaningful connections or dependencies, but no edge taxonomy has been accepted.

The existing `KnowledgeUnit.relationships` is a list of UUIDs. It has no implemented edge types, direction rules, relationship-level provenance, validation, graph traversal or automatic relationship builder. A Knowledge Graph is a future organized representation of these connections, not an existing graph database.

### 3.9 Mental Model

**Status:** Proposed future concept.

An organized representation of connected knowledge, principles or patterns that can support reasoning within a domain. A Mental Model may draw on multiple Knowledge Units and Relationships. Its exact representation, validation and lifecycle remain open.

### 3.10 Expert

**Status:** Proposed future concept.

A bounded digital capability that applies organized knowledge to questions or tasks in a defined domain. An Expert is intended to explain the evidentiary basis of its conclusions, communicate limitations and distinguish source-backed statements from interpretation.

An Expert is not synonymous with an LLM, prompt or chatbot persona. A person-based Expert is a representation derived from available material, not the real person or a claim of their endorsement.

The proposed first Expert is a limited Jensen Huang AI Strategy Expert. No Expert class, reasoning engine, evaluation set or approved Expert interface exists in the inspected Core. The precise ownership and cardinality of Experts relative to Brains are open.

### 3.11 Brain

**Status:** Implemented domain class and workspace convention; broader vision proposed.

Exact docstring from `brainforge/domain/brain.py`:

> A continuously evolving cognitive system that organizes knowledge around a specific domain, person, company, project, or topic.

A Brain has a purpose and organizes knowledge around that purpose. The current Brain directly contains Knowledge Units and can append a new Knowledge Unit to its in-memory list. The Jensen workspace also has a `brain.yaml` descriptor.

The broader vision includes assets, fragments, relationships, provenance and potentially multiple Experts. The historical discussion also depicted Experts as a layer leading to a Brain. Neither depiction settles ownership or cardinality. Do not infer an implemented registry, persistent aggregate or multi-Expert model from the conceptual vision.

### 3.12 Answer

**Status:** Proposed future concept.

A result produced by applying knowledge to a question. The historical proposed shape included `question`, `response`, `evidence_used`, `confidence`, `reasoning_chain` and `generated_at`.

This is not an approved schema. An auditable answer should provide source references, a concise explanation of its evidentiary basis, and uncertainty where appropriate. The historical name `reasoning_chain` does not require disclosure of private model reasoning; its final representation is open.

### 3.13 Canon

**Status:** Directory structure implemented; governance concept proposed.

The body of foundational documents, specifications, architectural decisions and standards that guides the evolution of BrainForge. The existing repository separates `foundation`, `rfc`, `adr`, `architecture`, `standards`, `roadmap` and `competitive-intelligence`.

The Canon should distinguish drafts from accepted decisions and make the reasoning behind consequential changes recoverable. It is project governance and documentation, not the same thing as the knowledge contained inside an individual Brain. An executable Canon or automated Canon validator has been discussed but not implemented.

## 4. Processing concepts and responsibilities

| Concept | Intended responsibility | Observed state |
|---|---|---|
| Importer | Acquire external source material and metadata without conflating acquisition with semantic extraction. | `YouTubeImporter` stub proposed in BF-006.2; not observed in the inspected remote. |
| Forge / Pipeline | Transform input through defined stages. `TranscriptForge` fragments a transcript into Evidence. | Basic deterministic `TranscriptForge` implemented. |
| Builder | Construct domain objects from existing inputs. | `KnowledgeBuilder.build(Evidence) -> KnowledgeUnit` implemented. |
| Knowledge Extraction Engine | Derive supported Knowledge Units from one or more Evidence objects under RFC-0001. | Deterministic builder is a preliminary implementation; no semantic/LLM extractor. |
| Refiner / Reviewer / Merger | Potentially review, improve or reconcile knowledge. | Proposed; no contracts or classes established. |
| Plugin | Extend capabilities without coupling the Core to a specific technology. | Directory exists; interface and extension points not defined. |
| Expert / reasoning runtime | Apply organized knowledge to a question or task. | Proposed; no implementation observed. |

`Wisdom` was discussed as the future application of knowledge in an appropriate context. It is not a current domain entity or a requirement of the first vertical slice.

## 5. Relationships and conceptual architecture

### 5.1 Current implemented path

```mermaid
flowchart TD
    T[Local Markdown transcript] --> F[TranscriptForge]
    F --> E[Evidence objects]
    E --> K[KnowledgeBuilder]
    K --> U[KnowledgeUnit objects]
    U --> B[Brain: in-memory collection]
    U -->|supporting evidence reference| E
```

This path creates one Evidence per non-empty paragraph and one KU per Evidence. It preserves the paragraph text and order in the returned list. It does not establish a persistent asset registry, full source provenance or semantic knowledge extraction.

### 5.2 Intended conceptual path (proposed)

```mermaid
flowchart TD
    S[Source] -->|acquisition| A[Evidence Asset]
    A -->|fragmentation| F[Evidence Fragment]
    F --> E[Supporting Evidence]
    E -->|extraction| K[Knowledge Unit]
    E -.-> C[Claim: optional future layer]
    C -.-> K
    K -->|connections| R[Relationships / Knowledge Graph]
    R -.-> M[Mental Models]
    K --> B[Brain]
    B -.-> X[Expert capability]
    M -.-> X
    X -.-> Q[Evidence-backed Answer]
```

Solid arrows describe intended conceptual relationships, not necessarily implemented classes. Dashed arrows indicate future or unresolved layers. A Transcript is one possible representation of an Evidence Asset. The diagram is a reconstruction for review, not an approved database schema. It does not decide whether a Brain owns an Expert or an Expert references one or more Brains.

### 5.3 Cardinalities and integrity

| Relationship | Known or proposed rule |
|---|---|
| Brain → KnowledgeUnit | Implemented as a list, zero or more; exclusive ownership or sharing is not enforced. |
| KnowledgeUnit → Evidence | RFC-0001 requires one or more. Current dataclass permits an empty list; this is a known gap. |
| Evidence → KnowledgeUnit | Evidence docstring permits support of one or more KUs. No inverse index or minimum-use constraint is implemented. |
| Source → Evidence Asset | Proposed: one source may yield multiple acquired representations or revisions. Final identity rules open. |
| Evidence Asset → Evidence Fragment | Proposed: an asset may produce multiple fragments. No implemented asset linkage or cardinality validator. |
| KnowledgeUnit → Relationship → KnowledgeUnit | UUID list exists; edge semantics, direction, integrity and cardinalities beyond the list are open. |
| Brain ↔ Expert; Claim ↔ KnowledgeUnit | Future; no final cardinalities approved. |

## 6. Existing data model — reference, not a migration specification

The following fields were observed at commit `7fef20f80c922b5a7c2deb066702f0e7a6e8c36e`. See the Python files for the authoritative current implementation.

| Entity | Fields and defaults |
|---|---|
| `Brain` | `id: UUID` (`uuid4`); `name`, `description`, `purpose`: `str`; `knowledge_units: List[KnowledgeUnit]`; `tags: List[str]`; `version: str = "0.1.0"`; `created_at: datetime` (UTC). |
| `Evidence` | `id: UUID` (`uuid4`); `source_type`, `source_title`, `source_url`, `content`, `author`, `published_at`: `str`; `tags: List[str]`; `metadata: Dict[str, str]`; `created_at: datetime` (UTC). |
| `KnowledgeUnit` | `id: UUID` (`uuid4`); `title`, `statement`: `str`; `evidence: List[Evidence]`; `tags: List[str]`; `relationships: List[UUID]`; `metadata: Dict[str, str]`; `confidence: float = 1.0`; `created_at: datetime` (UTC). |

Strings and collections default to empty values unless noted. `Brain.add_knowledge_unit()` appends to the list. No storage backend, explicit provenance object, asset identifier, KU revision history or relationship validator is implemented.

## 7. Ontological invariants and unresolved decisions

### 7.1 Evidence and provenance

RFC-0001 states: “Evidence precedes Intelligence.” and “No Knowledge Unit may exist without traceable evidence.” It also specifies source, content, metadata and provenance as Evidence input properties.

Proposed interpretation: the evidence-to-knowledge chain should allow a reviewer to locate the supporting material, understand its context and distinguish source content from derived content. The original source reference and any transformation that affects interpretation should remain recoverable.

Current gap: `TranscriptForge` sets `source_url=""`, uses the local filename stem as source title, and does not read the asset YAML or store timestamps, offsets or transformation history. An object reference alone is not full provenance. The exact required fields and locators are open; this RFC does not silently add them to the dataclasses.

### 7.2 Identity and duplicates

Brain, Evidence and KnowledgeUnit currently receive random UUIDs per instance. These are object identifiers, not proof of stable identity across imports. The Jensen metadata identifier `001` is a local asset label; no mapping to the UUID scheme is implemented.

Proposed principle: identity should be distinct from a display title, and repeated acquisition should not be mistaken for new independent evidence. The policies for canonical source IDs, content hashes, fragment IDs, semantic equivalence, idempotent imports and merging are undecided. Do not implement a permanent policy by assumption.

### 7.3 Versions and evolution

RFC-0001 states: “Knowledge Units may evolve over time. Previous versions shall remain reconstructable.” Git versions the repository and Canon, and Brain has a version string. Neither fact implements knowledge revision history.

Proposed interpretation: retain the ability to reconstruct a prior knowledge state and the evidence on which it depended. The distinction between a new unit, a revision, supersession, correction and deletion, as well as revision identifiers and migration rules, requires a future decision.

### 7.4 Confidence

RFC-0001 requires a score between 0.0 and 1.0. The current builder uses 0.80; the dataclass default is 1.0. The existing test verifies the builder's constant, not its accuracy or calibration. No range validator is implemented.

Proposed interpretation: confidence communicates a qualified assessment of support or uncertainty, not an automatic guarantee of truth. The score's exact meaning, aggregation, calibration and treatment of source reliability remain undecided. Do not interpret 0.80 as a demonstrated 80% probability of correctness.

### 7.5 Contradictions and uncertainty

No contradiction policy has been recovered as an accepted decision. Consensus Extraction and model comparison were discussed as possible future approaches.

Proposed principle: preserve relevant disagreement and its context rather than silently deleting inconvenient evidence or treating model agreement as truth. Distinguish contradictory claims, changing views over time, incompatible contexts and missing evidence. The edge types, source weighting, resolution policy and human review mechanism remain open.

### 7.6 Storage and portability

The historical handoff records a proposal for Markdown and YAML, Git for Canon, JSON generated later, and Obsidian as a possible view rather than the source of truth. The inspected repository contains Markdown and YAML but no persistence engine.

This RFC does not make those proposals mandatory or select a database. The conceptual model should remain portable across storage and AI technologies. A future storage decision should specify how identity, provenance, versions, access controls and reconstruction are maintained.

### 7.7 Extraction and AI

RFC-0001 requires preservation of factual accuracy, context and meaning; avoidance of hallucinations, invented facts, unrelated merges and unsupported conclusions; and model independence.

The current one-to-one Builder is a baseline. A semantic extraction engine may produce a different number of KUs from the number of fragments, provided the evidence contract is maintained. No LLM provider, extraction prompt, consensus strategy or evaluation metric has been approved. AI integration is not required for the immediate importer task.

## 8. Near-term validation and scope boundary

The current vertical slice is intentionally small. Its observed test contracts are:

1. `tests/test_transcript_forge.py`: three non-empty paragraphs produce three Evidence objects in order, with expected type, title and content.
2. `tests/test_knowledge_builder.py`: a known Evidence produces the expected provisional title, statement, supporting reference and confidence of 0.80.

The user previously reported `2 passed in 0.02s`; no new execution was performed during this reconstruction.

The next historical objective is a real Jensen transcript, acquired reproducibly and passed through the existing pipeline. The selected source is `https://youtu.be/PY6TSu3U1Rg`. The remote transcript is empty under its old filename; the user reported renaming it locally. The last proposed importer sequence was BF-006.2 followed by BF-007. Its final scope and interface remain open.

Suggested validation for review (new synthesis, not a recovered acceptance contract): use an authorized, non-empty transcript; preserve source metadata; show non-zero Evidence and KU counts, equal for the current one-to-one builder; demonstrate that the supporting evidence can be located; and use repeatable tests. If source acquisition fails, do not fabricate text or report success. A future semantic extractor is not constrained to one KU per fragment.

Do not introduce Claim, Mental Model, Expert, graph storage, embeddings or a new identity scheme solely to complete the importer. Do not change the existing Core merely to make this reconstructed ontology appear implemented. Any necessary changes should be scoped and reviewed separately.

## 9. Pending decisions requiring separate approval

| Decision | When it matters |
|---|---|
| Decide whether Evidence and EvidenceFragment should eventually be separate entities. | Before changing the domain model. |
| Define the minimum source/asset provenance and fragment locator, including the treatment of automatic captions and source rights. | Before claiming a real import is fully traceable. |
| Define stable identity, reimport behavior and deduplication. | Before implementing persistent or idempotent asset registration. |
| Define KU revision semantics, confidence interpretation and contradiction handling. | Before semantic extraction and knowledge reconciliation are treated as trustworthy capabilities. |
| Define Brain/Expert ownership, Answer contract and evaluation criteria. | Before building the first operational Expert. |

Storage backend, LLM provider, embeddings, vector databases, marketplace and distribution model remain outside the scope of this RFC. They may be addressed in later RFCs or ADRs without assuming their identifiers in advance.

## 10. Source and reconstruction record

- `brainforge/domain/brain.py`, `evidence.py`, `knowledge_unit.py`, `brainforge/pipelines/transcript_pipeline.py`, `brainforge/builders/knowledge_builder.py`, the two tests, and the Jensen workspace were inspected in GitHub. The exact domain docstrings are preserved in §§3.5, 3.7 and 3.11.
- `canon/rfc/RFC-0001-Knowledge-Extraction.md` is an existing Draft. Its requirements for evidence, confidence, accuracy, traceability, versioning and model independence are the specification basis for this reconstruction. This RFC does not supersede it.
- `canon/foundation/NORTH_STAR.md` names Evidence Assets, Evidence Fragments, Knowledge Units, Relationships, Metadata and Provenance and describes the one-command product direction.
- `BrainForge-Handoff.md` (2026-12-29), §§3–5, 7 and appendix A, records the recovered historical vocabulary and the distinction between implemented and proposed concepts. It attributes the original RFC-0000 proposal to a historical summary dated 2026-07-01 13:08:53 UTC, mentioning Brain, KnowledgeUnit, Expert, Source, Plugin, Pipeline, Canon, relationships and versioning. No verbatim original definitions or formal acceptance were recovered.
- GitHub history shows this file was first committed empty in `59d7158e56f7010d1aa87f0f5442da782a93fd80` (2026-07-01) and remains empty in the inspected `main` at `7fef20f80c922b5a7c2deb066702f0e7a6e8c36e`. No non-empty version was found in the inspected path history.

The definitions, diagrams, proposed invariants and suggested validation in this reconstruction are new editorial synthesis grounded in those sources. They are not represented as original quotations or prior founder approvals. Local uncommitted files and the complete founding chats were not available for verification. The founder approved this reconstruction on 2026-12-29. Proposed technical contracts remain pending separate approval.

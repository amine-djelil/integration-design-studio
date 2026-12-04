[Version française](unified-design-review.fr.md)

# Design, review and decide within a single project

Version 0.3.0. The input remains independent of platforms and organisations.
This version closes the gap between detailed proposal and review: every design
dossier is assessed by the common engine, even during a run with other rules.
Decisions remain explicit and attached to exact versions.

## Try the workflow with one command

Python 3.10 or later. From the project root, with no installation and no key:

```bash
python -m iaf review-demo --output ../essai-revue
```

The directory must be new. RESULTATS.md and summary.json describe twelve
invariants. The demonstration produces an incomplete draft, refuses to approve it,
adds options and mechanisms, exercises a single simulated decision, changes the candidate
and checks that the earlier decision must be re-examined. It also reproduces
the former bypass case with a rule that only checks the flow name.
That case now remains Blocked. No account, LLM or tenant is contacted.

The simulated decision is marked demonstration. It has no value as a real
approval and does not become an applicable local approval. The simulation helper
refuses a real local workspace. The design command and revisions never create
an ArchitectureDecision.

## Prepare a design and its justifications

```bash
python -m iaf design --need examples/design/need.json --profile examples/design/workato.json --options examples/design/options.json --justifications examples/design/justifications.json --classification synthetic --output ../mon-projet
```

The options and justifications supplied are for teaching purposes. Replace their content
with that of the project; do not present the example’s ERP assumptions as
attested guarantees. The brief_sha256 of these two files must be recomputed if
the need changes. It corresponds to the canonical UTF-8 JSON, sorted keys, no whitespace.
Platform name values are used to select the declared context,
not to detect a vendor capability automatically.

Outputs: design.json, DESIGN.md, dossier-bundle.json and workspace. The command
JSON also returns the real run_token to use for the review. DESIGN.md
contains the alternatives, mechanisms, controls and arbitrations of the common engine.
The Run’s ValidationReport is the reference assessment. The proposal’s internal mode
property only covers its first structural check; it does not
replace the complete review assessment.

A Partial result returns code 2; Blocked returns 3. These codes do not mean
that the files were not written. The absence of structured justification
or of options leaves obligations unresolved. A requirement without coverage,
an explicitly unsupported capability or the absence of a candidate in a supplied options
registry blocks. The presence of a mechanism does not prove its validity:
a human satisfaction review is required for each requirement.

## Revise without overwriting the previous dossier

```bash
python -m iaf design-revise --file ../mon-projet/design.json --profile examples/design/boomi.json
```

The command returns the real path of the new document, for example
design-r2.json, its report, its bundle and a new Run. Omitted inputs are
retained; a change to the need requires updating the records
linked to its fingerprint. The project keeps its identity and its classification. Do not
introduce real data into a project classified synthetic: create a correctly
classified project instead. An identical revision is refused as pointless; a
base that is no longer the latest revision is refused as outdated.

The old design.json remains intact and replayable with the same executor. It is not
automatically renamed as the latest version. For the next revision, use
the path returned by the previous command. Decisions remain attached to
their old Run; impact reports dependency changes without rewriting them.

```bash
python -m iaf design-verify --file ../mon-projet/design-r2.json
python -m iaf design-status --file ../mon-projet/design-r2.json
python -m iaf --workspace ../mon-projet/workspace impact
```

## Conduct the human review

Read the design and its evidence. Use the exact token of the returned Run, represented
here by TOKEN_REEL. Generating an empty form approves nothing:

```text
python -m iaf --workspace ../mon-projet/workspace review-form --run TOKEN_REEL --output ../revue.json
```

The architect fills in each rationale personally after examining the question and the
sources. An answer must set out the judgement and its conditions, not a mere
“OK”. The form is bound to the exact Run; a form from another revision,
a modified question, a duplicate or an empty justification are refused.
Unresolved deterministic controls are not turned into human
questions and cannot be lifted by this form.

After the review, the authorised architect can personally run:

```text
python -m iaf --workspace ../mon-projet/workspace decision --id decision-001 --run TOKEN_REEL --outcome approve --rationale JUSTIFICATION_GLOBALE --resolutions-file ../revue.json
```

These commands are instructions for use, not commands executed for a real
dossier in this release. A rejection or a deferral does not require accepting the
arbitrations. Do not supply a resolutions file for these outcomes. The identity
level is always local_os; neither SSO nor enterprise signature.

Generated reports are frozen views. design-status computes the current state;
the report command can produce a new review report including the recorded
decisions. No historical file is modified by a decision.

## Limits and compatibility

The five canonical objects and the 1.0 envelope schemas are retained. Design
details are structured SourceSnapshot supports, not additional canonical
objects. The document and the proposal move to 0.2; options,
justifications and resolutions form are 0.1 contracts.

0.1 documents produced by tool 0.2.0 must be verified with that old
executor. No silent conversion is provided. Their 0.1 briefs and profiles
can feed a new 0.3.0 design. Old Runs also require
their old executor. Changes in the interpretation of scopes are documented
in ADR-009; the synthetic fixtures have been migrated explicitly.

The tool still receives a structured topology. It does not automatically propose
the right architectures from a free-text sentence. Option comparisons
remain filled in by the architect, technology profiles are illustrative,
organisation rules are textual and to be reviewed, and runtime evidence is NOT_RUN.
A design approval accepts a design and its assumptions; it is
neither an importable recipe, nor evidence of equivalence, nor deployment authorisation.

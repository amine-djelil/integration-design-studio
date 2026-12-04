[Version française](pattern-catalog.fr.md)

# Sourced catalogue — Studio 1.3.0

The catalogue separates three things: published concept, IAF adaptation to be discussed,
and behaviour actually tested. It complements the existing local design.
The Studio selector keeps its two patterns, request–response and durable
asynchronous delivery. A sheet does not yet generate a new Studio design.

## Usage

In Studio, open **Sourced catalogue**, filter by family, then consult
the references and the proposed rules. Closing the catalogue restores the form.
External links are opened only on user action.

```bash
python -m iaf patterns
python -m iaf patterns --id eip.aggregator
python -m iaf patterns --export ../mes-patterns
python tools/check_patterns.py --output ../mon-laboratoire-patterns
```

Use a new output directory. The export contains `patterns.json`, the
24 individual sheets (20 references and, since ADR-035, 4 Studio-selectable `studio.*` patterns) and `catalog.json`, importable through the existing knowledge
mechanism. It activates no ruleset. The default classification
is internal; choose `--classification public` only if the notes are public.
`draft-policy-catalog.json` and `draft-policies.json` are a separate,
explicitly optional path: 34 draft rules, local review required. Importing them
does not constitute an approval and the existing controls remain applicable.

## Delivered coverage

| Family | Sheets | Bounded models | Additional Studio design |
|---|---:|---:|---:|
| EIP | 10 | 4 | 0 |
| Microservices | 4 | 0 | 0 |
| AI workflows | 5 | 0 | 0 |
| Autonomous agent | 1 | 0 | 0 |

The router enforces a single choice or an explicit default destination.
The enricher refuses ambiguous or missing references and implicit overwriting.
The splitter creates index, total and correlation for 1 to 1000 elements.
The aggregator processes one group, waits for all indices, ignores exact duplicates,
refuses conflicts and uses an explicit logical deadline. State is held in memory.
These precise choices are IAF adaptations, not universal EIP prescriptions.

The laboratory verifies 23 behaviours, including the six arrival orders of three
fragments, a composition of four models with an explicit oracle and seven
rejections of incorrect provenance. The report links the catalogue and the models
file to their fingerprints. The composed scenario is coded in Python; no
generic interpretation of blueprint, persistence or distribution is proven.

## References and rights

Each sheet contains author, title, URL, precise section, version or an
unversioned mention, consultation date, interpretation and limits. Unversioned
pages may change: their consultation date does not freeze their bytes.
Offline structural verification checks neither future availability
nor the authenticity of the remote content. See the [bibliography](pattern-sources.md).

The IAF wording and rules are the project’s own. Vendors’ illustrations, full
texts and code examples are not reproduced. The catalogue
does not presume an open-source licence on the cited publications. A quotation
does not authorise redistributing protected material under the repository’s licence.

## Recommended next steps

1. Have the sources and adaptations reviewed by an identified architect.
2. Choose a real need before adding models; saga and outbox in particular require
   transactions, compensation and retries that this laboratory does not prove.
3. Define the composition contracts before a graphical editor or a runtime.
4. Qualify each adapter on its platform; retain the decisions and
   translation limits in the exported dossier.
5. For AI, qualify permissions, budgets, stopping criteria and human
   validation with real, separate trials. No LLM call takes place here.

The demonstrated contribution of this version is the local, testable traceability of
sheets, rules and evidence. It demonstrates neither originality of the patterns nor
superiority over ISA-M or CALM.

See [the acceptance testing of this release](pattern-verification.md).

# Project instructions

Read docs/architecture.md, docs/contracts.md and docs/decisions before changing code.
Preserve canonical objects and separate dossier/result/arbitration contracts.
Run `python -m unittest discover -s tests -v` and `python -m iaf demo --output PATH`.
Never claim platform execution, LLM quality, or human approval from synthetic tests.
Keep organization rules out of the core. Do not call external APIs without explicit need.
Procedures under procedures/ are project guidance, not installed personal skills.
Never execute an ArchitectureDecision command for a real dossier on a human's behalf.

For every new or revised pattern, rule or recommendation, record primary sources
(author, title, precise URL/locator, source version or explicit unversioned status,
consultation date, interpretation and reuse limits). Label IAF adaptations separately.
Never infer implementation, human review, standard conformance or native platform
qualification from a bibliographic reference or a passing pure-model test.
Keep pattern-derived policies opt-in and draft until their owner qualifies them.

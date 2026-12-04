[Version française](016-bounded-declarative-composition.fr.md)

# ADR 016 — Declarative linear EIP composition

Project technical decision, 2026-11-01; no business approval.

Following ADR 015, replace the hand-written Python orchestration with a first
closed interpretation of a JSON design. Reuse the four pure models, the
catalog references and the payload validator. Require exact versions,
a synthetic classification and identical adjacent contracts. Reject any
implicit parameter extension or execution of code supplied in the design.

Keep this slice in the CLI and in standalone support files.
Do not modify the canonical contracts or attribute an approval to the result.
The Studio editor and integration into the dossier remain a separate step.
The contract comparison is conservative, not a compatibility calculation.

See [the semantics, sources and limits](../pattern-composition.md).

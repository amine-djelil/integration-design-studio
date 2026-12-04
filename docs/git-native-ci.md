# IAF 1.6 — Git-native architecture reviews

[Version française](git-native-ci.fr.md) · [Documentation index](README.md)

## Goal and assurance

This edition adds a **versioned dossier → CI controls → report →
human review** path. It does not turn passing tests into a decision.
The Studio interface remains optional. The IAF engine remains platform-agnostic
and has no runtime dependency. The data provided is synthetic.

The `git-native-review` job checks the `reviews/<id>/manifest.json` manifests,
the SHA-256 fingerprints of the canonical content of the contracts, the presence of the
manifests in each dossier, the profiles, the
engine's validation rules, the deterministic replay and optionally an
EIP composition witness. It generates `REPORT.md`, `summary.json`, then per
dossier `result.json`, `REVIEW.md`, `ADR-DRAFT.md` and the evidence items.
The design proposal is isolated from human decisions.

## Running from Git (without the Studio or an LLM)

Prerequisite: Python >= 3.10. From the project root, choose an output
directory **that does not exist** and contains no confidential data:

```bash
python tools/check.py
python -m unittest discover -s tests -v
python tools/git_review.py --output ../mes-revues
```

To replay a single dossier:

```bash
python tools/git_review.py --manifest reviews/erp-order/manifest.json --output ../revue-erp
```

The exit code of `tools/git_review.py` is 0 if all dossiers are ready
for human review, 1 if at least one dossier is blocked or a traversal
error occurs. **0 is neither an approval nor a deployment authorization.**
The report consolidates the statuses, controls and unknowns. Each dossier
is verified with versioned files and the local engine, without network calls.

## Example of a versioned manifest

```json
{
  "schema": "iaf-git-review/0.1",
  "id": "erp-order",
  "title": "Commande ERP — synthétique",
  "classification": "synthetic",
  "reviewer_role": "integration-architect",
  "inputs": {
    "need": "examples/design/need.json",
    "profile": "examples/design/workato.json",
    "options": "examples/design/options.json",
    "justifications": "examples/design/justifications.json"
  },
  "contracts": {"order": "examples/design/order-contract.json"},
  "patterns": ["eip.idempotent-receiver", "microservices.transactional-outbox"]
}
```

Paths are relative to the Git root: absolute paths, traversal and symbolic
links are refused. All references must be JSON files
present in the repository, with a maximum size of 2 MiB per input. Each contract
ID of the need must be linked to a concrete file; the canonical SHA-256
is checked. Additional manifest fields are forbidden. The optional
`composition` field references `design` and `witness`; it evaluates only
the four bounded linear EIP models, not a real mediation engine.

## Use on GitHub

The `.github/workflows/check.yml` workflow defines a separate
`git-native-review` job, triggered on `pull_request`, `push` and manually.
It has only `contents: read` and takes no secret, no provider token and no
PR write permissions. The synthetic report is published in **Checks →
Summary** of the run; the full set of evidence is archived as the run artifact
`iaf-git-reviews` with a retention of 14 days. If a dossier is blocked, the
job fails and a repository configured to require this check forbids the merge.
The existing `check` pipeline (platform/Python matrix, tests and demos)
continues to run independently.

**To be configured by the administrator of the target repository**: create a ruleset / a
protection of `main` requiring a pull request, at least one independent human
review and the `git-native-review` status check (as well as the relevant `check`
controls). For designated code owners, add a
`.github/CODEOWNERS` using only accounts/teams that are actually
authorized, then require a review by code owner. No fictional CODEOWNERS is
provided here. Verify the rule with a PR containing a contract change
and a failing control. CI alone does not guarantee that merges are blocked without
active protection in GitHub.

GitHub documentation:
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets
- https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners
- https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands

## Four synthetic dossiers (not four production guarantees)

| Dossier | Actual verification | Not performed |
|---|---|---|
| `eip-composition` | Design, contracts, Splitter → Enricher → Router → Aggregator witness | Middleware execution |
| `erp-order` | Need, contract, options/justifications, pattern sources | ERP call, real idempotency |
| `microservices-saga` | Design, contract, sourced references of the pattern | Compensation, distributed transaction |
| `agentic-incident` | Design, contract, sourced references and authority question | LLM, agents, tool calls, authenticated approval |

The microservices and agentic patterns are **reference-only** entries.
The catalog distinguishes the consulted source from the IAF interpretation; it does not prove
conformance, native execution or originality. The proposals are not
qualified by business acceptance measurements. `REVIEW_REQUIRED` is a
normal result and **the reviewer must still examine the unknowns**.

## Security and limits

Do not put production data, credentials, secrets, internal documents
or personal data in Git manifests/artifacts. GitHub attachments
inherit the visibility of the repository and the workflow, not a new
IAF classification. Size, retention, external access, runners and
the review policy must be qualified before enterprise use.

CI does not sign documents, does not check a reviewer's identity, does not
push an approved ADR or an automatic comment into the PR, does not run
the platforms, measures neither SLA nor migration equivalence, and does not recompute
bibliographic references from the Internet. Approval and
binding to exact revisions require repository protections and an
independent architecture policy. Any exception must be decided by
an authorized human, outside the control job.

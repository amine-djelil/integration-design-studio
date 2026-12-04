# Read first — IAF Studio v1.18

[Français](LIRE-EN-PREMIER.md) · [Quick start](../../START-HERE.md)

**Purpose:** architecture design and review, **not** target-platform flow execution.

Start with `python -m iaf app --open`. The **Advanced Review Workbench** links existing document-citation, alternative-comparison, organizational-policy, technical-constraint and HLD/DD components. It consumes **author-supplied** facts and decisions; it does not independently interpret an entire PowerPoint or approve an architecture. The bundled examples are synthetic; no confidential customer dossier is included.

For an isolated command-line document review:

```bash
python -m iaf evidence-review \
  --source examples/evidence/synthetic-orders.pptx \
  --file examples/evidence/synthetic-assessment.json \
  --output ../example-evidence-review
```

Read `../example-evidence-review/REVIEW.md` and the [English evidence-review guide](../architecture-evidence-review.md). Git-native review remains available through `python tools/git_review.py --output ../git-reviews`.

An authorized architect is responsible for any approval.

# Verification v1.26.0

- `unittest-855.log`: **855 test cases run, 855 passed** (CPython 3.13). Same total under CPython 3.10.20 (`unittest-855-py310.log`, 4 skipped without a recent `jsonschema`).
- `ci-replay.txt`: local replay of the 23 CI steps, all passed.
- jsdom checks against a real local server (scripts included): review workbench, archive, guided form, design↔review dossier flow, engine upgrade (2 scenarios), and `ui_i18n_e2e.mjs` — English by default, French on demand and remembered, reports produced in the screen language (French report from the French screen, English from the English one).
- `wheel-smoke.json`: the 1.26.0 wheel ships the French catalogue (816 entries), the French guidance pages and `ui/i18n.js`; `iaf review-demo` writes English reports and `iaf --lang fr review-demo` French ones.
- Work was split across 12 parallel agents in isolated git worktrees (4 code, 5 documentation, 3 demo data), then merged and verified once on the merged tree.

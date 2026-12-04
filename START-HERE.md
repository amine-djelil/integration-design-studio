# Getting started with IAF Studio

[Version française](COMMENCER-ICI.md) · [README](README.md)

1. Open a terminal at the repository root and run `python3 -m iaf app --open` (Python 3.10 or later; on Windows: `py -3 -m iaf app --open`).
2. In the browser, choose **Review a design**, then **Explore a fictional case** and **Run the review**.
3. Go through the reports: evidence review, declared / deduced matrix, organization rules, HLD, Detailed Design, ADR. Export the ZIP.
4. For a real dossier: load the PPTX, enter the facts with their quotation, declare the integration style, then use the LLM assistant if needed. The prompt is prepared locally and the pasted answer is verified.
5. The design studio (`/`) lets you build a need and record versioned decisions.

IAF checks the traceability of statements; it does not judge the architecture and approves nothing. Full guide: [docs/review-workbench.md](docs/review-workbench.md).

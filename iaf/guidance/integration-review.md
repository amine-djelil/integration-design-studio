# Procedure integration-review version 1

Use to prepare an integration architecture review from a frozen dossier.

1. Read docs/architecture.md and docs/contracts.md. Check the Run references and
   obtain the CLI report; do not reconstruct versions from memory.
2. Distinguish business need, assumption, applicable rule and platform capability.
3. Perform the mandatory controls with `python -m iaf ... run`. Keep its
   exit code and the report even if the mode is Partial or Blocked.
4. Examine missing dependencies and trade-offs without inventing facts.
5. If an assisted rule exists, produce a contribution that conforms to the contract
   returned by `guidance`. Quote only the SourceSnapshots of the dossier.
6. State the provider/model actually used and prompt_version
   `integration-review/1`. If this information is unknown, say so explicitly.
7. Leave arbitration requests to the architect. Never run the decision
   command to approve a real dossier, not even to make a CI pass.

Output: sourced advisory observations, uncertainties and questions. A quotation
proves the declared provenance, not the soundness of the reasoning. A missing
source blocks a factual claim; do not invent a replacement quotation.

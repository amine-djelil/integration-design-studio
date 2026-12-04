# Isolated installation replay

Installed `integration_architecture_framework-1.16.0-py3-none-any.whl` using `pip install --no-deps --no-index` in a separate Python 3.13 venv, outside the source checkout. Confirmed `iaf.__version__ == 1.16.0` and packaged fixture paths exist. Replayed `benchmark-semantic` on the wheel's own `iaf/fixtures/semantic_challenges` and `architecture_benchmark` data, returning `MATCH`, 6/6 seeded contradictions, 6/6 unrelated criterion controls.

No external HTTP or LLM call was made. Command line initially attempted an incorrect Python 3.11 site-packages path; corrected to use the installed module location dynamically. This was a path typo in the smoke-test invocation, not a code failure.

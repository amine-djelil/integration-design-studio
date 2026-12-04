# Contributing

[Version française](CONTRIBUTING.fr.md) · [Documentation index](docs/README.md)

Read AGENTS.md and the design before changing a module. Preserve the boundaries
and the three families of exchange. Propose synthetic cases or data whose rights
and confidentiality permit their use. Do not import enterprise configurations,
secrets, internal contracts or personal data.

For a rule: specify the source, owner, method, applicability, obligation and
whether an exception is possible; provide a relevant positive, negative and unknown case.
For an adapter: declare what is documented, tested locally, observed on the
platform and not supported. Do not present a simulation as native evidence.

Run the tests and tools/check.py. The `tools/*.py` scripts import the `iaf` package:
from a clone, install the package in editable mode (`pip install -e .`) or prefix the
command with `PYTHONPATH=.`, otherwise a version installed in site-packages would be used
instead of the working tree (the `technical_warrants` fixtures would then be re-pinned
with the wrong engine). After any change to the assessment result or to the version,
replay `PYTHONPATH=. python tools/build_technical_warrant_fixtures.py`. CI adds a check but does not constitute
an architecture approval. Any incompatible change to a schema or to the
governance mode requires an ADR.

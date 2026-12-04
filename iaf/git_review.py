"""Git-native, offline architecture review of versioned synthetic design dossiers.

Review results are evidence for a pull request, never an architecture decision.
All inputs are explicit repo-relative files; no network or provider execution.
"""
import hashlib
import re
from pathlib import Path

from . import __version__
from .composition import run as run_composition
from .design import build, verify_document
from .model import FrameworkError, digest, fail, read_json
from .patterns import get as get_pattern, load as load_patterns
from .store import atomic_json
from .assurance import SCOPE_NOTICE
from .i18n import tr

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$")
_INPUTS = {"need", "profile", "observations", "options", "justifications", "behavior"}
_MAX_INPUT_BYTES = 2 * 1024 * 1024


def _single_line(value):
    return str(value).replace("\r", " ").replace("\n", " ").replace("|", "\\|")


def validate_manifest(value):
    """No extra fields or implicit decisions; public PR artefacts use synthetic data."""
    required = {"schema", "id", "title", "classification", "inputs", "contracts", "patterns", "reviewer_role"}
    optional = {"composition", "description"}
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - required - optional:
        fail("GIT_REVIEW_MANIFEST", "Missing or unknown manifest fields")
    if value["schema"] != "iaf-git-review/0.1" or value["classification"] != "synthetic":
        fail("GIT_REVIEW_MANIFEST", "Only versioned synthetic Git review dossiers are supported")
    if not isinstance(value["id"], str) or not _ID.fullmatch(value["id"]):
        fail("GIT_REVIEW_MANIFEST", "Invalid review id")
    for key in ("title", "reviewer_role"):
        if not isinstance(value[key], str) or not value[key].strip():
            fail("GIT_REVIEW_MANIFEST", "Missing " + key)
    if "description" in value and not isinstance(value["description"], str):
        fail("GIT_REVIEW_MANIFEST", "Description must be text")
    inputs = value["inputs"]
    if not isinstance(inputs, dict) or not {"need", "profile"} <= inputs.keys() or inputs.keys() - _INPUTS:
        fail("GIT_REVIEW_MANIFEST", "Require need/profile; unknown input keys are forbidden")
    if any(not isinstance(path, str) or not path for path in inputs.values()):
        fail("GIT_REVIEW_MANIFEST", "Inputs must refer to repository-relative JSON files")
    contracts = value["contracts"]
    if not isinstance(contracts, dict) or not contracts or any(
            not isinstance(cid, str) or not _ID.fullmatch(cid)
            or not isinstance(path, str) or not path for cid, path in contracts.items()):
        fail("GIT_REVIEW_MANIFEST", "Explicit contract id to JSON path mapping is required")
    patterns = value["patterns"]
    if not isinstance(patterns, list) or any(not isinstance(x, str) or not x for x in patterns):
        fail("GIT_REVIEW_MANIFEST", "Patterns must be a list of catalogue identifiers")
    if len(patterns) != len(set(patterns)):
        fail("GIT_REVIEW_MANIFEST", "Duplicate pattern reference")
    if "composition" in value:
        c = value["composition"]
        if not isinstance(c, dict) or set(c) != {"design", "witness"} or any(not isinstance(x, str) or not x for x in c.values()):
            fail("GIT_REVIEW_MANIFEST", "Composition requires design and witness paths")
    return value


def _safe_json(root, relative):
    """Reject absolute, parent-traversing and symlink paths, even within the repository."""
    if not isinstance(relative, str) or "\\" in relative or "\x00" in relative:
        fail("GIT_REVIEW_PATH", "Invalid input path")
    path = Path(relative)
    if path.is_absolute() or not path.parts or any(p in (".", "..") for p in relative.split("/")) or path.suffix != ".json":
        fail("GIT_REVIEW_PATH", "Only direct repository-relative JSON paths are allowed")
    target = root / path
    if any((root / Path(*path.parts[:n])).is_symlink() for n in range(1, len(path.parts) + 1)):
        fail("GIT_REVIEW_PATH", "Symlink input is forbidden")
    if not target.resolve().is_relative_to(root.resolve()) or not target.is_file():
        fail("GIT_REVIEW_PATH", "Input missing or escapes repository")
    if target.stat().st_size > _MAX_INPUT_BYTES:
        fail("GIT_REVIEW_PATH", "Input exceeds the 2 MiB limit")
    content = target.read_bytes()
    return read_json(target), {"path": path.as_posix(), "sha256": hashlib.sha256(content).hexdigest()}


def _manifest_paths(root):
    """A declared dossier without a manifest must fail rather than vanish from CI."""
    folder = root / "reviews"
    if not folder.is_dir():
        return []
    return sorted(d / "manifest.json" for d in folder.iterdir() if d.is_dir())


def review_one(root, manifest, output):
    """Recompute an IAF design and optionally a bounded EIP synthetic witness."""
    root = Path(root).resolve()
    manifest = Path(manifest)
    manifest_relative = manifest.relative_to(root) if manifest.is_absolute() else manifest
    if len(manifest_relative.parts) != 3 or manifest_relative.parts[0] != "reviews" or manifest_relative.parts[2] != "manifest.json":
        fail("GIT_REVIEW_PATH", "Manifest must be reviews/<name>/manifest.json")
    data, manifest_evidence = _safe_json(root, manifest_relative.as_posix())
    validate_manifest(data)
    if data["id"] != manifest_relative.parts[1]:
        fail("GIT_REVIEW_MANIFEST", "Manifest ID must match its review directory")
    output = Path(output)
    if output.exists():
        fail("OUTPUT_EXISTS", "Each Git review must use a new output directory")
    output.mkdir(parents=True)
    inputs = {}
    evidence = {"manifest": manifest_evidence, "inputs": {}, "catalog_sha256": None}
    for key, path in data["inputs"].items():
        inputs[key], evidence["inputs"][key] = _safe_json(root, path)
    expected_contracts = {x["id"]: x["sha256"] for x in inputs["need"].get("contracts", [])}
    if set(expected_contracts) != set(data["contracts"]):
        fail("GIT_REVIEW_CONTRACT", "Every declared contract must have a pinned file")
    evidence["contracts"] = {}
    for cid, path in data["contracts"].items():
        contract, file_evidence = _safe_json(root, path)
        file_evidence["canonical_sha256"] = digest(contract)
        evidence["contracts"][cid] = file_evidence
        if digest(contract) != expected_contracts[cid]:
            fail("GIT_REVIEW_CONTRACT", "Contract fingerprint differs from design brief: " + cid)
    library = load_patterns()
    evidence["catalog_sha256"] = digest(library)
    references = []
    for key in data["patterns"]:
        p = get_pattern(key, library)
        references.append({"id": p["id"], "version": p["version"],
                           "implementation": p["implementation"]["level"],
                           "review_state": p["review"]["state"],
                           "sources": [{"title": s["title"], "url": s["url"],
                                        "checked_on": s["checked_on"]} for s in p["sources"]]})
    result = build(inputs["need"], inputs["profile"], output / "design",
                   inputs.get("observations"), data["classification"],
                   inputs.get("options"), inputs.get("justifications"),
                   behavior=inputs.get("behavior"))
    verified = verify_document(result["document"])
    if not verified["identical"]:
        fail("GIT_REVIEW_REPLAY", "Design replay is not identical")
    document = read_json(result["document"])
    composition = None
    if "composition" in data:
        d, d_evidence = _safe_json(root, data["composition"]["design"])
        w, w_evidence = _safe_json(root, data["composition"]["witness"])
        evidence["composition"] = {"design": d_evidence, "witness": w_evidence}
        composition = run_composition(d, w)
        atomic_json(output / "composition-witness.json", composition)
    checks = document["proposal"]["checks"]
    blocked = result["mode"] == "Blocked" or any(c["status"] == "FAIL" for c in checks)
    status = "BLOCKED" if blocked else "REVIEW_REQUIRED"
    summary = {"schema": "iaf-git-review-result/0.1", "version": __version__,
               "id": data["id"], "title": data["title"], "status": status,
               "mode": result["mode"], "reviewer_role": data["reviewer_role"],
               "manifest": manifest_relative.as_posix(), "evidence": evidence,
               "patterns": references, "checks": checks,
               "unknowns": document["proposal"]["unknowns"],
               "design_sha256": digest(document["proposal"]),
               "design_replay": "IDENTICAL", "composition_witness":
               "SYNTHETIC_PASS" if composition is not None else "NOT_RUN",
               "platform_execution": "NOT_RUN", "human_approval": "NOT_RECORDED",
               "deployment_authorized": False, "llm": "DISABLED"}
    atomic_json(output / "result.json", summary)
    md = ["# " + tr("IAF review — {title}").format(title=_single_line(data["title"])), "", tr(SCOPE_NOTICE), "",
          tr("**CI status: {status}** — Human validation remains mandatory.").format(status=status), "",
          tr("- Need: `{id}`").format(id=_single_line(data["id"])),
          tr("- Execution: deterministic, offline, synthetic data only"),
          tr("- Design: `{mode}`; identical replay").format(mode=_single_line(result["mode"])),
          tr("- Business / platform / LLM validation: **NOT RUN**"), "",
          "## " + tr("Design controls"), "",
          tr("| Control | Status | Scope |"), "|---|---|---|"]
    md += ["| " + " | ".join(_single_line(c[key]) for key in ("id", "status", "scope")) + " |" for c in checks]
    md += ["", "## " + tr("Patterns and provenance"), ""]
    if not references:
        md.append(tr("No catalogue pattern selected."))
    for p in references:
        md.append("- **" + _single_line(p["id"]) + "** — " + p["implementation"]
                  + tr("; catalogue review: {state}").format(state=p["review_state"]))
        for s in p["sources"]:
            md.append(tr("  - Reference: {title} — {url}").format(title=_single_line(s["title"]), url=s["url"]))
    md += ["", "## " + tr("EIP composition"), "",
           tr("Synthetic witness: **{witness}**. No deployment and no native guarantee of the target.").format(
               witness=summary["composition_witness"]), "", "## " + tr("Open points"), ""]
    md += [tr("- {question} (owner: {owner})").format(question=_single_line(u["question"]), owner=_single_line(u["owner"]))
           for u in summary["unknowns"]]
    md += ["", "## " + tr("Decision"), "", tr("**AWAITING THE ARCHITECT** — no automatic approval."), ""]
    (output / "REVIEW.md").write_text("\n".join(md), encoding="utf-8", newline='\n')
    draft = ["# ADR — " + _single_line(data["title"]), "", tr(SCOPE_NOTICE), "", "Status: PROPOSED / HUMAN_REVIEW_REQUIRED", "",
             "## " + tr("Context"), "", _single_line(inputs["need"]["objective"]), "",
             "## " + tr("Fingerprints and reference version"), "",
             tr("- Design SHA-256 (IAF proposal): `{sha}`").format(sha=summary["design_sha256"]),
             tr("- Pattern catalogue SHA-256: `{sha}`").format(sha=evidence["catalog_sha256"]), "",
             "## " + tr("Alternatives and trade-offs"), ""]
    options = inputs.get("options")
    if options:
        draft += [tr("Question: {question}").format(question=_single_line(options["question"])), "",
                  tr("Proposed candidate (not approved): **{option}**").format(
                      option=_single_line(options["proposed_option"] or tr("no candidate"))), ""]
        for alternative in options["alternatives"]:
            draft += ["### " + _single_line(alternative["title"]), "",
                      _single_line(alternative["description"]), "",
                      tr("Declared benefits: {items}").format(items="; ".join(_single_line(v) for v in alternative["benefits"])),
                      tr("Declared risks: {items}").format(items="; ".join(_single_line(v) for v in alternative["drawbacks"])), ""]
    else:
        draft += [tr("Options not documented in the dossier: to be filled in by the architect."), ""]
    draft += ["## " + tr("Sources linked to the patterns"), ""]
    for p in references:
        draft += ["- " + _single_line(p["id"]) + " — " + p["implementation"]]
        draft += ["  - " + s["url"] for s in p["sources"]]
    draft += ["", "## " + tr("Unknowns to resolve"), ""]
    draft += ["- " + _single_line(x["question"]) + " (" + _single_line(x["owner"]) + ")" for x in summary["unknowns"]]
    draft += ["", "## " + tr("Architect decision"), "", tr("PENDING — no decision recorded by IAF CI."), "",
              "## " + tr("Authority / justification / date / re-examination"), "", tr("To be filled in by an authorized human."), ""]
    (output / "ADR-DRAFT.md").write_text("\n".join(draft), encoding="utf-8", newline='\n')
    return summary


def run_repository(root, output, manifests=None):
    """Evaluate every declared dossier; a failed one must not hide other results."""
    root = Path(root).resolve()
    output = Path(output)
    if output.exists():
        fail("OUTPUT_EXISTS", "Use a new review output directory")
    output.mkdir(parents=True)
    manifests = list(manifests) if manifests is not None else _manifest_paths(root)
    if not manifests:
        fail("GIT_REVIEW_EMPTY", "No versioned manifest in reviews/*/manifest.json")
    if len(manifests) > 50:
        fail("GIT_REVIEW_LIMIT", "At most 50 dossiers per run")
    rows = []
    for path in manifests:
        path = Path(path)
        dirname = path.parent.name
        if not _ID.fullmatch(dirname):
            fail("GIT_REVIEW_PATH", "Invalid manifest directory")
        try:
            row = review_one(root, path, output / dirname)
        except (FrameworkError, OSError, ValueError) as exc:
            row = {"id": dirname, "manifest": str(path), "status": "BLOCKED",
                   "error_code": exc.code if isinstance(exc, FrameworkError) else type(exc).__name__,
                   "error": str(exc), "human_approval": "NOT_RECORDED", "platform_execution": "NOT_RUN"}
            directory = output / dirname
            directory.mkdir(parents=True, exist_ok=True)
            atomic_json(directory / "result.json", row)
            (directory / "REVIEW.md").write_text("# " + tr("Blocked review") + "\n\n" + _single_line(row["error_code"]) + ": " + _single_line(row["error"]) + "\n", encoding="utf-8", newline='\n')
        rows.append(row)
    count = sum(r["status"] == "BLOCKED" for r in rows)
    report = {"schema": "iaf-git-review-summary/0.1", "version": __version__,
              "total": len(rows), "blocked": count,
              "ready_for_human_review": len(rows) - count,
              "human_approval": "NOT_RECORDED", "platform_execution": "NOT_RUN",
              "deployment_authorized": False, "reviews": rows}
    atomic_json(output / "summary.json", report)
    md = ["# " + tr("IAF — Git-native architecture reviews"), "",
          tr("Deterministic results, **no human approval and no platform execution**."), "",
          tr("| Dossier | CI result | Mode | Replay |"), "|---|---|---|---|"]
    md += ["| " + " | ".join(_single_line(r.get(k, "—")) for k in ("id", "status", "mode", "design_replay")) + " |" for r in rows]
    md += ["", tr("Blocked dossiers: {count}").format(count=count),
           tr("Dossiers to be reviewed by an architect: {count}").format(count=len(rows) - count), "",
           tr("Each dossier contains `result.json`, `REVIEW.md`, `ADR-DRAFT.md` if the design could be analysed, "
              "as well as the traces, evidence and verification files. The data is **synthetic**."), ""]
    (output / "REPORT.md").write_text("\n".join(md), encoding="utf-8", newline='\n')
    return report

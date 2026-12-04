[Version française](remaining-work.fr.md)

# Extensions beyond the local 1.0.0 edition

Update 1.7: `evidence-review` locally verifies PowerPoint quotations,
divergences between contextualized claims and the presence of the expected
architectural justifications. It does not, on its own, judge the relevance of solutions. The
product priorities are **conceptual validity, requirement coverage, sources,
option comparison and human governance**. Deploying flows on the
target platforms is not a completeness criterion for this framework.
See [architecture-evidence-review.md](architecture-evidence-review.md).

Update 1.6: a read-only PR path generates reports and ADRs
to be completed from synthetic manifests. Branch rules and
human validation must be enabled separately in GitHub. No
GitHub publication, remote job execution, user approval,
autonomous agent or validation of a real target is attested here.
See [git-native-ci.md](git-native-ci.md).

Update 1.3: a [sourced catalog](pattern-catalog.md) delivers 20 sheets and four pure EIP models. Still to do: integrating them into design generation, a generic composition engine and native qualification. The microservices and AI sheets are documentary.

State 1.0.0: the local application adds form-based collection, contracts
on positive/negative examples, bounded declarative mappings, versioned local
policies, decisions, version comparison and dossier export.
See studio-release.md for the precise definition of this delivery. The table
below keeps the objectives of the broader vision: it is not a promise
that all topologies and all enterprise guarantees are delivered.
The "improve daily use" item is achieved for the local path;
its field adoption and its usability for other architects remain to be measured.

Update 0.5.0: limited behavior graphs now represent
errors, declared timeouts, bounded retries, correlation, receipt and reconciliation
around a handoff. Synthetic traces illustrate the paths; they do not
qualify the systems. Still to do: multi-write topologies, fan-out,
sagas, compensation, consumer commits and runtime evidence. Automatic
extraction of a General Design and authentication of policy publication
also remain to be done. See behavior-workflow.md.

Update 0.4.0: a guide now starts from a short objective and proposes the
steps of two limited patterns, without asking for the topology. The kit's catalogs
can be consumed separately from the target profile; declared lifecycle, dates and
declared conflicts are controlled. This covers a first slice of the P0 items below,
not all needs: see guided-workflow.md and ADR-010. Still to do, in particular:
qualification of business rules, authentication of their publication,
undeclared contradictions, rich topologies and runtime evidence.

Version 0.3.0 delivers a continuous local path of structured design, review,
explicit decision and revision. It does not complete the overall vision. The criteria
below distinguish the next work items from the features already delivered.

| Priority | Remaining work | Exit criterion |
|---|---|---|
| P0 | Go from an initial need to topology options | The user does not have to provide all the steps; assumptions are exposed and confirmed |
| P0 | Enrich the integration models | Branches, errors, correlation, timeouts, retries, guarantees and transactional boundaries can be represented and evaluated |
| P0 | Link requirements to qualified evidence | Separate design justification, test, observation and covered scope; a profile declaration never becomes evidence |
| P0 | Govern the rule lifecycle | Draft, approval by owner, dates, replacement and expiry are explicit |
| P0 | Handle contradictions between policies | Incompatible obligations carrying different identifiers are flagged with explicit arbitration |
| P1 | Qualify the constraints of target platforms | Relevant capabilities, limits and patterns are sourced and taken into account in architecture decisions |
| P1 | Improve daily use | Guided collection, version comparison and decision review without technical handling of fingerprints |
| P1 | Broaden adapters for existing assets | A second format is normalized without adding a technology dependency to the core |
| P1 enterprise | Strengthen authority and collaboration | Verifiable identities, Git reviews and branch protections actually configured and tested |
| P1 enterprise | Data policy and distribution | Retention, confidentiality, backup, schema migration and supported systems are qualified |

AI assistance remains an optional extension. The deterministic path must
remain usable and no agent opinion may bypass validations or
approval authority. The choice of an LLM, a graphical interface or a
multi-platform compiler is not a prerequisite for the next P0 items.

Test counts show verified behaviors, not overall business
maturity. Next, pilot representative cases of new needs and migrations,
measure re-entered information, decision quality and time to
a usable design. No gain is announced before this measurement.


## After v1.8 — Maturity of architecture evaluation

- Broaden the corpus of anonymized dossiers evaluated by several architects;
  distinguish agreement of judgments, omissions and false positives.
- Add explicitly validated semantic relationships between requirements,
  controls, patterns and choice criteria: verified quotations do not
  replace architectural reasoning.
- Qualify applicability rules with context, source, owner,
  version and authority; do not deduce them from documentation pages.
- Link the 1.8 matrix to the Studio's revisable dossier and to approved ADRs,
  without retro-writing a decision during documentary analysis.

## After v1.9

- Evaluation by **distinct architects, identified outside the engine** on several non-trivial synthetic dossiers and on authorized enterprise dossiers: measurement of divergences, false positives and review costs.
- Controlled generalization of the applicability DSL (dates of policies, profiles and systems) without magic or implicit exceptions.
- Improved understanding of diagrams and extraction of assertions, always with human review of the semantics.
- Proof of semantic compatibility when rule and contract versions evolve; Studio interface for contextualized qualification.

## After v1.10 — Decision robustness

- The `decision_stress` module moves from documentary comparison to questioning
  decisions under explicit assumptions; mandatory criteria cannot
  be offset by negotiable criteria.
- Still to do: document the assumptions, effects and their
  criticality, and have them examined by at least two genuinely identified independent architects.
- Extend the model to **governed propagation of dependencies** between
  requirements and criteria and to recomputing **applicability conditions** if
  context facts change; the current version does not claim to do so.
- Link the options-and-scenarios report to the HLD / Detailed Design views and
  to ADR revisions with authenticated human intervention.

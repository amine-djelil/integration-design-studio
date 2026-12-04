[Version française](qualification.fr.md)

# Automated acceptance testing of the supported scope — edition 1.2

## What “full coverage” means here

The acceptance scope is defined before the verdict: 18 synthetic needs,
two patterns, two laboratory HTTP protocols, the catalogue’s contracts and mappings,
the eight delivery scenarios plus replay, local governance, revisions,
object replay, CALM projection and eight refused patterns. Each requirement in the registry
qualification/coverage-matrix.json must have PASS evidence. A missing or failed
control prevents the acceptance verdict. This coverage does not mean
“all possible software, needs, platforms and failures”.

A second, finite scope is explored exhaustively: an alphabet of 13 events,
two patterns and budgets of 1 to 5 attempts. All legal prefixes and all
illegal extensions are checked. Unknown-outcome paths must
never become success or blind re-emission. The oracle does not import the
implementation’s graph. Its assumptions are visible in evaluation/lab/behavior_oracle.py.

## Three levels of evidence

| Level | Execution | What it establishes |
|---|---|---|
| Design | IAF engine, blocked defects, policies, revisions and replay | Computable consistency of the dossiers and limits of the contract |
| Model | Independent oracle + bounded exhaustive exploration | Agreement of the simulator on this finite domain |
| Laboratory implementation | Actual HTTP, SQLite, two envelopes and clients | Effects, rejections and recovery observed in this test implementation |

The laboratory is not the execution engine of IAF integrations. It explicitly
implements the cases’ assumptions, without claiming to generate a Workato recipe
or to execute Boomi, SAP or MuleSoft. The equivalence of the two protocols concerns the
data written, not the functional equivalence of two products.

## Cases

The catalogue covers synchronous booking with transformation, asynchronous stock,
order migration, nested customer, invoice with lines, bounded payment, calendar
date, zoned timestamp, Unicode, boolean, decimal price, enum/const, bill of materials,
empty list, explicit null, pattern-constrained reference, optional attribute and cancellation.
Arrays are copied; no aggregation or business loop is invented.
Business identities are explicit in the fixtures, distinct from an event_id.

## HTTP scenarios per case and protocol

1. Nominal: comparison of the payload actually written with the expected oracle.
2. 503 error with absence of effect explicitly guaranteed by the test protocol,
   then success: two attempts, one effect.
3. Budget exhausted on errors without effect: HOLD, the case’s attempt budget respected, zero effect.
4. Commit performed then connection dropped: one POST, reconciliation, one effect.
5. 500 error with effect: reconciliation, no blind resend.
6. Commit then response lost and reconciliation read unavailable: HOLD with
   one existing effect, no second POST.
7. Permanent 400 rejection: one POST, zero effect, no retry.
8. Invalid payload: rejection before the call, zero POST and zero effect.
9. Replay of the same identity and content: two POSTs, a single effect.

Two complementary trials each send 20 concurrent requests with the same
identity, followed by conflicting content. Transactional uniqueness retains the
original effect. These results describe the laboratory’s SQLite recipient.

In asynchronous mode, the worker commits the outbox before the receipt, then rereads the data
through a new SQLite connection. This proves local persistence and reopening,
not resilience to every hardware failure nor to a distributed crash.
The laboratory does not measure a platform’s timeouts, SLA or cost.

## Contracts and oracles

The differential test applies variants of types, bounds, required fields,
additional properties, lists, enums, constants and formats to the IAF validator
and to python-jsonschema. The date-time reference dependency is mandatory for
these trials; a missing validator makes the acceptance run fail, never an implicit PASS.
The domain excludes the already published intentional divergences of the IAF
subset, such as integer 1.0 versus integer and RFC3339 case variants.
Keywords outside the subset remain refused, not considered validated.

Ten explicit faults are injected: systematic acceptance of payloads,
systematic rejection, empty mapping, altered written data, success without sending,
premature receipt and corruption of four behaviour results. All must
be detected. This control prevents a test bench that would always declare PASS.

## Revisions and governance

Each case undergoes a demonstration decision followed by a modification; the Run
changes, no current decision is inherited, both Runs are exported,
reimported and replayed. These are fictitious-authority fixtures, not 18 business approvals.
The policy scenarios check draft, approved declaration, expiry,
other organisation, unknown organisation and declared conflict. No SSO or real
enterprise rights are assumed. Unit tests remain complementary.

## Run the acceptance tests

```bash
python -m pip install '.[qualification]'
python tools/qualify.py --output ../recette-iaf
python tools/seed_cases.py --output ../exemples-iaf
python -m iaf app --root ../exemples-iaf --demo --open
```

The output directory must be new. Do not run with python -O.
The gallery contains only editable synthetic dossiers, without decisions.
The release includes the results already executed. The Explorer-les-cas launchers
automatically create a gallery of 18 dossiers in IAF-exemples-1.2 in the
user’s home folder, with the local OS authority of this workstation; they do not reuse
the account of the test machine. Decisions are initially empty.
An existing incomplete directory is never overwritten: choose a new name
with the seed_cases command if the first preparation is interrupted.

## What the owner validates

The RECETTE_A_VALIDER.md form concerns acceptance of this software scope.
It allows the results, coverage and exclusions to be examined without redoing
the tests by hand. Validating a real dossier then consists of confirming
the facts and arbitrations of the real need, with the evidence relevant to the
chosen target. A laboratory result does not sign off these decisions.

This acceptance testing measures the software, not the quality of its architecture analysis.
That quality is measured only by independent external architects, following the
[expert review protocol](expert-review-protocol.md#part-2--blind-review-of-the-architecture-benchmark);
no such review has been received yet.

Line and branch coverage is measured and delivered separately. An executed
line does not prove a correct assertion; a complete requirements matrix does not
prove that all branches of the program or all needs have been tested.
Both measures remain displayed with their real denominator.

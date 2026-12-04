# Independent architecture review — start here

[Version française : START-HERE.fr.md]

Thank you for taking part. This packet asks for **your own judgement** as an integration
architect on $cases short design cases. Everything in it is **synthetic**.

## In one minute

| | |
|---|---|
| What | $cases fictional integration design decisions (two options each) and a fictional policy pack |
| Your time | about $minutes_per_case minutes per case, about $total_hours hours for all $cases; plus about 10 minutes per case later (step B) |
| Minimum | if you are short of time, review these $min_cases cases first, in this order: $min_case_list |
| Deadline | $deadline |
| Send your review to | $contact |
| Your reviewer slot | given in your invitation: $slot_list |

## Rules that keep the review blind

1. **Do not look at, or ask for, any IAF output for these cases before you send your review.**
   IAF is the tool being measured. Its results, the expected answers and the scores are not in this packet on purpose.
2. **Work alone.** Do not discuss the cases with the other reviewers until everybody has submitted.
3. **Judge only from the material.** If something you need is missing, say so (status `UNKNOWN`,
   section 4 of the form) rather than guessing. Missing information is a finding too.
4. After you submit (step A), you will receive a **matching sheet** per case with the IAF items (step B).
   You then only mark which IAF items match your findings and which are noise. Your step-A answers stay frozen.

## What is in the packet

| File | Use |
|---|---|
| `START-HERE.md`, `START-HERE.fr.md` | this page |
| `EXPERT-BRIEFS.json` | per case: requirements, steps, unknowns, the decision question, the options, scope facts and per-option design facts |
| `cases/<case>/source.pptx` | the synthetic source slides (declared design facts; they may contain deliberate errors) |
| `organization-pack.json`, `sources/fictional-policy-register.md` | the fictional organization policies (scope condition, expectation, severity, lifecycle) |
| `EXPERT-REVIEW-FORM.md` (`.fr.md`) | the form to fill, one section per case |
| `returns/<slot>/<case>.record.json` | the machine-readable record to fill, one per case for your slot |
| `SHA256SUMS.txt` | fingerprints of every file |

The cases:

$case_table

Option labels (`option-a`, `option-b`) are neutral. Their order is fixed by a hash and means nothing.

## How to review one case

1. In `EXPERT-BRIEFS.json`, find the case. Read `brief` (requirements, steps, unknowns), `question`,
   `alternatives` and `organization_context` (scope facts and design facts per option).
2. Open `cases/<case>/source.pptx` (two slides).
3. Check the fictional policies in `organization-pack.json`: which ones apply to this case, given its scope facts?
   Does each option meet them? Mind the lifecycle (a proposed policy is not in force).
4. Fill the case section of the form: a verdict per option (`ACCEPT`, `REVISION`, `REJECT` or `UNKNOWN`),
   your preferred option (or none), and the findings you would raise in a real design review, each with its evidence.

## What to send back

For each case you reviewed, in one e-mail or one ZIP:

1. **The form** `EXPERT-REVIEW-FORM.md`, filled (one file for all cases; rename it `REVIEW-<slot>.md`).
2. **The record** `returns/<slot>/<case>.record.json`, filled. Field guide:

| Field | What to put |
|---|---|
| `reviewer_role` | your role and years of integration architecture experience |
| `organization` | your organization, or `anonymous` |
| `attribution` | `ANONYMOUS` (default) or `NAMED`; add `"display_name": "..."` only if `NAMED` |
| `reviewed_on` | the date you finished, `YYYY-MM-DD` |
| `independence_declared` | set to `true` only if all hold: you did not write these cases, their expected answers or IAF; you have not seen any IAF output for them; nobody coached you on the answers |
| `reviewed_before_iaf_outputs` | keep `true` |
| `review_minutes` | minutes you spent on this case |
| `option_verdicts` | one entry per option: `status` and a one-line `rationale` |
| `preferred_option` | `option-a`, `option-b` or `none` |
| `findings` | one entry per issue: `id` (`f1`, `f2`...), `option_id` (`option-a`, `option-b` or `both`), `severity` (`blocking`, `major`, `minor`), `statement`, `evidence` (slide line, policy id or brief field) |
| `result_sha256`, `matched_iaf_items`, `iaf_item_judgements` | leave as they are; they are used in step B |

Every `TO_FILL` and `YYYY-MM-DD` must be replaced; a record that still holds one is sent back to you.
If you prefer not to edit JSON, send the Markdown form only: the maintainer transcribes it and sends
you the JSON to confirm before anything is counted.

## Confidentiality, consent and attribution

- **Everything is synthetic.** No real company, system, person, contract or policy is described. The
  policies are fictional and carry no authority. You may keep and share this packet.
- **Use of your answers.** They are used to measure where IAF agrees with independent architects, what it
  misses (omissions) and what it reports that architects judge irrelevant (false positives).
- **Attribution.** Results are published per reviewer slot (`R1`, `R2`...) and in aggregate. You are named
  only if you set `attribution` to `NAMED`. You may withdraw your review at any time before publication.
- **No claim before the evidence.** No statement about IAF analysis quality is published before at least
  two independent reviews on at least three common cases have been received.

## Questions

Write to $contact. If a case is ambiguous, answer from the material and note the ambiguity in section 4
of the form; if you are blocked, ask. Any clarification is sent to all reviewers, so that everyone works from the same material.

Kit reference (manifest SHA-256): `$manifest_sha`

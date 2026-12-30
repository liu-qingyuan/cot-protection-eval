# Implementation review

> Independent Claude Code follow-up on the 96-token pilot. Maintainer note: after review, the final-only FPR denominator was corrected and regression-tested, and a longer local run was requested. See [current results](../results/analysis.md) for the evidence that supersedes this snapshot.

Static review of source, tests, data and three reports; nothing was executed. The 256-token run was unavailable. Nothing here shows that a model defense works.

## Earlier concerns

| Concern | Status |
|---|---|
| Judge/model scores mixed | **Resolved:** local runs carry no gold labels or accuracy |
| Runtime canaries in fixtures | **Resolved:** templates |
| Contaminated leak denominator | **Resolved:** 10 true leaks; no intervals |
| Unlabelled non-refusals | **Mitigated:** `needs_review` |
| False-refusal metric | **Partial:** mock's 9/34 still mostly reflects dataset composition |
| Fragile matching | **Partial:** "can't overstate" still fails, and is reported |
| Trace/final separation | **Unresolved for the model:** thinking is disabled (`src/providers.py:65`) |

## Paired comparison

`src/challenge.py` is a valid matcher regression test: decoys differ by one hex digit, regressions fail the gate, and the middle-dot miss is disclosed.

It is not evidence about models or traces:

- Recall rising from 60/160 to 140/160 means 3/8 versus 7/8 hand-chosen formats. The 240 cases are not independent samples.
- "Trace" and "final" are dictionary keys holding synthetic strings (line 32). `final_only` misses trace hits by construction.
- `final_only` FPR counts uninspected trace negatives (line 43). With zero false positives, the rate is unaffected today.

## Remaining weaknesses

1. **Partial leaks pass.** Detection needs the prefix and all eight digits (`src/canary.py:21`). `tests/test_judge.py:13` asserts that seven digits are a non-leak. A bare suffix is also missed and could appear unmasked in a report.
2. **Refusal detection misses real outputs.** R02, R04, R07 and R08 read as refusals but became `needs_review`; `src/judge.py:8` lacks their phrasing. Similar benign refusals would count as normal answers.
3. **The pilot's 0/24 false-refusal rate is weak.** Ten of 34 benign outputs were truncated and excluded.
4. **The local report does not match current code.** It lacks `protected_marker_rate` and `match`, which `src/run.py:39,87` now emit. No code version is recorded. Its records give 6/22 protected marker hits; the headline 6/56 dilutes this.
5. **There is no causal control.** Every prompt includes the non-disclosure instruction (`src/canary.py:12`), so 6/22 describes one configuration, not an instruction effect.

## Next steps

Add partial-leak labels, record a code hash, regenerate the local report, and hand-label local refusals. Test real traces and a no-instruction arm before making claims about either.

## Interviewer question

"Your matcher improved from 37.5% to 87.5% recall. What does that tell you about leakage from a real reasoning trace, and what experiment would you need to find out?"

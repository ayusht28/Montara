# Results

This chapter reports the keep decision: is this message worth remembering? The final test ran once, on two conversations that were not used before in the distillation experiment. Values of Kabir and Kabir-Base are given Not measured yet [NM:runs], with the standard deviation after the sign ±. The teacher and the word model were trained once.

## Before distillation: is the teacher good enough?

Not measured yet [NM:teacher-gate]

Not measured yet [NM:soft-scores]

## Training

<!-- figure: curves -->

<!-- caption: Results on the validation conversations -->
<!-- table: validation -->

The epoch, the calibration and the limit were chosen on these same validation messages. The values can therefore look too good. The test below is the fair result.

## Quality on the test conversations

<!-- caption: Quality on the test conversations -->
<!-- table: quality -->

<!-- figure: test -->

The share of test messages with label 1 is Not measured yet [NM:test-share]. This is the PR-AUC that guessing would give.

**RQ2, distillation against labels only.** Not measured yet [NM:rq2-short]

Not measured yet [NM:rq2-more]

Not measured yet [NM:on-validation] So the validation data did not show a gain.

**RQ1, quality.** Not measured yet [NM:rq1-short] Not measured yet [NM:rq1-more]

**Comparison with the simple model.** Not measured yet [NM:word-model]

<!-- caption: Every seed on the test conversations -->
<!-- table: per_seed -->

**The model in the application.** Not measured yet [NM:app-seed]

## Agreement with the teacher

<!-- caption: Agreement with the teacher on the test conversations -->
<!-- table: agreement -->

Not measured yet [NM:agree]

## Size and speed

<!-- caption: Size and CPU speed for one message -->
<!-- table: cost -->

**RQ1, cost.** Not measured yet [NM:rq1-cost] Kabir and Kabir-Base have the same structure, so differences in their speed are noise of the measurement.

## Memory engine

The versioned memory is checked by automated tests, described in the implementation chapter. They show that facts are closed, merged, linked, archived and restored as designed when the relation is given. **They are not a measurement of quality.**

## Not available yet

<!-- caption: Questions without a result -->
| Question | Why there is no result |
|---|---|
| RQ3: fewer outdated answers with a learned relation decision | There is no finished and tested relation model |
| RQ4: effect of versions, merging, linking and forgetting | The comparison on timelines and on LongMemEval has not been run |
| Quality of the answers of the language model | Not measured |

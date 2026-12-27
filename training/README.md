# Training data and label review

Each row of [pairs.tsv](pairs.tsv) contains a topic, a correct claim and an incorrect claim, separated by tabs. These are synthetic examples authored for this pilot. Each topic has two pairs. Statement text is the only feature supplied to the model. The reader rejects exact case-insensitive duplicates and reserved topic IDs. Related concepts can still overlap across topics.

The [blind check](../results/training-review.json) used Llama 3.2 on each statement separately. The model disagreed on 25/64 statements. No labels were changed automatically. This is a consistency check with a model from the existing project. Independent human validation remains outstanding.

## Review notes for disputed pairs

Numbers refer to one-based TSV rows. The final ID digit is 0 for the correct statement and 1 for the misconception.

| Rows | Reason for retaining the labels |
| --- | --- |
| 1–3, 5–7 | Complement excludes the event. Union includes overlap. Intersection requires both events. Disjoint events of positive probability cannot satisfy the product rule for independence. |
| 9, 11–14 | Fixed stage counts multiply. Order matters for permutations and is irrelevant for committees. Complementing a subset gives a bijection between choosing and excluding the same number. |
| 16–18 | Sampling without replacement removes an item. The CDF is nondecreasing and includes an atom at the threshold. |
| 20–22 | Density integrates to one but its peak can vary. A median includes at least half the mass at or below it. The lower quartile corresponds to 25%. |
| 26, 28–30, 32 | Successes cannot exceed trials. Counting the successful trial starts at one. A positive-rate Poisson law has nonnegative integer support and independent rates add. Standard normal variance is one. |

For the next revision, include more naturally phrased explanations and ask reviewers to label shuffled statements without seeing the paired answer. Track ambiguous claims separately. Keep revisions distinct from this pilot.

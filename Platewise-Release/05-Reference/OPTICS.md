# Glare and motion recovery · paired results

Select **Egypt · Arabic** or **Iran · Farsi**. In the recognition review, expand the optical method when available to inspect the extra image used by OCR. Inspect the original crop and the visible strokes before accepting a result. A question mark leaves the position unknown. A score is not a probability of correctness.

## Same inputs, previous versus current regional readers

| Source | Full | Correct partial | Wrong | No reading |
|---|---:|---:|---:|---:|
| Egyptian native, 152 | 100 → 110 | 26 → 17 | 11 → 11 | 15 → 14 |
| Iranian native, 836 | 551 → 560 | 169 → 162 | 59 → 56 | 57 → 58 |
| Egyptian simulated glare, 152 | 0 → 0 | 0 → 104 | 5 → 2 | 147 → 46 |
| Iranian simulated glare, 168 | 0 → 0 | 107 → 110 | 12 → 9 | 49 → 49 |
| Egyptian simulated horizontal motion, 152 | 48 → 77 | 48 → 36 | 24 → 18 | 32 → 21 |
| Iranian simulated horizontal motion, 168 | 56 → 81 | 63 → 39 | 12 → 9 | 37 → 39 |
| Egyptian simulated diagonal motion, 152 | 59 → 81 | 48 → 35 | 18 → 13 | 27 → 23 |
| Iranian simulated diagonal motion, 168 | 82 → 88 | 46 → 41 | 18 → 16 | 22 → 23 |

On unmodified crops, 8 previously wrong or unreadable cases became correct full or partial readings and 5 moved the other way. The exact-match gain includes upgrades from partials. In the glare trial 109 became correct partials and two were lost. Neither version achieved a full match under the simulated glare. In both motion directions combined, 38 became usable and ten were lost. The two directions reuse the same 320 plates.

Each partial is scored against the entire reference length. Every visible character must agree and at least one must be visible. Coverage for a watchlist alert is a separate 70% check. The test counts all wrong lengths as errors. The inputs were reused for analysis and method selection, so even the native crop results are development measurements. No claim of independent field accuracy is intended. These checks measure OCR on supplied crops and exclude localization misses. See [earlier regional report](REGIONAL.md) for source links, data exclusions and the earlier full-scene benchmark.

## How the recovery changed

- The original regional networks are supplemented by one fine-tuned network per layout. Augmentations use variable-width lighting bands with clipping, noise, horizontal and diagonal smear. Only training examples update weights.
- A gradient autocorrelation search tests horizontal and both diagonal directions. Regularized Fourier inversion uses reflected padding. This supplies an extra observation of the same frame. It cannot add frame votes.
- For glare, the least saturated channel is used in bright areas with local contrast enhancement. An Egyptian layout network estimates the counts of digits and letters. High-confidence counts, supported strokes on both sides and a gap mask are required to return a partial from a detected band. The Iranian reader masks likely covered positions and checks weak predictions with small registration changes. These filters and models are correlated.
- Real clips used the previous full-video scans and the same retained frames. Four of 35 track readings changed. On manually checked Iranian track 20, one extra letter agreed with the reference, leaving four of eight positions known. That is below alert coverage. The other seven manually checked tracks were unchanged. There was no independent ground truth for the remaining changes.
- A highlighted Iranian disagreement persists at position two. The reader still proposes Persian ۳ where the dataset lists ۲. This plate remains counted as wrong. Do not replace a prediction using the answer key.

## Reproduction

Use the data and environment in REGIONAL.md. With the bundled weights installed, run the following commands from the root.

    python compare_optics.py --baseline
    python compare_optics.py
    python regional_video.py optics

The first command runs the archived regional logic and caches readings locally. The second writes optics-results.json including each transition. The third uses local clip caches if available and otherwise performs full scans. To train separate candidates, regenerate the difficult checkpoints as described in REGIONAL.md, then run the following commands. Validate and update pinned digests before deploying new weights.

    python train_optics.py eg 32
    python train_optics.py ir 18
    python train_layout.py

The archive excludes source datasets and caches. Review data and model permissions, operating-system compatibility and site acceptance before rollout.

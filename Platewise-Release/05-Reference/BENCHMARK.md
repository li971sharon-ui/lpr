# Platewise · measured results and limits

[Latest glare and motion recovery comparison](OPTICS.md)

[Arabic and Farsi recognition, on-screen keyboards and benchmark results](REGIONAL.md)

17 December 2026. No target-site footage was supplied.

## Recovery update · paired tests

The table compares the previous and current first suggestions. Data comes from OpenALPR [Europe](https://github.com/openalpr/benchmarks/tree/9790ed20d475be1e940a7e2a3f492a97c2ebed9b/endtoend/eu) and [Brazil](https://github.com/openalpr/benchmarks/tree/9790ed20d475be1e940a7e2a3f492a97c2ebed9b/endtoend/br). Localization on the native images found 108/108 and 113/114 labeled plates respectively. The following comparisons exclude the missed Brazilian plate. Each row reuses the same matched crops. Both sets informed iteration.

| Scene / condition | Exact full | Correct partial | Of those, ≥70% visible | Wrong | No reading |
|---|---:|---:|---:|---:|---:|
| EU native | 100 → 100 | 1 → 1 | 0 → 0 | 7 → 7 | 0 → 0 |
| EU 12 pixels high | 78 → 77 | 6 → 10 | 4 → 8 | 23 → 20 | 1 → 1 |
| EU dark and noisy | 81 → 81 | 12 → 17 | 7 → 9 | 13 → 9 | 2 → 1 |
| EU horizontal blur | 84 → 87 | 2 → 7 | 2 → 6 | 20 → 14 | 2 → 0 |
| EU moving mask | 17 → 75 | 59 → 29 | 44 → 24 | 31 → 4 | 1 → 0 |
| Brazil native | 112 → 111 | 0 → 1 | 0 → 1 | 1 → 1 | 0 → 0 |
| Brazil 12 pixels high | 36 → 32 | 20 → 35 | 12 → 26 | 55 → 45 | 2 → 1 |
| Brazil dark and noisy | 80 → 80 | 8 → 15 | 2 → 10 | 18 → 13 | 7 → 5 |
| Brazil horizontal blur | 99 → 101 | 1 → 5 | 0 → 4 | 13 → 7 | 0 → 0 |
| Brazil moving mask | 5 → 90 | 54 → 15 | 46 → 14 | 48 → 6 | 6 → 2 |

A correct partial has the labeled length, at least one known character and no incorrect visible character. Wrong includes a length mismatch. Coverage measures visible positions. Neither that measure nor model scores estimate a calibrated probability of identity.

The baseline runs original OCR with a corrected fallback on empty results. The update retains alternate readings and conditionally applies exposure correction, bicubic enlargement and regularized Wiener deconvolution. Neighboring blur estimates test stability. Filtered copies never count as independent frames. Tiny crops lost five exact reads overall while gaining nineteen correct partials. A partial can supersede a complete suggestion. Review alternatives before concluding a character is absent.

The moving-mask experiment hides a different 12% vertical strip in each of three copies of the same crop. It compares the earlier median and OCR vote to ECC translation alignment, median fusion and local stroke agreement. A high-scoring merged character can fill an OCR deletion with local support from two source images. A strong contradictory reading from a supporting view leaves a question mark. Equal-width regions only approximate character locations. This experiment excludes tracking, camera movement, real compression and localization under degradation. It does not establish field performance or Arabic or Persian accuracy.

### Continuous video

The [public traffic clip](https://github.com/Haider4300/Automatic-License-Plate-Recognition-YOLOv8/blob/HEAD/sample.mp4) produced 536 scanned frames, 34 tracks, 32 repeated sightings by track, 14 composites, six full suggestions and 16 partial suggestions in 53.96 seconds on the development machine. Suggestion counts were unchanged from the previous build. Tracks can fragment and there is no labeled truth for accuracy. The clip is excluded from the package. SHA-256 is 981ceee783d0b8bacb0b21df331db2bab9c66229c8dc31419f4f662e2af3e68d.

### Reproduce with the installed environment

Run from a fresh package with curl available. Use a permitted local copy of the clip for the final command.

    python fetch_benchmark.py
    python fetch_validation.py
    python compare_recovery.py
    python compare_recovery.py br
    python evaluate_clip.py /path/to/sample.mp4

## Earlier baseline evaluations

## European plate localization and OCR

[OpenALPR EU stills, pinned revision](https://github.com/openalpr/benchmarks/tree/9790ed20d475be1e940a7e2a3f492a97c2ebed9b/endtoend/eu) supplied 108 scenes and 108 labeled plates. We used greedy detection matching by descending model score, requiring intersection over union of at least 0.50, with one match per label.

| Metric | Measured |
|---|---:|
| Labeled plates located | 108/108 |
| Additional unmatched boxes | 15 of 123 detections |
| Exact full first reading on native crop | 100/108 (92.6%) |
| Exact full reading among up to three suggestions | 100/108 |

Extra boxes require review. Some could be unlabeled plates. Training overlap with externally pretrained weights is unknown. The evaluation uses the detected crop before contrast retries.

## Obstruction stress test

For each matched crop, cover a different vertical strip of width 12% at 22%, 50% and 78% across the image. All views derive from one still. There is no real motion or tracking in this test. We used these results during development so the comparison is exploratory.

| Result out of 108 | Character voting | Aligned median with glyph support |
|---|---:|---:|
| Complete and correct | 3 | 17 |
| Partial with all displayed positions correct | 15 | 59 |
| Incorrect length or at least one wrong visible character | 89 | 31 |
| Abstained | 1 | 1 |

Only one first obstructed view yielded a complete correct top reading. A correct partial can contain as little as one visible character. The matcher requires at least 70% of positions for a partial alert. These results do not measure watchlist recall or false alerts.

## Arabic glyph example matcher

[EALPR character crops](https://github.com/ahmedramadan96/EALPR/tree/668df5de5d44c6dfce4d7b57ca372b5cfb364caa) were tested in a temporary library isolated from operator examples. For each symbol we took up to five distinct source IDs at or below 1000 for training, and up to five above 1000 for evaluation. The 130 training examples covered 26 labels. One of 131 test records was empty and counted as a miss. The correct label ranked first in 121/131 (92.4%) and in the first three in 126/131 (96.2%). This small, nonrandom test covers selected isolated glyphs. It does not evaluate whole Arabic or Persian plates.

## Local workload

The Mac processed 100 re-encoded versions of the same 960 × 320 photo in 13.83 seconds. A five-minute MPEG-4 clip with 600 frames at 2 fps took 54.09 seconds. The worker scanned all frames and produced 30 tracks from 30 appearances separated by empty frames. These timings cover local processing without browser upload, human review or network overhead. No throughput claim is available for a 9,000-frame five-minute 30 fps recording. An additional test placed a plate on one frame only in a 25-frame clip, verified reviewer intervention and recovered the plate.

## Reproduction

Run each script with the project virtual environment. fetch_benchmark.py downloads the EU dataset. benchmark.py writes benchmark-results.json. benchmark-baseline.json is the archived character-only baseline. benchmark_arabic.py downloads selected labeled EALPR crops and writes benchmark-arabic.json. workload.py writes workload-results.json. Benchmark images remain under .bench and are excluded from the software package.

Before operational acceptance, measure missed vehicles, missed watchlist matches, false alerts per 1,000 nonmatching vehicles, track splits and merges, reviewer time and processing time on unseen footage by camera, language and quality. Keep near misses and low-quality cases in the evaluation. No independent verifier has been enabled.

# Platewise · Egyptian Arabic and Iranian Farsi

[Latest glare and motion recovery comparison](OPTICS.md)

Select **Egypt · Arabic** or **Iran · Farsi** when adding a job, or leave **Ask reviewer** selected and choose the layout per detection. The generic experimental readers remain available for other layouts. These results do not establish performance for other countries. Choose **Train characters** for a cropped glyph, switch keyboard layout, select a key and press **Teach**. Examples support similarity search. They do not retrain the deployed networks automatically. **Enter reading** provides a separate keyboard with an unknown key, deletion and a physical position preview.

## Recognition on real plate crops

| Layout | Unique test registrations | Full before → after | Correct partial before → after | Wrong before → after | No reading before → after |
|---|---:|---:|---:|---:|---:|
| Egyptian | 152 | 8 → 100 | 12 → 26 | 82 → 11 | 50 → 15 |
| Iranian | 836 | 11 → 551 | 207 → 169 | 426 → 59 | 192 → 57 |

A correct partial has the reference length with one or more unknowns and no wrong visible characters. Of the new correct partials, 16 Egyptian and 129 Iranian reached 70% coverage. Those are eligible readings for a position-by-position watchlist check. Alert precision and recall require labeled watchlist encounters. First-choice scores remain uncalibrated. Numbers are normalized by decimal value and letters remain distinct. Physical order runs from left to right.

The previous reader used Arabic PP-OCRv5 and image retries. The new reader averages logits from two compact convolutional networks per country. One network learned from extra motion, softness, illumination and noise variations. These models share training data and architecture, so agreement is not independent verification. The Egyptian model predicts glyphs and blank space over 32 horizontal bins below the header. The Iranian model predicts eight positions on a common single-row layout. An accepted glyph normally requires 0.80 model score. Low-confidence alternatives remain visible for review. Header placement, nonstandard spacing, missing glyphs, rare vehicle types and unusual layouts can still cause errors.

### Dataset handling

- [EALPR by Youssef, Sayed and Ali](https://github.com/ahmedramadan96/EALPR/tree/668df5de5d44c6dfce4d7b57ca372b5cfb364caa) and [their benchmark paper](https://doi.org/10.1109/ACIRS55390.2022.9845514). Sorted character boxes by horizontal center using the dataset classes. Vehicle IDs through 1500 were used for training, 1501–1750 for validation and later IDs for evaluation. There were 1,409 labeled training crops and 318 labeled test crops before filtering.
- [Hezar Persian License Plate v1](https://huggingface.co/datasets/hezarai/persian-license-plate-v1/tree/3ca8609f245f0aab2c4f1d93986ecebc6b923081). Used the published training, validation and test splits. Training used 7,911 supported labels. The original test split had 995 crops.
- The final comparison excludes pixel duplicates, registrations in training or validation and repeated test registrations. Some Egyptian images were exact duplicates across splits. The same test cases were inspected during development, including stress tests. A fresh external camera set is needed for production acceptance. The public source pages do not establish commercial deployment rights. Confirm rights to use data and derived weights before distribution or production use.

## Whole Egyptian vehicle images

On 149 single-label scenes with distinct registration strings outside training and validation, the detector found all 149 reference boxes at intersection over union ≥0.50. It returned 171 boxes, including 22 unmatched ones. Of the matched detections, 94 were read completely, 22 were correct partials, 12 were wrong and 21 had no reading. Of the partials, 18 met 70% coverage. Scoring uses the highest-scoring matching detection. Extra boxes are unverified. No comparable labeled Iranian full-scene set was used.

## Real-world video checks

| Public footage | Decoded frames | Tracks | Composites | Full suggestions | Partial suggestions |
|---|---:|---:|---:|---:|---:|
| [Iranian input](https://github.com/RezaGooner/Multi-Task-Iranian-Vehicle-Monitoring-System/blob/987d8fc673e4ed1fd218698027b3bdf2b772a4a6/input/a.mp4) | 1,531 | 23 | 10 | 4 | 6 |
| [Egyptian night footage](https://github.com/Ahmed-Khaled2/Automatic-License-Plate-Blurring-Egypt/blob/65ecfb66413344eaedd1b3b6c117cf8ddd3e73af/Videos%20Test/Original%20Video/Original%20Video.mp4) | 336 | 8 | 4 | 1 | 1 |
| [Egyptian daylight footage](https://github.com/AhmAshraf1/ACLPR/blob/74e997c9f0b48d87f6e12a0aeaa40f01fcb38032/test/test.mp4) | 84 | 4 | 3 | 1 | 1 |

All 1,951 decodable frames were processed. Independent FFprobe frame counts agreed. Two containers advertised more frames than could be decoded. Track splits, other objects and repeat vehicles are present. A manual spot check of eight selected readable tracks produced six complete agreements and two partial agreements. Selection favored legibility, some tracks repeat a vehicle, and labels were visually transcribed by the developer without an independent reviewer. These are not field accuracy rates. No source clip or per-vehicle reading is included in the release.

## Difficult conditions

The processor checks for contrast loss, small crops, clipping, softened edges and fine-scale noise. It tests suitable combinations of exposure stretching, bilateral filtering, sharpening, bicubic enlargement, Wiener motion correction and illumination normalization. Geometry correction uses visible borders or measurable padding. Large clipped bands can remove characters entirely. The Egyptian layout can vary in length, so a detected band across text suppresses a potentially shortened reading. Fixed Iranian slots can retain visible positions around the gap. Temporal fusion uses independent views to recover positions when the composite is weak. Unsupported characters stay unresolved where detected.

### Controlled stress tests

Each condition was applied separately to 152 Egyptian and 168 Iranian crops after localization. Each cell lists full / correct partial / wrong / no reading. The oblique test has extended edge padding that the algorithm can detect. It is easier to rectify than many real camera perspectives.

| Added condition | Egypt | Iran |
|---|---|---|
| Low contrast | 104 / 31 / 11 / 6 | 105 / 32 / 13 / 18 |
| Focus blur | 84 / 32 / 15 / 21 | 95 / 41 / 15 / 17 |
| Horizontal motion | 48 / 48 / 24 / 32 | 56 / 63 / 12 / 37 |
| Diagonal motion | 59 / 48 / 18 / 27 | 82 / 46 / 18 / 22 |
| Low light and noise | 97 / 31 / 16 / 8 | 95 / 38 / 17 / 18 |
| Shadow | 98 / 30 / 17 / 7 | 100 / 41 / 12 / 15 |
| Glare | 0 / 0 / 5 / 147 | 0 / 107 / 12 / 49 |
| Compression | 88 / 35 / 13 / 16 | 98 / 37 / 17 / 16 |
| Tiny | 0 / 0 / 7 / 145 | 18 / 43 / 17 / 90 |
| Oblique | 99 / 20 / 17 / 16 | 96 / 32 / 24 / 16 |

### Reproduction

Use a fresh project environment with the installed runtime models. Add PyArrow 26.0.1 for data loading. For offline training only, add PyTorch 2.15.0 and ONNX 1.23.2. Put the pinned EALPR repository archive in .bench/research/egypt.zip and the published Hezar parquet splits there as train.parquet, validation.parquet and test.parquet. Save the three source clips as iran.mp4, Ahmed-Khaled2.mp4 and AhmAshraf1.mp4 in that directory. Clip hashes are in regional-video.json.

    python regional_benchmark.py test old
    python regional_stress.py
    python regional_scenes.py
    python regional_video.py old new

Run the following only to train new candidates. Training writes to the research folder. Validate candidates before deliberately promoting weights and updating the digest list. Numerical results can vary by device.

    python train_regional.py eg 42
    python train_regional.py ir 28
    python train_regional.py eg 52 --difficult
    python train_regional.py ir 32 --difficult

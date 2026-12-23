# Recovering complete and partial license plates from difficult images

Research and proposed evaluation plan · 17 December 2026  
Arabic, Persian (Farsi), and European Latin-script plates

**Optimize for the number of correctly placed characters recovered at a controlled error rate.** A frame with six reliable characters and one gap is useful. Filling that gap with a plausible but unsupported digit can turn a useful result into a false identification.

Start with a detector that returns the plate and its four corners. Preserve a native-resolution crop, rectify a copy, and run a character detector on both the unenhanced and conditionally enhanced views. Add a sequence reader as a second opinion. For video, prioritize recovering information across frames. For still images, test conservative corrections before learned restoration.

This is a literature review and engineering proposal. No target-camera images were available for testing. European coverage here means Latin-script plates. Greek, Cyrillic and additional national character sets require their own inventories, annotations and tests.

## What the evidence supports

| Finding | Implication for this project |
|---|---|
| [MF-LPR²](https://arxiv.org/abs/2508.14797) reports 86.44% recognition on its evaluation, compared with 82.55% for the best multi-frame baseline and 14.04% for the best single-frame baseline. The study introduced 200 pairs of sequences and high-quality reference images. | Compare aligned fusion with a strong multi-frame reader. Only 3.89 percentage points separated those two results. The larger single-frame gap includes the benefit of having additional observations. |
| The [ICPR 2026 low-resolution competition](https://arxiv.org/pdf/2604.22506) gave entrants five low-resolution crops per test track. The winner achieved 82.13% exact reads on 3,000 Brazilian and Mercosur tracks. | Even with five views, nearly one in five tracks lacked a perfect read. The benchmark excludes full-scene detection and does not measure partial recovery or target-script performance. |
| [Laroca et al.](https://arxiv.org/abs/1909.01754) report 96.9% average end-to-end recognition across eight datasets with layout-aware decoding. | A useful architectural precedent. Different inputs and test protocols preclude ranking it against the low-resolution competition. |
| An [Iranian two-stage study](https://arxiv.org/abs/2201.06825) reports 98.8% accuracy for the character network on its own data. A [Saudi study](https://journals.nauss.edu.sa/JISCR/en/article/view/3687) removed blurry samples and mapped English OCR to Arabic. | Neither result establishes full-plate accuracy for degraded native Arabic or Persian inputs. Test direct glyph recognition, transliteration and complete reads separately. |

## Correction and enhancement before recognition

Use two opportunities for correction. Before localization, retain the original frame and make a lightly corrected search view if needed. Once the plate is located, apply stronger processing only to the crop. This lets the system use plate geometry, estimate local blur and preserve small marks elsewhere.

### Select processing by the observed problem

The settings below are starting points for experiments. Keep an unmodified control for every comparison.

| Problem | First attempt | Escalation and failure check |
|---|---|---|
| Dark scene, uneven shadows | On normalized luminance try gamma 0.7 or 0.85. For uneven illumination try [CLAHE](https://docs.opencv.org/4.12.0/d5/daf/tutorial_py_histogram_equalization.html) with clip limit 2 and a 4 × 2 tile grid on a wide crop. Retain color. | Compare each separately. Local contrast can amplify sensor noise or turn compression blocks into strokes. |
| Sensor noise, JPEG blocks | Use mild non-local means or a bilateral filter before contrast enhancement. | Inspect small dots and narrow gaps. Disable smoothing when it merges characters or removes distinguishing marks. |
| Skew or perspective | Estimate four corners and resample from the original once using a [perspective transform](https://docs.opencv.org/3.4.19/da/d6e/tutorial_py_geometric_transformations.html). | Use the aspect ratio of the likely layout. Compare with a padded, unwarped crop when corners are uncertain. |
| Motion streaks | Prefer a sharper frame. For a single image with a clear, consistent streak, test regularized Wiener deconvolution over a small range of estimated directions and lengths. | Compare against [LPBlur and LPDGAN](https://arxiv.org/abs/2404.13677), which use real paired blur data. Reject ringing or newly invented edges. For defocus, test a disk-shaped blur kernel separately. |
| Very few pixels per character | Crop from the original file, then compare standard bicubic enlargement against a recognizer trained on small plates. | Benchmark 2× [OCR-guided super-resolution](https://arxiv.org/abs/2305.17313). That study used synthetic degradation. Confirm any gain on real camera data, particularly on dots and digit loops. |
| Headlight glare, clipping or occlusion | Mark saturated or blocked regions locally. Read the unaffected fields. Look for another exposure or a shifted obstruction in video. | A fully clipped area contains no recorded stroke contrast. If all views lose the same information, leave that region unknown. |
| Plate cut off by the image boundary | Keep the visible portion and record which side is truncated. | Avoid stretching a fragment into a complete plate. Return a substring if absolute positions cannot be established. |

**Do not chain all filters by default.** Compare a small set of views selected for the actual defect. A sharpened edge, a plausible generative reconstruction or agreement among several filters applied to one image is weak evidence on its own. Verify candidates against visible source pixels or another frame. Keep enhancement-only candidates separate from confirmed characters until validated.

### Video recovery

1. Track one physical plate at a time. Split the track at uncertain associations, abrupt cuts or vehicle crossings.
2. Start with five nearby frames. Rank them by plate size, local sharpness, clipping and visibility. Keep complementary views even when only one side is sharp.
3. Establish a cheap baseline by reading each frame separately and combining aligned character scores. Compare with the single sharpest frame.
4. Warp each plate to a common coordinate system. Where residual motion remains, test optical flow with consistency checks as in [MF-LPR²](https://arxiv.org/abs/2508.14797). Exclude unreliable pixels before combining aligned samples with a weighted median or robust mean.
5. Read the fused crop and compare it against the individual frames. If strokes double or corners drift, rely on character-level fusion. Store the best supporting frame for each accepted symbol.

For example, two aligned observations of the same verified seven-slot plate might read `AB?12?4` and `A?C123?`. Together they support `ABC1234` if each contributing symbol meets the acceptance criterion. If two strong observations disagree at slot six, retain `ABC12?4` and report the alternatives separately.

## Part 1 — Extract the whole plate

The first stage should deliver a usable image even if no text can be read yet.

| Algorithm | When to use it | Main limitation |
|---|---|---|
| Sobel edges, morphology, contours and aspect-ratio filters | Low-cost reference for a fixed lane with predictable framing | Sensitive to glare, grilles, broken borders and unfamiliar two-row formats |
| YOLO-style box detector | Fast first benchmark trained on full scenes, including negative frames | A rectangle alone leaves perspective distortion and surrounding clutter |
| YOLO-style detector with four corner keypoints | Recommended when oblique views are common. Train on ordered corners with visibility flags. | Needs corner labels. Unseen corners must stay uncertain. |
| [WPOD-Net](https://www.ecva.net/papers/eccv_2018/papers_ECCV/html/Sergio_Silva_License_Plate_Detection_ECCV_2018_paper.php) | Established joint localization and geometric normalization baseline | Its affine model has less freedom than a four-point projective warp under strong perspective. |
| Vehicle detection followed by plate detection, or overlapping image tiles | Distant plates lost when the entire frame is resized | Vehicle misses can suppress valid plates. Tiling adds latency and duplicate candidates. |

**Suggested extraction procedure**

- Run the full-frame detector on the original and retry weak or missed cases on a corrected view or tiles. Merge duplicate detections in original coordinates. On fixed cameras, use known lane regions to reduce work.
- Recover pixels from the original with about 10% margin as a starting point. Check for clipped edges. Retain both one-row and two-row hypotheses if ambiguous.
- Validate corner ordering, convexity, area and boundary visibility. Apply a projective warp only when credible. A cropped fragment can still proceed to Part 2.
- Save the original coordinates, native crop, rectified crop, transformation, layout candidates, visibility mask and quality measurements. These allow a reviewer to trace each character back to its source.

**Measure** plate recall, false crops per frame, percentage of crops containing every visible glyph, and OCR accuracy with predicted versus manually verified crops. A detector can overlap the plate well while losing the first or last character.

## Part 2 — Recognize each letter and number

| Method | Best role | Failure to test |
|---|---|---|
| Adaptive thresholding, connected components and a small CNN classifier | Cheap reference for clean, separated glyphs | Arabic and Persian dots can become separate components. Blur can join neighbors. |
| Character detector such as YOLO or Faster R-CNN | Primary reader for partial results. Returns a location and class scores per visible glyph. [Iranian example](https://arxiv.org/abs/2201.06825) | Missed symbols can shift subsequent positions. Include all dots in each glyph annotation and retain coordinates. |
| [LPRNet](https://arxiv.org/abs/1806.10447) or CRNN with Connectionist Temporal Classification (CTC) | Lightweight whole-row reader trained on transcripts without character boxes | A deleted glyph can disappear silently. A CTC blank is an alignment mechanism, not an unknown character. |
| [PARSeq](https://arxiv.org/abs/2207.06966) fine-tuned on plate rows | Alternative sequence model for difficult crops and contextual disambiguation | Learned context can complete a likely string despite missing visual evidence. Check against visible glyphs. |

### Handle script and layout explicitly

- **Arabic** — Annotate the actual printed glyphs. Keep dots attached to the base character, including marks above and below. Separate variable identifiers from country names and decorative text. For bilingual plates, read each row independently and compare using a verified local mapping.
- **Persian** — Include Persian digits and the specific letters or symbols authorized for each target plate family. Preserve separate regional fields. Record Arabic and Persian variants such as ك / ک and ي / ی separately where the labels distinguish them.
- **European Latin** — Model the allowed letters, diacritics, separators and regional fields for each country. Exclude fixed emblems and side bands unless the required output includes them. Keep ambiguous pairs such as O/0, B/8 and I/1 as alternatives when the layout is uncertain.
- **Ordering** — Store physical coordinates and field IDs separately from logical text. Sort by row and field, then apply the field’s reading direction. Never reverse the entire mixed string. Use [Unicode bidirectional rendering](https://www.unicode.org/reports/tr9/) for display.
- **Digits** — Keep the original glyph string and a separate search key. For example, `١٢٣`, `۱۲۳` and `123` can all map to `123`. Preserve leading zeros. See [Unicode digit terminology](https://www.unicode.org/terminology/digits.html).

### Decide what can be reported

Align boxes and sequence hypotheses by row, geometry and layout. Permit missing positions and extra detections. Use format rules to rank alternatives. Never fill a fully hidden character solely because a rule permits only one answer.

| Evidence | Output | Example |
|---|---|---|
| Layout established and every required position supported | Complete read | `ABC1234` |
| Position count known and one or more symbols uncertain | Partial read with one placeholder per uncertain slot | `AB?12?4` |
| Only a fragment is visible and the missing length is unknown | Visible substring with boundary flags | `C123`, left truncated, right uncertain |
| Plate located but no reliable glyphs | Unreadable, retain crop | Glare covers the identifier |
| No reliable plate region | Detection failed | Retain frame for a retry |

For each accepted glyph, retain the raw Unicode symbol, row, field, box, candidate alternatives, calibrated confidence and supporting frame IDs. Label mapped or inferred values separately. Calibrate scores on held-out camera data after selecting enhancement variants. Choosing the highest score across many variants can inflate apparent confidence.

## Data to start with

| Source | What it contributes | Gap to check |
|---|---|---|
| [EALPR, Egypt](https://github.com/ahmedramadan96/EALPR) | Separate vehicle, plate and character collections | Verify split independence and available box labels before training. |
| [Iraqi License Plates v2](https://data.mendeley.com/datasets/krndfxptkr/2) | Four plate designs according to the authors | Catalog does not establish character-level annotations. |
| [IR-LPR, Iran](https://github.com/mut-deep/IR-LPR) | 20,967 car images with plate and character annotations, plus 27,745 plate images | Check overlap between crops and source scenes. |
| [Iranis](https://arxiv.org/abs/2101.00295) | More than 83,000 individual Farsi character images | Useful for glyph classification, insufficient for measuring detection or ordering. |
| [UC3M-LP, Spain](https://github.com/ramajoballester/UC3M-LP) | 1,975 images, 2,547 plates and 12,757 annotated characters | Spanish layouts only. |
| [EU plate crops on Zenodo](https://zenodo.org/records/3967850) | Additional European examples, primarily German | Crops cannot measure full-scene detection recall. |
| [LPBlur](https://arxiv.org/abs/2404.13677) and [LRLPR-26](https://icpr26lrlpr.github.io/) | Real blur and low-resolution sequences for restoration experiments | Validate transfer to each target camera, font and script. |

Check access, licensing and allowed use for each dataset and any pretrained weights. The linked records were reviewed for scope. Files and labels were not independently audited.

## How to prove enhancement helps

1. **Build a real test set.** Sample day, night, glare, blur, compression, oblique views, partial crops and empty scenes. Group by vehicle and track before splitting. Reserve unseen cameras where possible. Record original character height in pixels before resizing.
2. **Label truth and visibility separately.** Obtain the actual string from an independent clear image of the same vehicle where possible. Mark each slot visible, ambiguous, hidden or outside the frame. Keep unresolved positions out of scored ground truth and report their count. Include fragments with uncertain length.
3. **Run paired comparisons.** Use identical source cases for every variant. First compare raw versus lightly corrected detection. Then hold crop coordinates fixed while testing rectification, denoising, contrast, deblurring and super-resolution individually. For video compare best frame, per-frame voting and aligned fusion. Finally rerun the winning combination end to end.
4. **Train for realistic defects.** Apply motion blur before downsampling, add sensor noise and compression, and simulate localized glare or occlusion. Retain clean controls. Train with missing-symbol labels or visibility masks so the model can abstain. Avoid horizontal flips that mirror glyphs.
5. **Choose an operating point.** On validation data, maximize recovered positions at a chosen precision, for example 99% as a trial target. Freeze thresholds before the final test. Report results by script, layout, degradation and native size, with uncertainty intervals grouped by vehicle.

| Metric | Calculation |
|---|---|
| Complete recovery | Correct full strings divided by all ground-truth plates with known complete strings, including detection failures |
| Accepted-character precision | Correct symbols in correct positions divided by all reported symbols with verifiable truth |
| Character recovery | Correctly reported positions divided by all known positions, counting abstentions and misses in the denominator |
| Useful partial recovery | Incomplete reads with at least k correctly placed symbols and zero wrong symbols divided by all eligible plates. Report a curve for k = 1, 2, 3, … |
| Fragment accuracy | For unknown offsets, score the visible transcript separately using edit distance and boundary flags. Do not assign invented slot numbers. |
| Harm from enhancement | Count originally correct symbols changed to wrong ones, alongside uncertain or wrong symbols recovered correctly |
| Operational cost | Median and 95th-percentile latency per image or track, plus review rate |

**Decision rule.** Keep an enhancement only if it increases full reads or useful partial recovery at the same accepted-character precision on held-out real images. Inspect regressions in each script. A visually cleaner plate can still be a worse OCR input.

**First build to test.** Use a box-plus-corners detector, OpenCV rectification, raw and mild contrast variants, and a character detector with explicit unknown positions. Add multi-frame score fusion whenever video is available. Next test a row-level sequence reader. Invest in learned deblurring or super-resolution where the remaining errors and paired tests justify it.

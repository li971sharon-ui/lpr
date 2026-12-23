# Platewise 2.2.1 · Detection and recognition review

[All 41 original misses](Misses.html) · [Original annotations and OCR](Review.csv) · [Simulated conditions](Stress.csv) · [All 190 images](All-images.csv)

![Original and recovered views](Before-after.png)

## Detection

I reran both versions against the same [Norod78 images and annotations](https://huggingface.co/datasets/Norod78/il-license-plates). I retained the original 50 images with multiple annotations, even when review found just one plate. I matched each prediction in detector order to the highest-overlap unused reference box at intersection over union of at least 0.50. The raw labels and threshold are unchanged.

| Sample | 2.2.0 | 2.2.1 |
|---|---:|---:|
| 50 images, 124 boxes | 83 (66.9%) | 86 (69.4%) |
| Predictions without a matched box in those images | 10 | 9 |
| Other 140 images, 140 boxes | 139 | 139 |
| All 190 images, 264 boxes | 222 (84.1%) | 225 (85.2%) |
| Predictions without a matched box across all images | 38 | 37 |

Some unmatched predictions show vehicles missing from the annotations. This count cannot establish a false alarm rate. The timed enhancement and detection calls for the 50 images totaled 12.6 seconds before and 14.2 seconds after on this Mac. Concurrent work and caching affect these single runs. Timing excludes image loading and recognition.

## Why 41 annotations went unmatched

- 26 covered plates already detected. Image 063 has 11 annotations but ten visible plates. One plate has two boxes. My earlier description of that collage as 11 plates was incorrect.
- 11 covered frame details, including phone numbers, advertising and a tiny ambiguous strip. These regions are excluded from the manual registration reference.
- Image 149 had two panels with the same number. One box previously covered both. Independent border contours and local verification now yield two crops. Two new matches replaced one old match.
- Image 135 had a tight but readable crop below the overlap threshold. The wider crop now qualifies. A separate distant plate was recovered by local detection but remains unreadable.

The 38 remaining unmatched references are 27 overlapping duplicates and 11 secondary details under my review. I retained one reference per physical plate appearance, including repeated appearances in separate collage cells. That leaves 86 locations. One-to-one matching against those selected boxes gave 83 before and 86 after. This secondary analysis is sensitive to label choices. It does not demonstrate perfect recall on new images.

## Recognition

The dataset supplies boxes. I transcribed 77 registration appearances and marked nine as uncertain. These are provisional manual references, without independent verification. I used automatic layout and Latin OCR, matched the chosen reference box at the same threshold and required an exact first reading. Missing crops, partials and incorrect characters fail. One Hebrew registration remains wrong. The nine uncertain examples are excluded from OCR scoring, including a high-scoring but ambiguous reading in image 081. CSV reference values should be opened as text to preserve leading zeros. An underscore denotes no eligible result.

| Condition | 2.2.0 | 2.2.1 |
|---|---:|---:|
| Original images, detection plus exact reading | 72/77 (93.5%) | 76/77 (98.7%) |
| Same 74 locations matched by both, original | 72/74 | 73/74 |
| Same 74, horizontal motion blur | 49/74 (66.2%) | 59/74 (79.7%) |
| Same 74, Gaussian blur and reduced contrast | 65/74 (87.8%) | 68/74 (91.9%) |

Three of the four additional exact results on originals come from box eligibility. The earlier combined crop on image 149 already read the number once. Only one previously partial reading became exact on the common originals. These are development results on inspected examples. They do not establish accuracy for new cameras, languages or video.

I degraded each version's detected crop after localization. Horizontal blur uses a uniform line of length k, the integer part of 5.5% of reference width with the low bit set, at least three pixels. The second test uses Gaussian sigma max(0.65, 0.22k), then scales intensity by 0.42 and adds 72. These tests assess recognition under simulated damage. They do not measure detection after degradation. Two incorrect complete outputs remained in the motion test. Review the source before acting on restored readings.

## Changes

A narrow margin preserves context on small wide detections. Yellow connected components propose up to five local zooms in scenes with multiple detector responses. A local detector must score at least 0.85 and satisfy position and size checks. Overlap suppression prevents repeat results. Two framed panels require independent contour and detector evidence. These paths do not add registrations from frame text.

A complete original reading at or above 0.80 skips the extra retries. For weak wide Latin crops, two directional inverse-filter strengths must agree. A second path stretches luminance between the second and 98th percentiles and tests two sharpening strengths. Both readings must agree, have at least five resolved characters and score at least 0.80. Conflicting strong slots of equal-length reads block promotion. The lower score is displayed. The restored result is flagged for review before default alerts. Model scores are uncalibrated and the two views share one source.

83 automated tests passed. The Windows installer contents, per-user execution flags and versions were checked off-platform. Native Windows installation remains untested. The updated packages cover Windows and per-user Linux. Managed Linux and OpenShift remain unchanged.

# Adaptive recovery results

The first country-specific pass reads the original. A complete score of at least 0.90 can skip extra recognition when clipping and layout checks allow it. Acquisition, detection and tracking still run. Scores are model outputs, not calibrated probabilities. In one Iranian example a 97.58% score gave 93ب46220 where the label was 92ب46220. The early exit retained that error.

Difficult crops can receive directional Wiener deconvolution, illumination correction, perspective correction using border lines and limited sharpening. Egypt uses a learned layout check. Iran uses eight physical slots with a 0.98 support threshold for filling gaps. Multiple transformations of one crop share defects. Agreement alone cannot verify a plate.

For uncertain tracks, the application aligns frames with ECC and checks subpixel diversity before 2× iterative reconstruction. A complementary reading stays review-only and cannot trigger an automatic match. In a manually checked Iranian track, five frames produced 62م3?599 alongside 6?م34599. Four observations supported position two and two disagreed. The review candidate was 62م34599. There is no measured fleet-level gain from this reconstruction yet.

## Paired crop comparison

| Set | Full before | Full after | Correct partial after | Wrong after | No reading after |
|---|---:|---:|---:|---:|---:|
| Egypt, 152 | 110 | 112 | 15 | 11 | 14 |
| Iran, 836 | 560 | 571 | 152 | 55 | 58 |

560 of 988 crops skipped additional OCR. Twelve correct partials and one erroneous reading became complete. Correct full or partial readings rose from 849 to 850. A correct partial here has no wrong visible characters. The 70% threshold applies separately to watchlist alerts.

On 320 artificially degraded crops per condition, horizontal motion improved from 158 to 169 complete plates and diagonal motion from 169 to 173. Simulated glare still produced zero complete plates and 214 correct partials. Three Iranian fragments gained characters. Clipped pixels may have lost all usable detail.

These are development measurements on reused crops. They exclude missed detections. Validate independently on unseen company traffic, including vehicles with no alert, before assigning operating thresholds. Use the source datasets described in REGIONAL.md on an authorized research host. Run compare_optics.py --baseline, compare_optics.py and compare_intensive.py in sequence. See intensive-results.json for all transitions.

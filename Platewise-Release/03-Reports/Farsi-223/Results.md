# Farsi plate recovery · Platewise 2.2.3

[Review the 1,000 crops](Review.html) · [Image scores](Plates.csv) · [Video tracks](Videos.csv) · [Previous group and additional photos](Other-photos.csv)

## Same images, same scoring

The earlier 70.6% measured 24 exact readings out of 34 manually transcribed plates. On those same 34 plates, the update recovered one more registration, reaching 25/34 (73.5%). I kept the old reference strings unchanged. Of the eight original wrong readings, six involved a ۲/۳ disagreement, one involved the accessibility symbol and one combined uncertain digits with a letter error. Several disputed digits look more like the model output on enlargement. All three classifiers can also share a mistake. An independent fluent reviewer should adjudicate them.

I downloaded [Shenasa ICLP Part 1](https://github.com/shenasa-ai/iranian-car-license-plate/tree/ddb23186b947525d6780a53944210b05522b8440). Each original filename includes a registration. I used its digits and mapped the letter codes to the physical plate characters. The codes in alphabetical order A B C D H J K L M N S T V X Y Z correspond to ا ب س د ه ج ط ل م ن ص ت و ق ی ع in that order. The gallery uses isolated symbols in physical left-to-right order and Latin numerals. Question marks indicate unknowns. Filename labels were kept even when questionable.

After excluding repeated digit strings and exact duplicate files, and screening against previous Hezar labels and earlier field work, 2,961 of 3,000 crops remained. The split used a fixed shuffle with seed 33459. I used 1,500 for training, 461 for selecting settings and 1,000 for comparison. Perceptual hash screening against 12,069 training or earlier crops gave a minimum distance of 16 bits out of 143. Similar plates can be close, and hashing cannot establish complete independence. The dataset is concentrated on registrations starting with 11 through 32. It is not representative of all Iranian traffic.

| Version | Exact | Correct partial | Wrong | Blank | Direct ۲/۳ swaps |
|---|---:|---:|---:|---:|---:|
| 2.2.2 | 762 | 153 | 74 | 11 | 18 |
| First evaluation on reserved images | 846 | 68 | 76 | 10 | 18 |
| 2.2.3 after tightening checks | 835 | 81 | 73 | 11 | 17 |

Only the first comparison was blind. I adjusted the rules after reviewing the initial errors, so the final row is a repeat evaluation. A partial counts only when every reported position agrees with the reference and the length matches. An incorrect visible character makes the whole result wrong. The first suggestion alone is scored. No artificial degradation was added to the evaluation images.

![Before and after](Comparison.png)

## Where recovery improved

73 partial readings became exact and one wrong plate became exact. One correct plate became partial. The other 73 wrong plates stayed wrong. For the 164 crops below 180 pixels wide, exact readings rose from 125 to 138. Of 911 plates containing ۲ or ۳, exact readings rose from 692 to 759.

| Reference positions | Before | After |
|---|---:|---:|
| Correct ۲ | 1,148 of 1,255 | 1,175 of 1,255 |
| Correct ۳ | 663 of 711 | 670 of 711 |
| ۲ misread as ۳ | 14 | 13 |
| ۳ misread as ۲ | 4 | 4 |
| Unresolved ۲ or ۳, including blanks | 125 | 92 |

The gain comes mainly from reading previously unresolved positions. Direct swaps remain a problem. The gallery opens on the 17 plates with at least one direct swap in either run. Two positions were swapped on one plate. The new version still has 17 swaps across 16 plates.

For 112 additional [Iranian vehicle photographs](https://github.com/YavaTuts/persian-ALPR), I compared the largest detected crop. Both versions produced the same 104 complete suggestions, seven partials and one blank. These unlabeled photos are a stability check only. The 1,000-crop evaluation measures recognition, not detection recall.

## What changed

The original reader stays in place. For weak Persian readings and uncertain ۲/۳ positions, a fine-tuned eight-position CNN checks the normalized plate with five one-pixel alignment settings. A separate convolutional classifier examines seven 40-by-30-pixel windows at three horizontal offsets and assigns each to ۲, ۳ or other. This focuses on the upper strokes that blur, compression or glare can merge. Both models use the earlier [Hezar training data](https://huggingface.co/datasets/hezarai/persian-license-plate-v1) and the ICLP training split. Strong existing digits are protected from direct replacement. Disagreements can remain unresolved. Freshly changed readings go to review before default alerts. The scores are model outputs and are not calibrated probabilities.

## Video

![Five intact observations and the clipped view](Video.png)

I decoded every frame and compared both recognizers on the same cached track observations. The revised video rule was developed on these clips. An edge-truncated observation can shift a whole string. Three or more distinct, intact frames with the same complete reading and scores of at least 0.80 can restore a partial if no other intact original reading contradicts it. Restored guesses cannot count as independent original votes. The result requires review.

| Clip | Frames | Complete suggestions | Partial suggestions | Blank tracks |
|---|---:|---:|---:|---:|
| [Street traffic](https://github.com/Parsa-SadeghiAsl/Iranian-LPR-Streamlit-App/blob/ea7657c58ef13331bf1489d38e0d548929de8e0b/videos/test.mp4) | 3,500 | 12 → 13 | 1 → 0 | 11 → 11 |
| [Parking footage with existing overlays](https://github.com/HoseinNasiriShahraki/Persian-License-Plate-Recognition/blob/98b5a91b0f419b8e64f49cd28aae8d0b1510027f/data/output_Recog.mp4) | 600 | 2 → 2 | 10 → 10 | 8 → 8 |

The five matching observations in the example came from frames 542, 548, 551, 553 and 555. The clipped view came from frame 556. No independent vehicle roster or complete video references were available. Overlays in the second clip may affect recognition. The track counts cannot establish accuracy.

## Release checks

91 automated tests passed. The offline gallery, versions, package hashes and Windows payloads were checked on the development Mac. Native Windows installation and on-site validation remain outstanding. The workstation build includes two newly trained ONNX models. Commercial use and redistribution permissions for the training data have not been established. Keep this release in evaluation pending that review. Managed Linux and OpenShift were not rebuilt.

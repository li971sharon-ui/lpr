# Egyptian Arabic and Iranian Farsi · Platewise 2.2.2

[Review the original crops and selected views](Review.html) · [All scored images](Images.csv) · [Every video track](Video.csv)

![Original and processed evidence](Comparison.png)

## Results on the final 101 examples

The recognition logic was fixed before scoring this last group. These are real public images with varying visibility. No simulated blur, glare or noise was added.

| Input | Exact before → after | Correct partial before → after | Wrong before → after | Blank before → after |
|---|---:|---:|---:|---:|
| 62 Egyptian plate crops | 51 → 58 | 7 → 2 | 1 → 1 | 3 → 1 |
| 5 Egyptian vehicle photos | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 |
| 34 Iranian vehicle photos | 23 → 24 | 3 → 2 | 8 → 8 | 0 → 0 |

The Egyptian improvement came entirely from pre-cropped images. In Farsi, one partial became exact and another gained one supported digit. Eight Iranian crops still disagreed with my manual transcription. Several differences involved Persian ۲ and ۳. The disability symbol and some Arabic letters are outside the readers' alphabets. A reviewer familiar with the scripts should check the references and disputed cases before operational use.

## Scope and sampling

I compared frozen 2.2.1 code and 2.2.2 with identical local weights, country specified, automatic layout, and native source pixels. The photo test scored the largest detected crop. Plate detection on those photos did not change. Supplied crops bypassed detection. There are no independent complete scene annotations, so these figures measure recognition of selected examples and cannot establish detection recall or false alarm rates.

I screened the new downloads against the earlier Egyptian EALPR and Persian Hezar training, validation and test registrations. I excluded known matches, obvious repeats and examples too uncertain to transcribe. I also compared 143-bit DCT perceptual hashes of scored crops against earlier regional crops. The smallest distance was 28 bits. This is a screen for duplicates and cannot exclude unknown pretraining overlap. All 249 scored files have distinct SHA-256 hashes and distinct manual reference strings. The CSV gives source URLs and hashes. It uses left-to-right physical order, Latin digits and normalized letter variants. Exact means all positions agree. A correct partial must have the correct length and no conflicting visible character. A wrong reading includes partials with conflicting positions. Labels are provisional and not externally adjudicated.

The final group used 62 of 78 [Egyptian plate photographs](https://github.com/YousifGamal/Egyptian-License-Plate-Recognition/tree/e048fbfb50e18f4f5b758b0debbf4ed82d26b3ea/Plates/Plates%20Data%20Base) after excluding repeated appearances, five readable files from [MoazHassan2022](https://github.com/MoazHassan2022/License-Plate-Recognition) and 34 of 36 further [Iranian photos](https://github.com/YavaTuts/persian-ALPR) after excluding two ambiguous references. One additional Egyptian source file was empty. I excluded a separate collection of 50 [square Egyptian crop exports](https://github.com/AchrafSaid/Egy-plate-recognition) because it contains repeats from the same source material. Automatic full-scene detection produced boxes on only 3 of those 50 exports. They remain a limitation. The held-out samples are separate images from some of the same repositories, not a camera-independent validation.

The 148 tuning cases included additional [Egyptian street photographs](https://github.com/MoeHesh123/Egyptian-License-Plate-Detection-Recognition), [Egyptian vehicle images](https://github.com/Abdalllah10Ahmed/ALPR-Egyptian-Plates) and [Iranian vehicle images](https://github.com/SamanOmidi/persian-license-plate-recognition). Across all 249 scored cases including tuning, exact matches rose from 193 to 205. The held-out results above are the better estimate.

## Real video

Both videos were new to this comparison and used during tuning. The application processed all 1,601 decoded frames under each version. I reran final recognition on cached source views from the revised tracking pass. I excluded a third movie with overlapping previous material. No independent vehicle roster or complete video labels were available.

- [Egyptian night clip](https://github.com/YousifGamal/Egyptian-License-Plate-Recognition/blob/e048fbfb50e18f4f5b758b0debbf4ed82d26b3ea/s2.mp4) covered 186 frames. Three brief blank tracks became one track with observations on all frames. The leading digit remains unconfirmed. One view suggested 7 but glare prevented reliable agreement. The picture shows the same crop before and after orientation correction.
- [Iranian roadside clip](https://github.com/MT-Void/Persian-License-Plate-Detection/blob/1218b2ff923b937db0fe78740d6e30f1a7ccea71/testvideos/example_input.mp4) covered 1,415 frames. Among 24 candidate tracks, complete suggestions rose from three to four, partials fell from seven to six and 14 stayed blank. Track 2 gained two digits. Track 9 gained a letter and one digit, with two positions still masked. Track 21 lost a previously reported digit when views disagreed. These are track outputs, not verified identities or counts of unique vehicles.

## Algorithms and safeguards

Egyptian crops use a robust line fit to the blue header boundary in HSV color space. The image is resampled relative to that boundary. The layout model constrains the digit and letter counts. A newly inferred ط stays masked when the model cannot distinguish ظ. Persian crops use Canny edges and a probabilistic Hough transform to estimate dominant slant. Seven horizontal perspective settings and three margins are checked against the eight-slot format. Incomplete prior readings with fewer than five known characters cannot be promoted by that perspective path.

Weak readings can also be checked across grayscale, individual color channels, modest crop shifts, vertical shear and sharpening. Agreement across these variants is correlated evidence from one image. High-confidence complete results skip rescue. Newly restored readings are held for review before default watchlist alerts. The main video pass checks sideways portrait footage on the first frame only when an Egyptian or Iranian reader is selected. It requires a uniquely supported orientation. Close Egyptian plates can retain two additional observations at different times.

The before and after figure uses real photos or real selected frames. Video labels show the whole track decision. A single visible frame can suggest more characters. Model scores are uncalibrated. No deployment tests were performed on native Windows or the company network.

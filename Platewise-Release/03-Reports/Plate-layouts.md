# Platewise 2.2.0 · Several plates in one photo

## How to use it

1. Upload a photograph or collage. In **Movie settings & plate layout** leave **Automatic** selected for ordinary scenes. Each detected plate in a still image gets its own crop, reading and score. The same registration can legitimately appear in more than one collage cell.
2. For a sheet of already cropped plates, the program looks for blank gutters and repeated seams. If the tiles are missed, enable **Grid of cropped plates** and enter how many plates are down and across. Use equal cells with one plate in each, up to 144. Empty low-contrast cells can be skipped. An explicit grid defines the crops and has no detection score. Leave this off for vehicle photos. Movies use tracking instead.
3. For a narrow registration split over two lines, choose **Two lines · join top then bottom**. The application reads the upper line first. It keeps physical character order within each line. Separating dots, spaces and dashes are removed from the reading. The original crop retains the markings, including dots that are part of Arabic and Persian letters. Use **Single line** to avoid an extra split.
4. For a repeated bilingual registration, choose **Two lines · Arabic above Latin**. The main reading is Latin when available. The second script appears under the same entry. Check both scripts against the source. This setting expects Arabic above Latin. It does not translate undecipherable letters. A question mark is unresolved. The extra script is for review and does not trigger an additional watchlist hit.
5. Use **Dubai · letter code and digits** for that specific layout. This and the bilingual mode override the batch language. Separate batches are recommended when forcing different layouts. The Egypt and Iran readers are designed for their own regional formats.
6. Leave **Read visible country and city names** enabled to look for known text in header, side and footer regions. Labels distinguish visible text, selected layout and reviewer input. Use **Country / city** after recognition to set, correct or clear a place. The prefix is separate from the registration. It is excluded from the watchlist number and the 70% threshold. Unknown places stay blank. Logos alone, decorative seals, and arbitrary city codes are not reliably identified.

## Implementation

The YOLO detector scans the original image and its enhanced version. For sufficiently large still scenes with detections, four overlapping tiles recover additional candidates. The system drops edge fragments and suppresses overlaps with the full image. The grid detector checks uniform gaps or periodic peaks in changes between adjacent pixels on both axes. The crop grid option bypasses whole-scene detection. Additional tile candidates, mosaic matches and bilingual suggestions require review before default desktop notification. The watchlist option for review-only desktop suggestions can override that setting.

Automatic text reading keeps a complete initial result with a model score of at least 0.80. Otherwise the two-line path looks for a horizontal gap between bands of vertical strokes, normalizes line heights and compares joined OCR with the individual line readings. This is a layout heuristic. It can fail on decorative bands, skew, tiny text or uneven lines. The bilingual path uses separate Arabic PP-OCRv5 and Latin CCT-S readings. Its four-block checks use the [Saudi layout described by the Sensors study](https://www.mdpi.com/1424-8220/23/4/2120). The location reader uses constrained text matching. The city code reader checks the digit field with two readers. Scores are model outputs and are not calibrated probabilities.

## What was measured

The following results are from local CPU runs. Samples used to develop these rules are identified below. These checks do not establish operational accuracy on your cameras.

| Detection test | Annotated plates | Matched | Missed |
|---|---:|---:|---:|
| 190 Israeli images | 264 | 222 (84.1%) | 42 |
| Subset of 50 images with multiple plates | 124 | 83 (66.9%) | 41 |
| One irregular Israeli collage in that subset | 11 | 10 | 1 |

The [Norod78 collection](https://huggingface.co/datasets/Norod78/il-license-plates) has location annotations. A prediction must overlap a remaining reference with intersection over union at least 0.50. A reference can match once. Across 190 images the previous scan returned 245 detections, 218 matched and 27 unmatched. The new scan returned 260, 222 matched and 38 unmatched. The extra tiled pass trades more unmatched proposals for four more matches. Fourteen of the 50 multi-plate images had every annotated plate located. These results do not score plate text. Some images are collages.

The [EALPR authors’ Egyptian vehicle collage](https://github.com/ahmedramadan96/EALPR/blob/668df5de5d44c6dfce4d7b57ca372b5cfb364caa/samples.jpg) has 100 small vehicle photos. The grid parser separated all 100 cells. Detection returned 39 candidate boxes in 37 cells compared with 27 whole-image boxes. There is no assertion that each box is correct.

### Registration text on grids

| Source and test | Cells | Full correct | Correct partial | Wrong | No reading |
|---|---:|---:|---:|---:|---:|
| Egypt · 5 × 5 development | 25 | 18 | 3 | 1 | 3 |
| Iran · 5 × 5 development | 25 | 18 | 4 | 2 | 1 |
| Egypt · 4 × 6 automatic check | 24 | 18 | 2 | 1 | 3 |
| Iran · 4 × 6 automatic check | 24 | 19 | 2 | 2 | 1 |

These are constructed contact sheets of real labeled plate crops from [EALPR](https://github.com/ahmedramadan96/EALPR) and [Hezar Persian plates](https://huggingface.co/datasets/hezarai/persian-license-plate-v1). The first 25 crops of each test sequence were resized to 224 × 64 and evaluated in explicit grid mode. The next 24 were resized to 200 × 62 and run without any grid dimensions. The second pair had 48 separate report entries. They test layout generalization, not an independent validation of the regional readers. A correct partial requires equal length and every known character correct after digit normalization.

### Two lines and locations

- Eight [Vietnamese test images](https://github.com/nqkhanh2002/Vietnam-License-Plate-Recoginition/tree/3cad36623e4273d1499ab135d8f521d16e1d4a8f/Detection/dataset/test) show **one** dotted registration. Automatic mode read 51A19222 in all eight before and after the change. Forced splitting produced six complete and two partial results. Prefer Automatic first.
- Four Saudi and four Dubai [Wikimedia Commons examples](https://commons.wikimedia.org/wiki/Category:License_plates_of_Dubai) were used for development, including illustrations. With their layouts selected, the eight main Latin readings matched visual inspection. Two Saudi Arabic lines had unresolved letters and the other two still require visual checking. Two Saudi and two Dubai labels came from visible text. The other two Dubai labels came from layout selection, with no automatic country label for the remaining two Saudi examples. These cases are too small and too closely tied to development for a field accuracy claim.
- [University of Kufa Iraqi License Plates v2](https://data.mendeley.com/datasets/krndfxptkr/2) supplied metadata only. File downloads were blocked. No Iraqi accuracy figures are claimed.

## Release checks

80 automated tests passed on the development Mac. An isolated Chrome session verified two-script output, a city correction and a 10-card collage report. The Windows package contents and version resources were verified off-platform. Native Windows installation, operating-system notifications and site acceptance still need on-machine testing. This update applies to the workstation packages. OpenShift remains at its previous release.

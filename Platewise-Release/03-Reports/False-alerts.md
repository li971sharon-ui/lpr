# False alarms in the workstation update

17 December 2026 • Windows, this Mac and Linux workstation builds. The OpenShift archive is unchanged.

## What the reviewer sees

Plate detection, reading text and sending a watchlist notification are separate decisions. Drawing a box does not establish that the object is a plate. Raw tracks are retained to let a reviewer recover missed plates. See [Movie settings](../04-Training/Movie-settings.md) for the controls.

A vehicle box now needs room below the whole candidate (2.5% of detected vehicle height). The old rule allowed the candidate center up to 4% below the vehicle. The candidate center must also clear the sides by 6% of vehicle width and be below the upper quarter of the vehicle. Width must cover at least 5.5% of the vehicle width. These are provisional geometry thresholds. A curb overlapping a poorly localized vehicle can still pass. Multi-frame tracks require two supporting vehicle observations in the automatic results. A human correction may override this.

## Detection checks

- Twenty deliberately selected crops around road surfaces and curbs from three phone recordings produced zero plate boxes. These were five nearby frames at each of four locations, with some nearby car bodywork. The exact reported false detection has not been localized. The sample cannot estimate a road-scene false positive rate.
- On 430 isolated German sign images, 19 images (4.42%) produced 20 plate boxes. One crop yielded an OCR proposal. None had vehicle support. The proposal therefore cannot generate a default automatic desktop alert on its own. This is a context check. It does not prove that a sign beside a vehicle will be rejected.
- The sign check used the first ten test images per class from [GTSRB](https://huggingface.co/datasets/tanganke/gtsrb), 43 classes, resized to a 400-pixel long edge. [Reproduction script](../07-Evidence/signs.py) requires the test parquet and PyArrow in a development environment.

## Watchlist ambiguity

Replaying only the unique-entry rule on the 988 native rows in [the existing crop results](../07-Evidence/Updated-matches.csv) changes eligibility as follows. These counts refer to matching entries, so a single reading can have multiple suggestions.

|Suggestion|Before|Eligible after uniqueness check|Held for review|
|---|---:|---:|---:|
|Correct entry|805|802|3|
|Unrelated entry|4|1|3|

The remaining false hit was an incorrect full reading with a 93.2% model score. A high model score alone is insufficient. These crops omit scene context and have no video evidence. The table measures one rule in isolation and does not count notifications delivered by the operating system.

## Controlled recognition stress test

Each of 211 labeled crops generated five views, using a 14-pixel height, horizontal blur, diagonal blur, localized glare and the original. The test compared consensus and progressive recovery with the earlier Latin-only progressive policy. There were no category changes on this set. Recovered partials must have the correct length and all visible characters must agree with the reference.

|Subset|Correct full|Correct partial|Wrong|No reading|
|---|---:|---:|---:|---:|
|European Latin, 11|5|5|1|0|
|Egyptian, 100|71|13|8|8|
|Persian, 100|54|27|7|12|

A separate simulation used the known registrations in each subset as its watchlist. With vehicle support assumed, the two-view evidence rule and uniqueness check allowed 101 correct suggestions and one unrelated suggestion, while holding 70 correct suggestions for review. Synthetic variants of one crop are correlated. This simulation used character scores of at least 0.8 as visible evidence, not actual independent video frames. These experimental counts cannot establish field precision or recall. Real deployment requires independent annotation of vehicles, non-plate objects, registrations and watchlist membership.

## Verification

62 automated tests passed, including the lower vehicle boundary, evidence from distinct frames, ambiguous suggestions, reappearance, exclusion, restoration and Persian repeat checks. Chrome exercised the three-job queue, movie-wide language selection, changing the partial threshold and excluding and restoring a track. Windows payload files were compared to the Mac workspace and checked for requested privileges and runtime imports. Native Windows installation and notification delivery remain untested here.

# Platewise 2.1 workstation video update

These changes apply to the refreshed Windows and Linux installers. The existing OpenShift archive remains on the earlier build. This guide supersedes the earlier workstation training and architecture descriptions for the steps below.

## Start a mission

1. Add the movies. The numbered list shows the upload order. Use ↑ beside a file to move it earlier. The worker takes the oldest eligible job. A paused job or a review can let another job run.
2. Choose **Batch language** once. Latin includes numeric registrations. Choose Egypt or Iran for those layouts. Override the batch setting on a movie row when needed. **Ask once per movie** pauses after extraction for a single choice covering the movie. Different scripts in one movie require separate runs.
3. Expand **Movie settings**. Set **Minimum readable characters for partial plates** between 1 and 15. The initial default is 4. This browser remembers the last submitted minimum for the account when storage is available. A question mark, space or separator does not count. Complete readings bypass the minimum but still need evidence that the object is a vehicle.
4. Use Automatic to process without stage approvals, or Guided to review each stage. In Guided mode, raw detections stay collapsed during extraction. After recognition, change **Partial plate minimum** and choose **Apply without rescanning** to update that movie’s list, report and watchlist suggestions.
5. Check the main readings and expand **Other detections** to inspect low evidence, possible signs and fragments below the minimum. A reviewer can correct a missed vehicle from the source. Continue to verify all suggested alerts. An alert requires at least 70% of positions and agreement with every known position. Lowering the minimum can create new suggestions. Changing the minimum cannot recall notifications already shown.

## What the worker does

Every decoded frame reaches detection. For frames over 1,920 pixels on the long edge, Platewise uses a 1,280-pixel detection view and maps coordinates back to original pixels for evidence and OCR. Small distant plates can escape detection. For a critical missed vehicle, inspect original frames separately. The tracker uses motion, size and nearby colors. With timestamps, the tracker requires closer appearance agreement after 0.18 seconds and stops direct track association after two seconds. When timestamps are missing it uses 5 and 15 frames respectively. Later grouping can link separate sightings.

The offline OpenCV Zoo NanoDet-Plus model looks for a car, motorcycle, bus or truck around the candidate. The model uses COCO classes and a 416-pixel input. Platewise checks the plate position and relative size within the vehicle and retries unsupported sightings as the vehicle approaches. A missed vehicle or a neighboring object can still cause an error. These checks can also exclude nonstandard and letter-only plates. The model and license ship with the installer.

When a Latin reading remains weak, Platewise estimates a motion direction from image gradients and tests regularized inverse filters of different lengths. Deblur suggestions stay available for inspection. Two filters on one image never count as two frames. A strong longer observation can replace clipped readings when corroborating fragments agree. Conflicting strong readings block this recovery. The best evidence crop may come from a different frame than the overview.

Matching complete registrations and compatible partial sightings can share one result within a movie. Simultaneous tracks stay separate. Grouping can still split a vehicle or join similar registrations. Inspect additional sightings before acting. Platewise waits for the full scan and grouping before presenting automatic video suggestions. Processing the same vehicle in different movies yields separate results.

## Road objects and alerts

The candidate must fit within a detected vehicle, leaving clearance below it. For multi-frame tracks the automatic main list needs support on two frames. A single clear observation may still be listed. Open **Other detections** to check uncertain objects, including real plates missed by the vehicle detector.

After video recognition choose **Not a plate** beside a stone or sign. The track remains available under **Other detections**. Use **Restore detection** to reconsider it. This applies to one track in this job. It neither retrains the model nor removes notifications already shown.

By default, a desktop alert needs a unique matching registration. Automatic video alerts also need two vehicle observations and two different source frames supporting each visible character. Strong conflicting readings hold the suggestion for review. A still image without vehicle support is held too. Reviewer-entered text can override the evidence checks. Other eligible matches remain in the watchlist review queue. To receive desktop alerts for these as well, select **Also notify me about review-only suggestions** under Watchlist. The preference applies to this browser and account. Keep the page open and allow notifications.

## Installation

The Windows installer adds a Platewise desktop shortcut. Stop the previous version, back up the data folder and run the latest full User Edition EXE to update in place. Removal preserves job data. Submit earlier movies again to apply new tracking and detection. Old job files retain their original processing history.

## Final reports

Choose **View report** on a completed job. Each grouped vehicle has one entry per movie. The report shows one original plate crop chosen by character agreement and image quality. A reviewer reading takes priority and has no assigned model score. Otherwise the combined result appears first. Up to two distinct alternatives follow. Scores describe the underlying models and do not add up to 100%. Local and Latin digit forms represent the same reading.

Expand **Supporting evidence** for the vehicle to inspect all retained views, including grouped tracks, weaker readings, shorter fragments and processing details. Print or save as PDF with evidence closed for a short report. Expand only the sections you want included. Reopen an existing completed report to see the new layout without rescanning.

## Continue one file

Select **Resume** on the file’s row to continue after pause, stop or failure. Correct a storage or permissions problem before retrying. A stopped approval reopens the same review. The local worker uses the original submission order. The other files keep their progress.

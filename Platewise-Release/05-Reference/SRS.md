# Platewise · Software requirements specification

[Arabic and Farsi recognition, on-screen keyboards and benchmark results](REGIONAL.md)

Version 3.0 · 17 December 2026 · Workstation and shared private service

## 1. Purpose

Recover full or partial license plates from difficult photographs and entire video files. Preserve source evidence, keep uncertainty visible and let the reviewer improve recognition using labeled examples. Support Latin letters, Arabic and Persian scripts and their digits. Recognition accuracy must be measured separately for each target layout.

## 2. Workflow

Add files → choose script and review mode → enhance → locate and track → combine readings → approve and export. Training is optional and separate from automatic acceptance.

| ID | Requirement | Acceptance check |
|---|---|---|
| FR01 | Accept mixed batches of images and videos. Detect formats from content and handle variable rates and unknown timing. | Open HEIC, VFR footage with an unfamiliar extension and raw H.264. Untimed frames show frame numbers. |
| FR02 | Default to guided approval after enhancement, extraction and recognition. Automatic mode bypasses all gates. Extraction-only stops after the second stage. | A stale approval cannot advance the next stage. A stopped job cannot publish a report. |
| FR03 | Preserve the original. Apply conditional exposure, denoising, contrast and sharpening. Correct perspective when borders are reliable. | Show original and adjusted views and record operations. For video approve a preview before running the settings over every frame. |
| FR04 | Decode all frames in the first video stream in presentation order. Process every decodable frame. Never assume 24 fps. | An appearance between former sample points reaches detection. Count frames through end of stream. Warn about decoding errors and incomplete coverage. |
| FR05 | Separate vehicle appearances using plate motion, size and surrounding appearance. Split doubtful matches. | Two simultaneous plates remain separate. A brief one-frame sighting is retained. Reappearance can start a new track. |
| FR06 | Select several complementary views per track based on sharpness, contrast, size, clipping and visibility. Combine supported characters across frames. | Two compatible partial readings can form a complete plate. Strong conflicts produce ? and competing readings. Never combine across tracks. |
| FR07 | Show original crops, source frame references, possible interpretations, detection scores and reading scores. | Distinguish model scores, unknown positions, unverified training suggestions and reviewer corrections. Never label similarity as probability. |
| FR08 | Train a local character matcher from reviewer-selected image regions or a labeled alphabet collection. | Import multiple image variants for a Unicode character from ZIP folders. Reject invalid input. Show the learned label on a matching crop. Support removal. |
| FR09 | Allow a reviewer to record a corrected full or partial reading without losing the original predictions. | The report retains both, with attribution. Automatic processing never creates training labels. |
| FR10 | Support add, remove, pause, resume, stop and confirmed deletion. Persist jobs locally. | Reload a paused job, resume, and verify the final count. Deleting a job removes its media. Explicitly saved training examples are managed separately. |
| FR11 | Generate a printable written report per job, grouped by vehicle appearance for videos. | Include source, coverage, crops, alternative readings, scores, partial results and review mode. Allow print or PDF. |
| FR12 | Keep independent verification disabled until paired local tests demonstrate comparable accuracy at matched coverage without increasing false accepted characters. | Publish comparison by script before enabling. |

## 3. Constraints and quality

- Bind the application to loopback. Use the authenticated private HTTPS gateway for shared access. Process files on the selected host. Escape text, reject unsafe archives and limit file size. Current limits are 512 MiB per upload and 36 megapixels per frame. Unsupported, encrypted or damaged sources may need a playable export.
- Stream video, retaining bounded evidence per vehicle appearance. Never treat different filters of the same frame as independent observations. Keep short tracks. A track represents a visible plate, not a persistent vehicle identity.
- Preserve Unicode and leading zeros. Report uncertain reading order on mixed-script plates. A partial score applies to visible characters only. Scores remain uncalibrated until validated.
- Evaluate detection recall, full-string accuracy, error-free partial recovery, accepted character precision, track mix-ups and processing time. Split validation data by vehicle and camera. Target 99% accepted-character precision as a trial threshold, not an achieved result.
- Use keyboard-accessible controls. Keep one workspace, review detail and optional training tools. Files and reports stay local. Display progress and cancellation controls during long jobs.

## 4. Delivery boundaries

The first implementation uses a pretrained YOLOv9-S box detector, OpenCV geometry, CCT-S Latin OCR and experimental PP-OCRv5 Arabic-script OCR. The local example matcher provides supervised suggestions. Fine-tuning neural networks, calibrated probabilities, learned super-resolution, persistent vehicle re-identification and an independent verifier require separate validation. The Gantt shows planning estimates, not guaranteed delivery dates.

## 5. Operations and watchlist

| ID | Requirement | Release check |
|---|---|---|
| FR13 | If no language was provided, pause even automatic processing and request a language per observed plate. Allow the reviewer to decline OCR. | No implicit Latin guess. Explicit choices survive approval. |
| FR14 | Import complete watchlist entries from pasted text, TXT, CSV, XLSX, cropped plates, vehicle photos and single-column screenshots. | Show editable preview. Do not apply image readings until reviewed and saved. |
| FR15 | Compare the primary reading or reviewer correction against the saved list. Preserve leading zeros and normalize decimal digits. Alert on exact matches and partial matches covering at least 70% of the normalized identifier with no conflicting known positions. | Seven out of ten passes. Six out of ten fails. A known contradiction fails. Show coverage separately from model score. |
| FR16 | Show a desktop notification and a persistent visible job flag. | Test delivery on each deployed OS. Browser alerts require an open authorized session and notification permissions. |
| FR17 | Keep standalone data independent. Offer a separate central instance for shared jobs, examples, and watchlists. | Verify permissions with company identities. Independent workstations have no automatic replication. |
| FR18 | Support five-minute video inputs and batches of tens to hundreds of images. Prioritize missed encounters while measuring false positives. | Run camera-specific workload and watchlist acceptance tests. Include day, night, motion, glare and partial visibility. |
| FR19 | Support Windows and Linux workstations and a private Linux server, with the Mac used for development. | Verify clean installation, restart recovery, backups, monitoring and permission boundaries on actual targets. |

## 6. Operational acceptance

Keep the release gated pending real target-camera results, the identity administrator's configuration, storage policy and deployment tests. A model match is a review cue. Do not infer certainty from character coverage. BENCHMARK.md records measured performance. DEPLOYMENT.md covers operation and installation choices.

## Company sign-in and evidence requirements

- Production access requires the authenticated gateway with single-tenant Entra, AD FS via OpenID Connect, or AD via a verified LDAPS bridge. Reject unauthorized groups. Restrict administrative actions to approved identities. See [directory acceptance tests](ACTIVE_DIRECTORY.md).
- Preserve original image evidence and distinct alternative readings. Mark ambiguous positions with a question mark. Processing variants of one frame must never count as independent observations. Record supporting frame numbers for fused readings.
- Report native detection, exact readings, correct partials, false readings and abstentions separately. Validate on labeled site footage by script and camera before setting field acceptance thresholds. See [paired results](BENCHMARK.md).

## Offline deployment and country digits

Windows x64 setup and Linux x64 installation shall use local media. Linux shall check integrity and prerequisites and support a disconnected model check. Uninstallation shall retain business data. See OFFLINE.md for profiles and site acceptance. Production with application-level AD requires the private gateway.

The watchlist shall preview Latin digit conversion using the selected country or script and preserve leading zeros in text and all letters. The reviewer can override the format. Unknown countries default to preserving input. Equivalent digit forms share one match key. Exact and partial matches use the same normalization. The app shall retain local and Latin digit displays. Alternative reconstructed strings with unresolved conflicts require review before matching. See INTENSIVE.md.

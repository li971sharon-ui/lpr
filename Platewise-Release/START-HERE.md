# Platewise offline release · v2.2.6

[Excel comparison guide](04-Training/Excel-comparison.md) | [Offline comparison tool](03-Reports/Platewise-Compare.html)

**Controlled pilot only.** Read [the safety review](03-Reports/Review.pdf) and [system requirements](03-Reports/Requirements.pdf) before installation. No GPU is required. Start with an eight-core x64 CPU, 16 GiB RAM and 50 GiB free SSD space. Measure performance on your own footage.

## Workstation update

[Review results in batches](04-Training/Batch-review.md) · Select plates, ranges or all eligible results. Clear and restore finished jobs on this browser.

[Farsi digit benchmark](03-Reports/Farsi-223/Results.md) · [Inspect ۲ and ۳](03-Reports/Farsi-223/Review.html) · Evaluation only pending source permissions review.

[Egyptian and Iranian field results](03-Reports/Field/Results.md) · [Visual review](03-Reports/Field/Review.html)

[Detection and recognition before and after](03-Reports/Recovery/Results.md) · [All 41 original misses](03-Reports/Recovery/Misses.html)

[Multiple plates, two lines, location prefixes and test results](03-Reports/Plate-layouts.md)

[Start on this Mac](09-Mac/README.md) · [Windows User Edition](01-Windows/WINDOWS-USER.md) · [Road objects and notification controls](04-Training/Movie-settings.md) · [False alarm checks](03-Reports/False-alerts.md)

## Platewise 2.2.6

Open the [interactive workflow](04-Training/Workflow.html) offline for before-and-after examples and a watchlist exercise. See the algorithm training slides in [PowerPoint](04-Training/Algorithms.pptx) or [PDF](04-Training/Algorithms.pdf). Explore [Egyptian and Iranian plate examples](04-Training/plate-recovery.html). The [algorithm guide](03-Reports/Algorithms-and-workflows.pdf) explains image recovery, regional OCR, frame fusion, scoring and human decisions. See [safety operations](03-Reports/Safety-operations.md) for local access, alerts, audit checks and retention.

Read [the workstation video update](04-Training/Movie-settings.md) for the new queue, language and partial plate controls. See the [Windows update steps](01-Windows/WINDOWS-USER.md). Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished.

## Choose one package

For your existing OpenShift namespace, start with the [HA deployment guide](08-OpenShift/README.md) and [architecture diagram](08-OpenShift/architecture.html). Transfer Platewise-OpenShift-HA-2.2.5-amd64.tar and independently verify its digest. It includes the Jenkins image archive and private GitLab project. The platform team registers Argo CD. The cluster guide covers the shared deployment. Use 08-OpenShift/SETTINGS.md for cluster sizing.

| Environment | File | Instructions |
|---|---|---|
| Windows without administrator privileges | 01-Windows/Platewise-User-Setup-v2.2.7-x64.exe | [Windows user guide](01-Windows/WINDOWS-USER.md) |
| Linux without root | 02-Linux/Platewise-Linux-User-v2.2.6-x64.tar | [Linux user guide](02-Linux/LINUX-USER.md) |
| Windows with administrator privileges | 01-Windows/Platewise-Setup-v2.2.6-x64.exe | [Machine setup](05-Reference/OFFLINE.md) |
| Managed Linux or shared Active Directory service | 02-Linux/Platewise-Linux-v2.2.5-x64.tar.gz | [Host setup](05-Reference/OFFLINE.md) and [directory integration](05-Reference/ACTIVE_DIRECTORY.md) |

Use local editions only on dedicated single-user machines. For application-level company sign-in, use the managed private HTTPS service. Independent workstations do not synchronize automatically.

These packages are unsigned. Have IT scan them, check redistribution rights, review and approve release digests via a trusted channel and sign for deployment. Verify each package before running it. Use Get-FileHash -Algorithm SHA256 on Windows or sha256sum on Linux. The adjacent checksums detect accidental corruption. Keep a trusted copy outside the transfer folder. Signing changes the digests.

## Learn and test

1. Read [Linux setup](04-Training/Linux.pdf) or [operator training](04-Training/Operator.pdf). Editable decks with speaker notes are in 04-Training.
2. Run Try sample with Guided mode and Latin. Check KX4827 against the source. Use approved test data for alert tests. Verify uncertain readings before acting.
3. Review the [benchmark](03-Reports/Benchmark.pdf) and [architecture](03-Reports/Architecture.pdf). Editable Word copies are alongside the PDFs. Earlier planning and research files in 05-Reference may describe different versions or proposed features.
4. Complete native Windows, managed Linux, company directory and representative camera tests before deployment. Agree on false-alert and missed-alert limits, notification handling and retention. Removing the software can leave job data on disk.

## Engineering files

06-Source contains the source and model archive. Building installers also requires the staged offline runtimes and toolchains. 07-Evidence contains measurements and test logs. Trial-results.csv records the earlier replay. Updated-matches.csv uses the corrected matcher with the same OCR output. Regional-results.csv includes additional stress cases. The short repeated-frame performance test in perf.py measures detection only. The five-minute end-to-end run in load.json predates the detection cache. Run the Python checks only in an isolated test workspace with the source on the Python import path.

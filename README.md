# Platewise

Platewise processes still images and videos locally. It groups repeated vehicle sightings, shows the original and enhanced crops, and presents candidate readings and model scores for human review. Supported workflows include Latin, Arabic and Persian plates, watchlist review and Excel comparison.

## Start here

- [Download the private release](https://github.com/liorongoi/LPR/releases/tag/v2.2.7) for offline installation packages, container archives, source snapshot and benchmark files.
- [Windows installation](Platewise-Release/01-Windows/WINDOWS-USER.md) and [batch review and deletion](Platewise-Release/04-Training/Batch-review.md)
- [Release index](Platewise-Release/START-HERE.md), [training](Platewise-Release/04-Training) and [reports](Platewise-Release/03-Reports)
- [Packaged OpenShift deployment instructions](Platewise-Release/08-OpenShift/README.md)

The Windows User Edition is 2.2.7. The administrator installer and Linux User Edition are 2.2.6. Managed Linux and OpenShift distribution kits are 2.2.5. Use the chart and image inventory from the same packaged kit. The development files under deploy can be ahead of a published kit.

## Run from source

Use a dedicated workstation with Python 3.12 and compatible dependencies. From the project root on macOS or Linux, run the following commands.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
mkdir -p .venv/plate-models
cp models/*.onnx models/*.yml .venv/plate-models/
.venv/bin/python server.py
```

Open http://127.0.0.1:8765 on the same workstation. The local service has no password. Keep it on loopback. For checks, run `.venv/bin/python -m unittest discover` and `node test_compare.cjs`.

## Distribution and data

Keep this repository and its release assets private. These are unsigned evaluation builds. Review model and dataset permissions before reuse or distribution. Scores are estimates. Verify suggestions against the original evidence. Personal footage, user jobs, watchlists, local training records, credentials and machine-specific environments are excluded.

Git contains the documentation and small release files. To reconstruct the offline tree, use the paths in [SHA256SUMS](Platewise-Release/SHA256SUMS) to place the large release assets under Platewise-Release. From that directory, run `shasum -a 256 -c SHA256SUMS`. The benchmark archive extracts separately at the repository root.

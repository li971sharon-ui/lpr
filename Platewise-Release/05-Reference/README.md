# Platewise

[Offline setup and uninstall](OFFLINE.md) · [Adaptive recovery](INTENSIVE.md) · [Earlier comparison](OPTICS.md)

[Arabic and Farsi recognition, on-screen keyboards and benchmark results](REGIONAL.md)

See [recovery measurements](BENCHMARK.md) and [company Active Directory setup](ACTIVE_DIRECTORY.md). The local development address uses the operating system session.

Open http://127.0.0.1:8765 after starting the app from the project directory.

    .venv/bin/python server.py

For an online source install use Python 3.12 with uv. Setup needs internet for the packages and model downloads. Video decoding uses PyAV. The format tests use an FFmpeg executable with libx264, libx265 and libvpx-vp9 encoders.

    uv venv --python 3.12 .venv
    uv pip install -r requirements.txt
    .venv/bin/python vision.py
    .venv/bin/python scripts_ocr.py
    swiftc lines.swift -o .venv/bin/plate-lines  # macOS only
    .venv/bin/python -m unittest -v

## Quick start

Try sample, then Start processing. In Guided mode open Review in Jobs. Inspect each stage and approve or stop. Automatic pauses for language selection when Ask reviewer is selected. Choose a known script to run unattended. Completed jobs have a View report link. Print it or save as PDF before deleting the job. Each local job keeps its files in .jobs until deleted. Pause and stop take effect between frames. The server is for one local user only.

Batch selection applies the same mode and script to every file. Files are detected by their contents. There is no extension filter.

## Input coverage

- Still images include JPEG, PNG, HEIC/HEIF, AVIF, WebP, TIFF, BMP, JPEG 2000, GIF, PPM, PCX, TGA, ICO, DDS, SGI, PSD and QOI. The first image is used for multi-page TIFF. Animated GIF, PNG, WebP and AVIF are processed in sequence. On macOS, sips also attempts supported camera RAW and JPEG XL files.
- Video containers include MP4, MOV, AVI, MKV, WebM, MPEG-TS/MTS, MPEG, FLV, WMV, MXF, 3GP and other formats detected by PyAV’s bundled FFmpeg. Compression support depends on that build. Tests cover H.264, HEVC, VP9, MPEG-4 and MJPEG. The importer reads the first non-cover video stream and ignores audio.
- No fixed playback rate is assumed. Every decodable frame is inspected in presentation order. Displayed times are relative to the first video frame. For untimed elementary streams or unusable timestamps the app uses frame indices and marks timing unavailable. The fallback can be slower on long or highly compressed clips.
- Decoder timeouts, encrypted footage, damaged headers and proprietary recorder formats can require a shorter or decrypted export from the original software. A filename extension alone cannot establish support. Limit 512 MiB per file and 36 megapixels per frame. Allow extra disk space for lossless previews.

## Current implementation

- Exposure correction, bilateral denoising, CLAHE and mild sharpening run conditionally. YOLOv9-S 608 scans original and adjusted frames, with tiled fallback on large misses. Geometric correction uses a visible quadrilateral contour when available. Missed plates cannot be recovered by OCR.
- CCT-S v2 global predicts A–Z and digits up to ten slots. A question mark indicates an uncertain slot. A partial score is based only on retained symbols. Full scores multiply slot probabilities including padding.
- PP-OCRv5 Arabic is an experimental single-row reader shared by Arabic and Persian. CTC beam scores are approximate. Mixed direction and Persian digits can be wrong. Check the image. These scores are uncalibrated and cannot be compared across readers. Low scores can trigger a second view using the same model.
- Video processing tracks detected plates using motion, scale and visual context. Ambiguous associations split tracks. Up to seven complementary crops per appearance are retained. At least three compatible views permit median fusion with ECC translation alignment. Otherwise the system combines aligned character evidence. Unknown positions appear as ?. Tracks can split or merge incorrectly. The system does not identify a vehicle when its plate is never detected.
- Train characters accepts labeled image crops and ZIP folders. The matcher provides suggestions on manually selected glyphs. It does not retrain the neural networks. Reviewer corrections remain visible beside original guesses.
- Watchlist supports manual entries, TXT, CSV, XLSX, vehicle photos, plate crops and screenshots. Check each image import before saving. Exact and partial matches of at least 70% require no conflicting known characters. Full-length leading zeros matter. Check source evidence before acting on a suggestion.
- For deployment choices, limitations and validation see DEPLOYMENT.md, BENCHMARK.md and SRS.md.

Models come from open-image-models, fast-plate-ocr and PaddlePaddle. Provisioning verifies SHA-256 checksums. Review model licenses before redistribution.

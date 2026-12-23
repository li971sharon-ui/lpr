# Platewise User Edition for Windows x64 · Workstation v2.2.7

Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished.

Use **Platewise-User-Setup-v2.2.7-x64.exe** for a standard Windows account. The Platewise-Setup-v2.2.6-x64.exe is the machine-wide administrator build. Choose one. Both editions use the same user data and local port.

## Access error before the welcome screen

Keep the existing installation. If company policy permits, copy the approved EXE from the USB drive or network share to an approved local folder and verify the file before opening it. Use the [read-only access check](Check-access.txt) on the affected Windows computer. If Windows blocks the EXE, supply the exact message, time and SHA-256 to IT. A new build changes the file hash. The package is unsigned. Do not disable Windows security controls.

The latest setup distinguishes an existing application folder from a Windows folder creation error. A blocked desktop or Start menu shortcut now produces a warning and leaves the installed app in place. Open `%LOCALAPPDATA%\Programs\PlatewiseUser\Launch.cmd` if shortcuts were unavailable. These changes only operate after Windows starts setup.

## Update the User Edition

1. Close the failed setup. Stop Platewise with Ctrl+C in its console, close diagnostics and back up `%LOCALAPPDATA%\Platewise`. Leave the previous program folder in place.
2. Run the approved new **Platewise-User-Setup-v2.2.7-x64.exe** as the same Windows user. Choose **Yes** when prompted to update. If setup finds an incomplete folder, confirm only if you recognize the displayed PlatewiseUser location. Setup preserves the previous program folder.
3. Setup tests a fresh copy in a separate directory before switching versions. The old program files stay in the displayed `%LOCALAPPDATA%\Programs\PWOld...` folder. Keep that backup until the new version has been verified. Do not run files from the backup. Each upgrade needs space for another copy.
4. Start **Platewise User** from the desktop or Start menu. Verify that earlier jobs are visible. Reopen completed reports to use the new layout. Submit older movies again only if you want new detection and tracking.
5. If a folder operation still fails, record the step and Windows error number. If restoration fails, preserve all folders and ask IT to recover the displayed backup before another attempt.

The old message “Cannot create the application folder” could mean the program directory already existed. It did not establish a permissions problem. The new setup handles that case directly. No administrator privileges are requested.

## Install offline

1. Use Windows 10 or 11 x64 with a desktop browser and at least 1 GiB free on the profile drive plus space for jobs. The computer must allow approved applications and command scripts in your user profile. The EXE is unsigned. Follow IT's software approval process if execution is restricted.
2. Compare the following PowerShell result with the separately trusted checksum before running the file.

       Get-FileHash .\Platewise-User-Setup-v2.2.7-x64.exe -Algorithm SHA256

3. Close any running Platewise session. Double-click the EXE as your usual Windows user. Setup targets %LOCALAPPDATA%\Programs\PlatewiseUser. It ships private copies of Python 3.12, Visual C++ libraries, video decoders and recognition models. It uses the current user's Start menu and registry. No system runtime installation, Docker, Python download or internet access is required.
4. Setup checks OS, CPU architecture, free space, profile access, file hashes, loopback port 8765, library loading and model inference on the sample. Check the detailed installer messages on failure. If Python started, see %LOCALAPPDATA%\Platewise\setup-check.log for the last diagnostic. A port error can mean another Platewise session is still running.
5. Open **Platewise User** in Start. Keep its console open. If your browser does not open automatically, visit http://127.0.0.1:8765 on this computer. Press Ctrl+C to stop. To repeat diagnostics, stop the application first and open **Platewise Check**.

## Uninstall or update

Stop the app and close diagnostics. In Windows Settings open Apps, find **Platewise User Edition (x64)** and select Uninstall. Alternatively open %LOCALAPPDATA%\Programs\PlatewiseUser\Uninstall.exe. Setup and uninstall accept /S for silent operation. Back up data before updating. Silent setup updates recognized installations and stops if a folder is unrecognized.

Removal preserves %LOCALAPPDATA%\Platewise including jobs, watchlist, character training data and the last check log. It removes the application's own files, shortcuts and uninstall registration. The original downloaded installer remains wherever you saved it.

## Site acceptance

This edition is for a single-user workstation. Use a dedicated OS profile and lock the workstation when unattended. Use the private authenticated service if company policy requires application-level Active Directory sign-in.

The installer and uninstaller manifests both request asInvoker. File verification and binary dependency inspection were performed outside Windows. Before rollout, test as a standard user on a company-approved Windows machine with internet disconnected. Verify the sample reads KX4827, process a video, save a test watchlist, restart, uninstall and reinstall. Confirm the list persists. Test desktop notifications with the browser open and permission granted. Keep site credentials and media inside your network.

## Resume one movie or image

Choose **Resume** on a paused, stopped or failed file. It keeps its original position in the queue. If the problem was storage or access, correct it first. A missing input must be uploaded again. A stopped review returns to its approval screen. A video may need to decode earlier frames to return to its last saved position.

The workstation processes one file at a time. If all waiting files stay queued with no running item for ten seconds, Resume appears to wake the processor. This preserves upload order. A slow running stage is never duplicated. If the queue appears stuck, keep the console open and inspect `%LOCALAPPDATA%\Platewise\queue.log`. The log records stage starts, recoveries and error categories without plate numbers or media names.

## AppData folders

- Keep `%LOCALAPPDATA%\Platewise`. It contains saved jobs, watchlists and training data.
- Keep `%LOCALAPPDATA%\Programs\PlatewiseUser`. This is the current application.
- `PWOld...` under Programs can be a backup from setup. `PWNew...` can be a pending or incomplete installation. Do not remove unknown folders. Close the application and open **Platewise Check** in Start to list recognized folders. This does not delete anything.

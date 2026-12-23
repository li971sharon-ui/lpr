# Platewise offline deployment · x86-64 · v2.2.6

Transfer only the approved release files. Verify SHA-256 against a separately trusted copy of SHA256SUMS before executing anything. The builds are unsigned. Review software and model redistribution rights, scan the packages and sign through the company release process. No secrets or operating data are included. Keep DNS, certificates, AD credentials, validation footage and test results inside the site.

## Windows workstation

Compare Get-FileHash .\Platewise-Setup-v2.2.6-x64.exe -Algorithm SHA256 with the release record. Close any prior Platewise console. Run the EXE as administrator. It includes embedded Python 3.12, Visual C++ x64 runtime setup, all application libraries and models. Setup loads the models and checks a sample plate. Reboot if required. Open Platewise in Start as the reviewer and keep the console open. Stop with Ctrl+C. Use Windows Installed apps → Platewise Offline → Uninstall. Silent deployment uses /S on setup or the installed Uninstall.exe. Check the exit code and installer details.

Jobs, watchlist and training examples remain in %LOCALAPPDATA%\Platewise. The shared Visual C++ runtime stays installed. Use an existing browser. Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished. Reserve it for isolated single-user operation. For mandatory application-level AD login, use the private Linux service from the Windows browser and leave the local service stopped.

## Linux

Use a trusted directory with executable permissions. Verify the outer tarball before extraction. Extract with tar -xzf Platewise-Linux-v2.2.5-x64.tar.gz and enter Platewise-Linux. The kit includes app and AD images, Compose and optional Docker Engine. Use Bash, GNU core utilities, gzip and tar. Use standard rootful Linux Docker on the local socket or a systemd host with cgroups, iptables and Docker-compatible kernel features. The bundled daemon installs under /opt/platewise-engine as platewise-engine.service. Approve host firewall changes before enabling Docker. For directory deployments provide the host acl package. Reserve at least 3 GiB free plus job storage. The app defaults to 512 MiB per upload. Larger company footage may need a higher PLATEWISE_MAX_MIB in the deployment and additional capacity.

For an isolated single-user workstation run

    sudo ./check.sh local
    sudo ./install.sh local

Append --with-engine to install.sh if the check reports a missing Docker service. The installer verifies checksums, imports local images, loads models without networking, detects a sample plate, starts the application and checks its health. Open http://127.0.0.1:8765 locally. Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished. Repeat model diagnostics with sudo ./check.sh local --models. Use the Docker CLI in /opt/platewise-engine when using the bundled service.

## Private AD service

Use adfs or ldaps instead of local. The offline kit excludes cloud sign-in. Follow ACTIVE_DIRECTORY.md for DNS, claims and certificate requirements. Use /etc/platewise in place of deploy for all site inputs. Create this root-owned directory with mode 0700. Copy deploy/directory.example.json there as directory.json, set the mode, and fill in real site values. Place the input secrets and trust files listed for the mode there with restrictive permissions. Use a private static IP on this machine. For LDAPS ensure containers resolve the bridge DNS to the gateway. Use standard UID mapping. The installer generates .env and service secrets on the target on first installation. It reuses existing settings when reinstalling. Do not mix profiles or reuse stale credentials. Use the offline commands below in place of online build commands.

    sudo ./check.sh adfs
    sudo ./install.sh adfs
    sudo ./check.sh adfs --models

Substitute ldaps in all three commands if using the LDAP bridge. Allow only the private HTTPS endpoint through the site firewall. Distribute the approved application TLS root. Confirm a permitted reviewer can sign in, unauthorized users are denied and only an administrator can modify training and watchlists. Check the proxy and gateway logs, certificate expiry and identity revocation. A healthy application alone does not establish working sign-in.

## Removal and acceptance

Back up data and stop submissions. Run sudo ./uninstall.sh from the kit. The script removes the application containers and attempts to remove its image. It preserves volumes, /etc/platewise site files, shared images and Docker Engine for safe reinstallation. Separately manage the engine through IT if no longer needed. Reinstall with the same mode to reuse data. No automatic purge occurs.

Before release test install, restart, uninstall and reinstall on a disposable target with internet blocked. Confirm the sample reads KX4827. Test five-minute variable-rate footage, batch throughput, rare codecs, exact and 70% partial alerts, near misses, unknown language review and desktop permission in the browser. Verify no cross-user exposure. Use unseen labeled footage to measure missed plates, wrong characters, missed alerts and false alerts separately by country and condition. Approve thresholds on site. Keep the alert window open for browser notifications.

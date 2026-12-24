# Platewise for one Linux user · Workstation

Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished.

Use the Platewise-Linux-User archive for a single-user workstation. No administrator privileges, Docker, installed Python, package manager or internet connection are needed. Use a company-approved location where your account can execute files. The app uses your OS session. Other users on the same host may reach its loopback port. Use the IT-managed private service for shared machines or mandatory application-level Active Directory authentication.

## Files in the package

| File | Purpose |
|---|---|
| check.sh | Lists every prerequisite as OK, WARN or FAIL. Installs nothing. |
| install.sh | Runs the check, then installs or updates Platewise and adds it to the applications menu. |
| uninstall.sh | Removes the application and its menu entry. Keeps your data. |
| start.sh | Copied into the installation. Start Platewise from there or from the menu. |

Run all of them as your regular user, without sudo.

## Installation

Compare the SHA-256 checksum with a trusted release record before running anything. The outer file is a tar archive with a compressed runtime inside. From the directory containing the archive run

    sha256sum Platewise-Linux-User-v*-x64.tar
    tar -xf Platewise-Linux-User-v*-x64.tar
    cd Platewise-Linux-User
    ./check.sh
    ./install.sh
    ~/.local/opt/platewise/start.sh

Keep the terminal open and browse to http://127.0.0.1:8765 on this workstation. Stop with Ctrl+C. For each subsequent session open **Platewise** in the applications menu or run the start command. The menu opens a terminal window and your browser. Keep the terminal open while working. No service starts at boot.

## Diagnostics

The installer automatically runs the preflight check, verifies the runtime archive and tests the models on a sample before installing. Repeat the model check from the extracted kit with ./check.sh --models. The temporary installation and final application go under ~/.local/opt. Allow at least 1 GiB of free space there plus storage for input files, processed frames and reports. Ensure your user quota is sufficient.

Use x86-64 Linux with Bash, standard GNU utilities, gzip, tar, getconf and flock. Tested on glibc 2.36. For glibc 2.28 through 2.35 the runtime uses host C++ and compression libraries and requires compatible versions. Older systems, musl and ARM are unsupported. If execution from home is prohibited, consult IT for approved deployment. Port 8765 must be free.

## Uninstall and update

Stop processing, back up the data directory, then run ./uninstall.sh from the package, or

    ~/.local/opt/platewise/uninstall.sh

Removal deletes the managed application directory only. Do not put your own files inside it. Jobs, watchlists and training examples remain in ~/.local/share/platewise. To update, stop Platewise and run ./install.sh from the new verified package. It tests the new version before replacing the old one, and restores the old one if the switch fails. The downloaded archive and extracted kit can be stored separately.

This is a workstation deployment. Live company footage, authentication and platform acceptance remain on-site tests. The included runtime contains Python 3.12.16, the application libraries and local models. The package is unsigned.

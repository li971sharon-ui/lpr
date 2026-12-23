# Platewise for one Linux user · Workstation v2.2.6

Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished.

Use Platewise-Linux-User-v2.2.6-x64.tar for a single-user workstation. No administrator privileges, Docker, installed Python, package manager or internet connection are needed. Use a company-approved location where your account can execute files. The app uses your OS session. Other users on the same host may reach its loopback port. Use the IT-managed private service for shared machines or mandatory application-level Active Directory authentication.

## Installation

Compare the SHA-256 checksum with a trusted release record before running anything. The outer file is a tar archive with a compressed runtime inside. From the directory containing the archive run

    sha256sum Platewise-Linux-User-v2.2.6-x64.tar
    tar -xf Platewise-Linux-User-v2.2.6-x64.tar
    cd Platewise-Linux-User
    ./check.sh
    ./install.sh
    ~/.local/opt/platewise/start.sh

Keep the terminal open and browse to http://127.0.0.1:8765 on this workstation. Stop with Ctrl+C. For each subsequent session only run the start command. No service starts at boot.

## Diagnostics

The installer automatically runs the preflight check, verifies the runtime archive and tests the models on a sample before installing. Repeat the model check from the extracted kit with ./check.sh --models. The temporary installation and final application go under ~/.local/opt. Allow at least 1 GiB of free space there plus storage for input files, processed frames and reports. Ensure your user quota is sufficient.

Use x86-64 Linux with Bash, standard GNU utilities, gzip, tar, getconf and flock. Tested on glibc 2.36. For glibc 2.28 through 2.35 the runtime uses host C++ and compression libraries and requires compatible versions. Older systems, musl and ARM are unsupported. If execution from home is prohibited, consult IT for approved deployment. Port 8765 must be free.

## Uninstall and update

Stop processing, back up the data directory, then run

    ~/.local/opt/platewise/uninstall.sh

Removal deletes the managed application directory only. Do not put your own files inside it. Jobs, watchlists and training examples remain in ~/.local/share/platewise. For an update, install the new verified package after uninstalling. The downloaded archive and extracted kit can be stored separately.

This is a workstation deployment. Live company footage, authentication and platform acceptance remain on-site tests. The included runtime contains Python 3.12.16, the application libraries and local models. The package is unsigned.

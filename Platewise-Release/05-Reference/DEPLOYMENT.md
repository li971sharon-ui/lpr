# Platewise · Installation and acceptance

## Choose the operating mode

| Mode | Installation | Sign-in and storage | Notifications |
|---|---|---|---|
| Development Mac | Local Python 3.12 and deploy/start.sh | One operator, local .jobs and .alphabet | macOS desktop |
| Windows standalone | deploy/install.ps1 then deploy/start.cmd | One operator, %LOCALAPPDATA%/Platewise | Browser notifications |
| Linux standalone | deploy/install.sh then deploy/start.sh | One operator, XDG data directory | Browser notifications |
| Private company service | Linux Docker Compose, HTTPS, OIDC gateway | Company reviewers share one queue, alphabet and watchlist | Browser notifications on each open authorized workspace |

Use a managed single-user machine for standalone operation. Local mode uses the OS session and loopback without separate web authentication. Other local processes may reach the application. Do not expose port 8765. Shared mode uses the central HTTPS address from Windows, Linux or macOS. Standalone and shared workspaces are independent. There is no background replication or offline merge. Do not share a local data folder over a network drive.

## Workstations

Extract the supplied package into a writable private directory. Use Python 3.12 x64 on Windows or Python 3.12 with venv on Linux. The installer downloads pinned library versions from PyPI and verifies bundled model checksums. FFmpeg CLI is only required for the extra fixture tests.

Windows PowerShell from the extracted folder:

    .\deploy\install.ps1
    .\deploy\windows-test.ps1
    .\deploy\start.cmd

For automatic launch use Task Scheduler under the operator account at sign-in with start.cmd as the action, and prevent simultaneous launches. Use your organization's normal script signing policy. Confirm Windows desktop notifications from a supported browser.

Linux or macOS from the extracted folder:

    sh deploy/install.sh
    sh deploy/start.sh

For Linux login startup install into ~/Platewise and enable the supplied user unit after verifying it points to that installation. The service runs under the operator account. On macOS the installer also builds the optional Vision screenshot reader using Swift. Windows and Linux use the local row-segmentation fallback. Use a clear single column and verify every imported row.

Open http://127.0.0.1:8765. On Windows, Linux or shared workstations open Watchlist and enable browser notifications. Leave a signed-in workspace open. The in-app queue also highlights alerts. No remote push service or background notifications for closed browsers are provided.

## Private server

For company Active Directory use [the profile generator and sign-in checks](ACTIVE_DIRECTORY.md) in place of the manual configuration below. Use the appropriate overlay for private AD FS certificates or LDAPS.

1. Use a dedicated Linux Docker host with Compose v2. Set a private DNS name and firewall the deployment to approved clients. The supplied configuration publishes HTTPS on one explicitly selected interface. Keep application and proxy ports private.
2. Register a confidential web application with the company's OIDC provider. Register https://YOUR-HOST/oauth2/callback. Request email and an authorized group claim. Confirm the exact identifier and claim format with the identity administrator. Use an OIDC bridge if the directory only offers LDAP. Do not store passwords in this application.
3. Copy deploy/site.env.example to deploy/.env. Supply private host, interface, issuer URL, client ID, authorized domain and reviewer group, and comma-separated administrator email addresses. All administrators must also be in the authorized reviewer group. Select oidc for a compatible issuer or entra-id for a configured single-tenant Entra application. Check actual claims before deployment.
4. Provision deploy/client.secret from the identity administrator and deploy/cookie.secret with 32 random bytes in the proxy's supported format. Use restricted filesystem permissions and ensure the proxy process can read the mounted secrets. Never share these files in chat or package them. Rotate credentials under company policy.
5. The supplied Caddyfile uses an internal CA. Have IT distribute trust in the public CA certificate to managed clients or replace this with the organization's TLS certificate configuration. Never disable certificate checks.
6. From the package root run the following commands on the approved host.

       docker compose --env-file deploy/.env -f deploy/compose.yml config --quiet
       docker build --target test -t platewise:test .
       docker compose --env-file deploy/.env -f deploy/compose.yml up -d --build
       docker compose --env-file deploy/.env -f deploy/compose.yml ps

7. Verify unauthenticated access is denied, unauthorized groups are rejected, reviewers can process and approve, and only administrators can change the watchlist, modify the training library or delete jobs. Confirm upstream identity headers are overwritten. Resolve any mismatch in real issuer claims before allowing users.

The gateway terminates TLS and strips inbound identity headers. OAuth2 Proxy authenticates the browser and forwards the email. The application accepts that header only in shared mode behind the private proxy, checks the configured host and enforces roles. Keep the three services in their dedicated network namespace. A shared administrator can view all jobs. This is a single-organization deployment with no per-case isolation.

## Operations and go-live criteria

- One sequential inference worker per installation. Keep sufficient disk for uploads, temporary request bodies, original files, checkpoints and selected crops. A staging volume must be writable by UID 10001. Use encrypted storage and approved backups. Avoid external access to the volume.
- The internal /health endpoint checks the worker thread and minimum free disk reserve. Also monitor processing progress, CPU, available storage, decoder warnings, queue age and alert delivery. Checkpoint recovery resumes a video by decoding the prefix again before continuing inference. Failed jobs need investigation and resubmission.
- Before upgrades stop submissions, pause work, stop the service, snapshot the data volume, preserve gateway trust and secrets separately, and test restoration on an isolated host. Roll back to the previous matching image and snapshot if acceptance fails.
- Validate against representative five-minute clips, unusual camera compression, mixed batches of hundreds of images, Arabic, Persian and Latin layouts, occlusions and multiple simultaneous vehicles. Compare true watchlist encounters against alerts and count misses before optimizing false positives. Inspect the retained source views for every suspected match. A partial match threshold of 70% is coverage, not identification confidence.
- Test client permissions and desktop delivery, reviewer races, restarts, full storage and backups. Require approval of data retention and target miss/false-alert rates before operational reliance. See BENCHMARK.md for current measurements and exclusions.

Reference configuration follows [OAuth2 Proxy options](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/), [Microsoft Entra ID configuration](https://oauth2-proxy.github.io/oauth2-proxy/7.12.x/configuration/providers/ms_entra_id/) and [Caddy reverse proxy](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy).

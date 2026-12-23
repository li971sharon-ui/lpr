# Platewise 2.2.6 deployment validation

Verified on 21 December 2026 using Linux amd64 Docker images on a Mac.

- The managed Linux image loaded from the packaged Docker export. Dependency checks, local model loading, sample plate detection and vehicle verification passed. Compose rendered both ADFS with a private CA and LDAPS configurations using synthetic settings. The directory installer now gives its stack helper execute permission.
- All 48 checked runtime files matched the workspace in both images. The application layers match across the two profiles. All manifest, configuration and layer digests were checked during OCI packaging. The gateway and identity proxy retain their previous pinned upstream images.
- The full local Python suite passed 96 tests and the JavaScript comparison checks passed. A subset of 36 tests passed in the HA container with a read-only root filesystem and an arbitrary UID. This includes two independent workers, forced loss of a worker, recovery of all 72 frames, concurrent approvals, queue controls, report exports and layout handling. The forced shutdown caused an expected decoder broken pipe.
- The local three-container check used an isolated mock identity provider with a temporary TLS certificate. Application health and identity ping returned 200. A request without sign-in received 403. No test credentials or certificates are packaged.
- Helm 3.19.0 strict lint passed. Offline Kubernetes 1.32 and OpenShift 4.19 schema and topology checks passed on 13 default resources, 10 fixed-replica resources with an existing claim and 13 resources using synthetic site settings. Both web and worker Deployments use the same pinned application digest.
- The Jenkins and GitLab scripts were exercised locally with a simulated Skopeo registry transport. Three manifests passed digest verification. A tampered manifest was rejected.

## Before deployment

Have IT review the unsigned build, dependencies and model permissions. Validate installation and uninstall on the target Linux host, then verify actual Active Directory login, site TLS, JFrog transfers, Jenkins and GitLab pipelines, Argo CD sync, RWX storage locking, failover and capacity on site. No company infrastructure was contacted.

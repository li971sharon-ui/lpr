# Platewise HA · Helm settings and capacity

The defaults below are sizing proposals for CPU-only Linux amd64, based on the configured pod envelopes. They are not measured minimums or a throughput guarantee. Tune after a representative test on your actual footage, storage and nodes.

## Exactly which values to set

Copy site.example.yaml to chart/site.yaml in the GitLab checkout. Preserve indentation. Put string values containing special characters in quotes. Jenkins supplies chart/images.yaml separately and Argo CD loads it last.

| Helm value | What to enter |
|---|---|
| registry | Jenkins supplies the JFrog Docker prefix, including repository and path without scheme or trailing slash. |
| imageDigests.app, .identity, .gateway | Jenkins supplies exact SHA-256 manifests. The app image starts in web or worker mode. The GitLab job compares all three against images.tsv. |
| host | Your internal Route FQDN without https:// or trailing slash. Confirm DNS and certificate coverage. |
| pullSecret | Existing namespace pull Secret name, e.g. platewise-jfrog-pull. Empty only if nodes already have approved pull rights. |
| identity.issuer | Exact internal OIDC issuer URL from the identity team. No public discovery or LDAP URL. |
| identity.clientID | Actual registered confidential application ID. |
| identity.credentials | Existing namespace Secret name. Default platewise-oidc. Keys client and cookie. |
| identity.emailDomain | Company mail suffix without @. |
| identity.adminEmails | YAML list of exact administrator emails. All must also be allowed reviewers. |
| identity.allowedGroup | Exact reviewer group value present in the issued groups claim, possibly a GUID. |
| identity.groupsClaim, identity.emailClaim | Claim names. Defaults groups and email. |
| identity.scope | Default openid profile email. Add the groups scope if required by your issuer. |
| identity.caConfigMap | Existing ConfigMap containing ca.crt for a private issuer CA, otherwise empty. |
| identity.egressCIDRs | Replace the test address with a YAML list of approved IP ranges for discovery, token, JWKS and user information endpoints. Prefer /32 for stable IPv4 hosts. |
| identity.port | 443 by default. For mixed ports or in-cluster destinations have IT adapt the NetworkPolicy. |
| ingressNamespace | Router namespace, normally openshift-ingress. Confirm DNS and router networking policies. |
| storage.className | Site CSI StorageClass supporting shared POSIX ReadWriteMany. Leave empty only if the default supports it. |
| storage.existingClaim | Empty for dynamic provisioning or exact existing RWX PVC name. Existing claim overrides className and size. |
| storage.size | 500Gi per workspace initially. This is one shared claim. Size for retained evidence, training, expected uploads, backups and free space. |
| maxUploadMiB | 512 per file. For a larger limit budget five simultaneous uploads plus 512 MiB scratch and logs in the app ephemeral-storage limit. Test router timeouts and actual compression. |
| web.autoscaling, worker.autoscaling | true requires the resource metrics API. If unavailable, set both false and specify fixed replica counts. |
| web.replicas, worker.replicas | 2 each when autoscaling is disabled. When enabled Helm omits replicas and HPA owns the count. Confirm the minimum is reached before use. |
| web.minReplicas, web.maxReplicas, web.targetCPU | 2, 4, 65. Average web pod target is 455m at these requests. |
| worker.minReplicas, worker.maxReplicas, worker.targetCPU | 2, 8, 55. Average worker target is 1100m. Each worker runs one job at a time. CPU scaling is not queue-depth scaling. |

## Per-container values in resources

Each row lists resources.NAME.requests followed by resources.NAME.limits. The actual YAML keys are cpu, memory and ephemeral-storage. 1000m equals one CPU. Requests reserve scheduling capacity. CPU limits throttle consumption, and peak memory above a limit can cause termination.

| NAME | CPU request / limit | RAM request / limit | Ephemeral request / limit |
|---|---:|---:|---:|
| app (web) | 500m / 2 | 2Gi / 6Gi | 1Gi / 5Gi |
| gateway (web) | 100m / 500m | 128Mi / 256Mi | 128Mi / 512Mi |
| identity (web) | 100m / 500m | 128Mi / 256Mi | 128Mi / 512Mi |
| worker | 2 / 4 | 4Gi / 12Gi | 1Gi / 3Gi |

Each pod runs a preflight init container with the same envelope as its main application container. It finishes before the regular containers start. The totals below include all concurrent sidecars and exclude storage backend replication, monitoring overhead and cluster system services.

| Scenario | Web + workers | CPU request / limit | RAM GiB request / limit | Ephemeral GiB request / limit |
|---|---:|---:|---:|---:|
| Initial floor | 2 + 2 | 5.4 / 14 | 12.5 / 37 | 4.5 / 17 |
| Autoscaling ceiling | 4 + 8 | 18.8 / 44 | 41 / 122 | 13 / 46 |
| Ceiling plus one rollout surge per tier | 5 + 9 | 21.5 / 51 | 47.25 / 140.5 | 15.25 / 54.5 |

**Node count.** Request three eligible worker nodes on distinct hosts, preferably across three zones. These are existing compute nodes, excluding control-plane and storage nodes. At least two healthy hosts must remain for a one-node-loss scenario. Aim for 16 allocatable CPUs, 48 GiB allocatable RAM and 40 GiB ephemeral capacity available to Platewise on each node for request-based scheduling. With two surviving nodes, the heavier placement of three web plus five worker pods requests 12.1 CPU, 26.75 GiB and 8.75 GiB. Its combined limits reach 29 CPU, 79.5 GiB and 31.5 GiB. For concurrent peak operation use 32 CPUs, 96 GiB RAM and 64 GiB ephemeral available per node or reduce the maxima. Allow extra capacity for terminating pods, other tenants and system reserves.

**Suggested namespace quota for IT review.** For the full profile allow 18 pods, requests.cpu 28, limits.cpu 66, requests.memory 64Gi, limits.memory 192Gi, requests.ephemeral-storage 24Gi, limits.ephemeral-storage 80Gi, one or more RWX claims and at least 500Gi requested storage. Check LimitRanges. Quotas do not create capacity. No quota is imposed automatically. A pilot can start with two web and two workers fixed and a lower quota calculated from that envelope plus rollout headroom.

## Availability and limits

The app uses one shared team workspace. Jobs record the uploader and review actions. Web replicas share the same cookie Secret. Revision checks reject concurrent approval or correction conflicts with HTTP 409. Watchlist edits are serialized and revision checked. All authorized reviewers can access all workspace jobs. This is not tenant isolation.

A worker holds a per-job POSIX lock, evaluates frames outside the metadata lock and commits a token-checked JSON checkpoint after each step. A replacement can claim interrupted running jobs after the filesystem releases the previous lock. It replays the saved video prefix to reach the next frame. The last unfinished operation may run again. One clip stays on one worker. Added replicas increase throughput across files. Pending deletion markers are reaped after the active worker releases ownership. Uploads interrupted before the first checkpoint may need resubmission and orphan cleanup.

Require coherent cross-node directory visibility, exclusive flock, fsync, atomic rename and reliable node fencing. A replicated CephFS deployment is a candidate subject to the site test. An object-store mount or a locking-disabled share is unsuitable. A storage or issuer outage remains a shared failure mode. Measure metadata IOPS, lock recovery, restore time, queue age and upload concurrency. Browser notifications and retention still need site controls. A disruption budget permits one voluntary eviction per tier. It cannot prevent involuntary outages. HPA scale-down stabilizes for 600 seconds. Rolling updates permit one surge and zero planned unavailability per tier.

Sources for infrastructure behavior include [Kubernetes resource requests](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/), [HPA v2](https://kubernetes.io/docs/reference/kubernetes-api/autoscaling/horizontal-pod-autoscaler-v2/) and [topology spread](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

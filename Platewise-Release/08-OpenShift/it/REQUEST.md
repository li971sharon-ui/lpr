# Platform request · Platewise 2.2.5

Please register Platewise using the existing company GitLab → Argo CD integration. We already have an OpenShift namespace. Please supply the approved values below and confirm readiness before production use.

| Team | Values or actions requested |
|---|---|
| Namespace owner | Existing namespace name, cluster destination, quotas, RWX StorageClass or PVC, private Route host, ingress namespace, DNS, service CA, metrics API and three eligible amd64 worker nodes. Review SETTINGS.md for exact resource envelopes. |
| GitLab | Private repository clone URL and approved group, permission for me to push branches and open merge requests, protected main, reviewed merges. Use a runner with tag platewise-offline for Bash, GNU utilities, Helm 3 and Skopeo. Isolate untrusted branch jobs from protected credentials. |
| Jenkins | Trusted private Linux agent label platewise-offline with Bash, GNU tar, sha256sum, awk, Skopeo and JFrog CA trust. Select Pipeline from SCM, Git, read-only GitLab checkout, reviewed main only, path Jenkinsfile. No credentialed builds from unreviewed branches. Provide the three controlled environment settings below. |
| JFrog | Internal OCI Docker registry prefix, reachability, TLS CA trust, digest preservation and retention of current and rollback digests. Use a Docker local endpoint that supports publishing and reading via the same prefix. Allow /app, /identity, /gateway. |
| Directory services | Internal AD-backed OIDC issuer, confidential application ID, PKCE S256, exact redirect https://YOUR-HOST/oauth2/callback, email domain, verified email and groups claim names, scopes, reviewer group value, administrator emails, CA chain, allowed HTTPS addresses and port. |
| Argo CD | Register the private repository read-only. Use application.example.yaml as a template. Replace the control namespace, existing AppProject, Git URL, destination namespace and cluster server. Use Application and Helm release name platewise. Select chart, then site.yaml and images.yaml in that order. Enable manual sync of approved commits only. No namespace creation. |

## Jenkins and JFrog

- PW_ARCHIVE is the absolute path to Platewise-images-amd64.tar pre-staged read-only on the Jenkins agent. Reserve 2 GiB free scratch. The artifact is already built. There is no need to run Docker builds or contact public registries.
- PW_SHA256 is the approved 64-character digest of this inner archive. For this release it is e51257271899d71c69da45d4941eb1cdb47f115e31309d21146d0e87933b1fd8. Independently approve this digest before use.
- PW_REGISTRY is the JFrog Docker hostname and repository path, for example registry.corp.test/docker-local/platewise. No scheme or trailing slash. Keep these job settings admin-controlled.
- Jenkins credential platewise-jfrog-publisher is a **Secret file** in containers-auth.json or Docker config.json format for the registry host, with narrowly scoped read and deploy rights. It is bound by Jenkins as JFROG_AUTH_FILE. No delete or cluster permissions. Publish the resulting promotion/images.yaml as a Jenkins artifact.
- In GitLab Settings → CI/CD → Variables create protected APPROVED_REGISTRY with the identical prefix and protected JFROG_AUTH_FILE of type **File** containing a separate read-only registry auth JSON. Restrict these to reviewed code. Do not put secret values into Git or artifacts. The GitLab job reads manifest digests. It has no Kubernetes credentials.
- Provision a separate read-only kubernetes.io/dockerconfigjson Secret in the destination namespace. Give its name to the operator as pullSecret. Install the registry CA in worker node trust if needed. Validate registry TLS on Jenkins, runners and worker nodes.

## Certificates and access

1. Application HTTPS needs an internal DNS record and a trusted ingress certificate covering the exact Route host. If the router wildcard covers the host, no application-specific certificate request is needed. Otherwise arrange an appropriate ingress certificate with the platform team. Do not commit private keys.
2. Internal HTTPS uses the OpenShift service CA. The Service annotation requests platewise-tls, mounted only by Caddy. Confirm the ingress controller trusts the service CA for re-encryption. Restart web pods in a controlled rollout when serving certificates change.
3. Private issuer CA trust uses a ConfigMap with key ca.crt. Set identity.caConfigMap to its name. The OIDC Secret platewise-oidc must have keys client and cookie. Use the registered confidential client secret and one shared cryptographically random 32-character cookie key for every web replica. Use the company secret manager or scripts/credentials.sh with the namespace and protected client file containing no newline. Rotate through a new named Secret and reviewed change. Never send credentials by chat.
4. AD allowedGroup permits upload, review, correction, pause, stop, approval and shared reports. Administrators also need membership in that group and a matching identity.adminEmails entry. They can maintain lists, teach characters and delete records. Check that a nonmember is denied. No reviewer needs an OpenShift role to use the application.
5. The runtime ServiceAccount platewise has token automount disabled. Keep restricted non-root SCC, no privileged containers and no cluster-admin grant. The human operator can use namespace view and optional Argo CD application read access. The platform team owns sync. Restrict pod exec and port-forward to trusted operators. The storage probe needs authorized exec on two workers.
6. Allow the existing Argo controller and AppProject to manage only the approved Git source and namespace. Review get, list, watch, create, update, patch and controlled delete for apps/Deployment, core/Service, ServiceAccount and ConfigMap, networking.k8s.io/NetworkPolicy, policy/PodDisruptionBudget, autoscaling/HorizontalPodAutoscaler and route.openshift.io/Route. For core/PersistentVolumeClaim permit provisioning and reconciliation without routine deletion. Check custom Route host policy. Permit workload status observation. No application-generated Role, ClusterRole, Secret or Namespace is required. Keep external secrets out of Argo ownership and PVC pruning disabled.

## Verification

Before first use verify all image pulls, certificate chains, internal-only ingress, authorized and denied users, RWX cross-node locking, node failure fencing, HPA metrics and backup restore. Keep production activation pending until these pass.

References include [Argo CD Application specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/), [GitLab project setup](https://docs.gitlab.com/user/project/), [Jenkins Pipeline credentials](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/) and [OpenShift security constraints](https://docs.redhat.com/en/documentation/openshift_container_platform/4.19/html/authentication_and_authorization/managing-pod-security-policies).

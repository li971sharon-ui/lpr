# Platewise 2.2.5 · First deployment

You have an empty OpenShift namespace. Create **one private GitLab project** for the deployment. Your platform team registers it with Argo CD. Keep the existing namespace. No new OpenShift project, new cluster, direct Helm installation or GitLab cluster credentials are needed.

[Architecture](architecture.html) · [Exact settings and sizing](SETTINGS.md) · [Platform request](it/REQUEST.md) · [Test record](VALIDATION.md)

## What you do first

1. Transfer the approved release to a trusted internal Linux workstation. Confirm the SHA-256 from an independently approved release record. Extract the outer archive. Inside are platewise-gitops/ for Git, Platewise-images-amd64.tar for Jenkins, it/ for the platform team and documentation. Keep these separate.
2. Ask the platform team for the values listed in it/REQUEST.md. If you have oc access, use the read-only commands below. Otherwise the platform team can run them. No permission to create namespaces or administer the cluster is necessary for this walkthrough.
3. In the company GitLab, select **New project/repository → Create blank project**. Select the approved company group. Enter project name Platewise GitOps and slug platewise-gitops. Select **Private**. Leave **Initialize repository with a README** unchecked. Select **Create project**. Copy **Code → Clone with SSH** or your company HTTPS clone URL.
4. Confirm Git is installed and your corporate Git credentials work. In a terminal enter only the extracted platewise-gitops directory. The commands ask for your own GitLab URL. Never put tokens in the URL. If your group requires an administrator to create the first protected branch, have its maintainer perform the initial push.

~~~bash
read -r -p 'Existing OpenShift namespace: ' NS
export NS
scripts/namespace-check.sh "$NS"
cd platewise-gitops
git init -b main
git add .gitignore .gitlab-ci.yml Jenkinsfile README.md chart ci images.tsv site.example.yaml
git status --short
git commit -m "Add Platewise HA chart and offline image pipeline"
read -r -p 'Empty GitLab repository clone URL: ' GITLAB_URL
git remote add origin "$GITLAB_URL"
git push -u origin main
~~~

Before committing, confirm the list contains only project files. Never push the release folder, tar archives, operator records, credentials, private keys or kubeconfig. Set main as the protected default branch. Require reviewed merge requests for later changes. Use a protected Jenkins job reading only reviewed main. The first GitLab pipeline validates chart structure. An application cannot be synced yet.

## Publish the images

5. Give Jenkins administrators the separate image tar, its approved SHA-256 and the GitLab clone URL. Have them use a Pipeline from SCM job on main with the included Jenkinsfile. See it/REQUEST.md for required parameters and credentials. Request a build. After it succeeds, download the archived artifact **promotion/images.yaml**. This is a small list of verified JFrog paths and digests. No password belongs in it.
6. In your Git checkout create a configuration branch. Use the exact site settings returned by IT. Copy the Jenkins artifact without editing any digest.

~~~bash
git switch -c configure-production
cp site.example.yaml chart/site.yaml
read -r -p 'Full path of downloaded Jenkins images.yaml: ' IMAGES_FILE
cp "$IMAGES_FILE" chart/images.yaml
vi chart/site.yaml
~~~

Use your preferred text editor. Replace all example names, IPs, storage and identity settings. Open SETTINGS.md in the outer folder for a field-by-field guide. The values files are intentionally committed together. Only non-secret configuration belongs here. Helm 3 is used for validation. With no local Helm, the GitLab validate job runs the same check.

~~~bash
bash ci/verify.sh validate
git add chart/site.yaml chart/images.yaml
git diff --cached
git commit -m "Configure private route, AD access, storage and JFrog references"
git push -u origin configure-production
~~~

7. In GitLab create a merge request from configure-production to main. Have the namespace owner review settings and the image paths. After approval and merge, check **Build → Pipelines**. Both validate and verify_jfrog must pass on protected main. If jobs are stuck, check the runner tag. A registry error needs the read-only JFrog credential and trusted CA. The pipeline has no deployment permission.
8. Send IT your GitLab clone URL, the existing OpenShift namespace, the successful main commit SHA and it/application.example.yaml. Ask them to register the repository and Application using their existing Argo CD AppProject. They provision the external Secrets and CA first. The chart path is chart and the two value files are site.yaml followed by images.yaml. The example uses manual sync. Review the diff at the approved commit and sync only that revision. Leave pruning and force replacement off. Do not also run helm install or oc apply on the rendered example.

## Check the result

9. In Argo CD expect **Synced** and **Healthy**. In OpenShift choose your namespace and inspect Workloads → Pods. Wait for at least two ready web pods and two ready workers. Use Networking → Routes to open the HTTPS URL. If you have CLI read permission, run the following.

~~~bash
oc -n "$NS" get deployment,pods,hpa,pdb,pvc,route
oc -n "$NS" get pods -o wide
oc -n "$NS" get route platewise -o jsonpath='{.spec.host}'
~~~

10. Have IT run scripts/check-storage.sh with the namespace from the outer directory using approved pod exec access. Two workers on different nodes must read the same nonce and enforce the same exclusive lock. Confirm node-loss fencing and recovery separately. Stop acceptance if storage cannot guarantee cross-node locking. Verify denied account, reviewer and administrator permissions. Run Try sample → Guided → Latin and check KX4827. Submit two test clips, verify full frame counts, fail over a worker in a test environment and verify no duplicate approvals or lost evidence. Test with two browsers and different accounts. Use synthetic data until acceptance is complete.

## Troubleshooting and rollback

- Pending PVC or pod — verify RWX provisioning, namespace quota, node labels and security context. ImagePullBackOff — verify JFrog path, digest, node CA and the pull Secret. A 503 can indicate readiness, internal certificate or ingress policy. For sign-in errors verify exact callback, HTTPS discovery, clock, groups and issuer CA.
- For changes, promote via merge request, verify the pipeline and sync the approved revision. For a rollback revert the release commit and restore a compatible chart and image lock together. Keep previous JFrog digests available. A Git revert cannot restore job data, stored Secrets or earlier training examples.
- For backup, stop new work, finish or pause jobs and coordinate a consistent storage snapshot with the platform team. Suspend reconciliation and autoscaling before any planned scale-to-zero operation. Restore to an isolated copy and test before resuming. For retirement have IT remove application workloads under change control, retain the PVC, verify backups and handle external secrets separately. Never remove the namespace as an uninstall procedure.
- Version 1 used a single-writer RWO claim. This guide is for a fresh namespace. For migration, quiesce v1, snapshot it and copy a verified offline workspace to a new RWX claim. Never run v1 against the active shared volume.

## Upgrading an existing GitLab deployment

Use the 2.2.5 image archive and its approved inner digest for Jenkins. Review the updated images.tsv, Helm chart defaults and version in your existing project. Preserve local site settings and previous release references for rollback. Use the 2.2.5 inventory, chart and manifests together. If updating an existing branch, coordinate a release window, suspend sync, stage the new inventory and generated chart/images.yaml in a single reviewed change and verify before syncing. A new bootstrap branch without the site files can be used for an approved Jenkins publication before merging into the existing deployment. The platform team must explicitly approve any alternate build branch.

Matches begin as unverified suggestions. Check the source and confirm or dismiss each candidate. Desktop alerts contain no plate, filename or vehicle details. The queue remains the authoritative list. Browser permission and an open tab are required. The shared deployment continues using company sign-in.

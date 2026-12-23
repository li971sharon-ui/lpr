# Platewise GitOps

Only reviewed code on main may publish images. Jenkins verifies the approved offline image tar and uploads to JFrog using ci/publish.sh. Commit its promotion/images.yaml as chart/images.yaml alongside a completed copy of site.example.yaml at chart/site.yaml. Never commit credentials. GitLab CI validates the combined Helm configuration and checks the immutable manifests using read-only JFrog access on protected main. The platform team registers the repository and syncs approved commits using Argo CD. There is no direct deployment from GitLab.

Use chart as the source path, release platewise and values in order site.yaml then images.yaml. The bootstrap commit does not contain production values. Do not register until both files are present and both checks pass. See the release runbook and platform handoff for credentials, permissions, capacity and acceptance.

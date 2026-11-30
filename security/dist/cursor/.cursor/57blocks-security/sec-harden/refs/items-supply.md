# Supply chain and CI/CD

Items `HSUP-01`…`HSUP-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HSUP-01 Commit dependency lock files and enforce them · default Must
- **Tags**: `all`
- **Do**: Commit Cargo.lock, package-lock.json/pnpm-lock.yaml, poetry.lock, go.sum and similar files. In CI use cargo build --locked, npm ci and pip install --require-hashes.
- **Breaks**: Stops CI from resolving a newly poisoned version or a substituted dependency.
- **Applies when**: All projects
- **Verify**: git ls-files | grep -E 'Cargo.lock|package-lock.json|pnpm-lock.yaml|yarn.lock|poetry.lock|go.sum' ; grep -rnE 'npm install|--locked|npm ci' .github/ .gitlab-ci.yml
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-3; OpenSSF Scorecard: Pinned-Dependencies

### HSUP-02 Use a controlled dependency proxy or private registry and defend against dependency confusion · default Should
- **Tags**: `all`
- **Do**: Route all dependencies through an internal proxy (cache + audit). Publish private packages under an organization scope or reserved names, and configure registry mappings so packages with the same name are never pulled from the public registry.
- **Breaks**: Reduces the risk of dependency confusion, typosquatting and malicious versions introduced after an upstream package is removed.
- **Applies when**: You use third-party dependencies
- **AWS**: CodeArtifact upstream repositories + domain policies
- **GCP**: Artifact Registry remote/virtual repositories
- **Alibaba Cloud**: Alibaba Cloud DevOps artifact repository (Packages)
- **Self-hosted**: Nexus / Verdaccio / self-hosted crates mirror
- **Verify**: grep -rnE 'registry=|index-url|\[registries' .npmrc pip.conf .cargo/config.toml
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-3

### HSUP-03 Gate CI on image and dependency vulnerability scans and rescan continuously · default Should
- **Tags**: `all`
- **Do**: CI runs Trivy/Grype/cargo-audit/npm audit on images and dependencies and blocks on high severity. Enable continuous scanning for images in the registry and rebuild base images regularly.
- **Breaks**: Stops images with known high-severity vulnerabilities from shipping and surfaces newly disclosed ones quickly.
- **Applies when**: You use containers or third-party dependencies
- **AWS**: ECR enhanced scanning (Amazon Inspector)
- **GCP**: Artifact Analysis automatic scanning
- **Alibaba Cloud**: ACR Enterprise Edition image security scanning / Security Center
- **Self-hosted**: Scheduled Trivy/Grype scans of the private registry
- **Verify**: grep -rnE 'trivy|grype|cargo audit|npm audit|osv-scanner' .github/ .gitlab-ci.yml ; aws ecr get-registry-scanning-configuration
- **Source**: CIS Docker Benchmark v1.7.0 4.4; CIS Amazon EKS Benchmark v1.5.0 5.1.1; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.1.1; NIST SP 800-190 4.1.1; OpenSSF Scorecard: Vulnerabilities

### HSUP-04 Sign images (cosign/Sigstore) and enforce signature checks at deploy · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: The release process signs the image digest with cosign (keyless OIDC or a KMS key). Cluster admission (Kyverno verifyImages, Binary Authorization, ACK signature verification) admits only validly signed images.
- **Breaks**: Even with registry push access, an attacker cannot deploy unsigned images or images with forged signatures.
- **Applies when**: You deploy with containers
- **AWS**: AWS Signer + Notation, or cosign + KMS; verify signatures on EKS with Kyverno/Ratify
- **GCP**: Enforce Binary Authorization attestations
- **Alibaba Cloud**: ACR Enterprise Edition image signing + the ACK image signature verification component (kritis-validation-hook)
- **Self-hosted**: cosign sign/verify + Kyverno or Connaisseur
- **Verify**: cosign verify <image>@<digest> ; kubectl get clusterpolicy -o yaml | grep verifyImages
- **Source**: SLSA v1.0; OWASP Top 10 CI/CD Security Risks CICD-SEC-9; CIS Docker Benchmark v1.7.0 4.5; CIS Kubernetes Benchmark v1.9.0 5.5.1; OpenSSF Scorecard: Signed-Releases

### HSUP-05 Generate an SBOM and archive it with the artifact · default Nice
- **Tags**: `all`
- **Do**: Generate an SPDX/CycloneDX SBOM at build time with Syft, cargo-cyclonedx or similar. Attach it to the image as an attestation so affected versions can be found quickly during vulnerability response.
- **Breaks**: Cuts the time needed to scope impact when a supply-chain vulnerability breaks.
- **Applies when**: You deliver artifacts to clients or maintain them long term
- **AWS**: Amazon Inspector SBOM export
- **GCP**: Artifact Analysis SBOM
- **Alibaba Cloud**: ACR Enterprise Edition artifact association
- **Self-hosted**: syft <image> -o cyclonedx-json ; cosign attest --type cyclonedx
- **Verify**: grep -rnE 'syft|cyclonedx|spdx|sbom' .github/ .gitlab-ci.yml
- **Source**: NIST SP 800-190 4.1.1; SLSA v1.0

### HSUP-06 Generate and verify SLSA provenance, targeting Build L3 · default Should
- **Tags**: `ci`, `build-service`
- **Do**: Use a hosted, isolated build platform to generate unforgeable provenance (such as slsa-github-generator or GitHub artifact attestations). Before deploying, verify the provenance's source repository, branch and builder.
- **Breaks**: Identifies artifacts that were not produced from the expected repository and branch by the expected builder.
- **Applies when**: You distribute artifacts externally or deploy to multiple environments
- **AWS**: CodeBuild + Signer; or GitHub artifact attestations
- **GCP**: SLSA provenance from Cloud Build + Binary Authorization
- **Alibaba Cloud**: Alibaba Cloud DevOps Flow artifacts + KMS signing
- **Self-hosted**: slsa-github-generator / gh attestation verify
- **Verify**: gh attestation verify <artifact> --owner <org> ; grep -rn 'slsa-github-generator\|attest-build-provenance' .github/
- **Source**: SLSA v1.0 Build L2; SLSA v1.0 Build L3; OWASP Top 10 CI/CD Security Risks CICD-SEC-9

### HSUP-07 Get short-lived cloud credentials in CI through OIDC federation; delete long-lived access keys · default Must
- **Tags**: `ci`, `cloud`
- **Do**: GitHub Actions/GitLab exchange OIDC tokens for temporary cloud role credentials. The trust policy restricts the repo and branch/environment (sub claim). Repository secrets no longer hold long-lived AK/SK or JSON keys.
- **Breaks**: A leaked CI secret yields no long-lived credentials, and the credentials work only for the specified repository and branch.
- **Applies when**: CI/CD needs access to cloud resources
- **AWS**: IAM OIDC provider token.actions.githubusercontent.com + role trust condition sub=repo:<org>/<repo>:environment:prod
- **GCP**: Workload Identity Federation + an attribute condition restricting repository/ref
- **Alibaba Cloud**: RAM OIDC identity provider + role-based SSO, with a condition restricting sub
- **Self-hosted**: Vault JWT auth issues short-lived credentials
- **Verify**: grep -rnE 'AWS_ACCESS_KEY_ID|GOOGLE_CREDENTIALS|ALIBABA_CLOUD_ACCESS_KEY|credentials_json' .github/ ; grep -rn 'id-token: write' .github/workflows ; aws iam get-role --role-name <r> to inspect the sub condition
- **Source**: GitHub Docs: Security hardening your deployments (OpenID Connect); OWASP Top 10 CI/CD Security Risks CICD-SEC-6; OWASP CI/CD Security Cheat Sheet

### HSUP-08 Make GITHUB_TOKEN read-only by default and grant per job · default Must
- **Tags**: `ci`
- **Do**: Set the organization/repository default workflow permissions to read. Each workflow sets top-level permissions: {} or contents: read, and only the jobs that need them add packages: write, id-token: write and so on.
- **Breaks**: An injected workflow step cannot use GITHUB_TOKEN to push code, modify releases or publish packages.
- **Applies when**: You use GitHub Actions
- **Verify**: grep -L 'permissions:' .github/workflows/*.y*ml ; gh api repos/<o>/<r>/actions/permissions/workflow
- **Source**: GitHub Docs: Security hardening for GitHub Actions; OpenSSF Scorecard: Token-Permissions; OWASP Top 10 CI/CD Security Risks CICD-SEC-5

### HSUP-09 Pin third-party Actions to full commit SHAs and restrict allowed Actions · default Must
- **Tags**: `ci`
- **Do**: Use uses: owner/action@<40-char SHA> # vX.Y. Configure the organization to allow only GitHub-owned, verified-creator or allowlisted Actions. Let Dependabot update the SHAs.
- **Breaks**: Prevents a rewritten upstream Action tag from running malicious code in CI that steals secrets.
- **Applies when**: You use GitHub Actions
- **Verify**: grep -rnE 'uses: [^ ]+@' .github/workflows | grep -vE '@[0-9a-f]{40}' ; gh api orgs/<org>/actions/permissions/selected-actions
- **Source**: GitHub Docs: Security hardening for GitHub Actions (Using third-party actions); OpenSSF Scorecard: Pinned-Dependencies; OWASP Top 10 CI/CD Security Risks CICD-SEC-8

### HSUP-10 Do not check out and run PR code in pull_request_target / workflow_run · default Must
- **Tags**: `ci`
- **Do**: pull_request_target and workflow_run run with the target repository's permissions and secrets. Never check out the PR head and build or test it there. Do not insert PR titles, branch names and similar values directly into run: scripts; pass them through env.
- **Breaks**: Stops external PRs from obtaining repository secrets and write access through Poisoned Pipeline Execution.
- **Applies when**: You use GitHub Actions and accept external PRs
- **Verify**: grep -rnE 'pull_request_target|workflow_run' .github/workflows ; grep -rnE '\$\{\{\s*github\.event\.(pull_request|issue|comment|head_commit)' .github/workflows
- **Source**: GitHub Docs: Security hardening for GitHub Actions (script injection); OpenSSF Scorecard: Dangerous-Workflow; OWASP Top 10 CI/CD Security Risks CICD-SEC-4

### HSUP-11 Protect the default branch: required reviews, status checks, no force push · default Must
- **Tags**: `all`
- **Do**: Enable a ruleset on main/release branches: at least 1 approval from someone other than the author, CODEOWNERS approval, required status checks, no force push or deletion, and the same limits for admins. Changes to workflow files require CODEOWNERS approval.
- **Breaks**: A single stolen account cannot merge malicious code or a malicious workflow directly and trigger a release.
- **Applies when**: You use GitHub/GitLab/Alibaba Cloud Codeup
- **Alibaba Cloud**: Codeup protected branches + merge request review rules
- **Self-hosted**: GitLab protected branches + approval rules
- **Verify**: gh api repos/<o>/<r>/rulesets ; gh api repos/<o>/<r>/branches/main/protection ; cat .github/CODEOWNERS | grep workflows
- **Source**: OpenSSF Scorecard: Branch-Protection; OpenSSF Scorecard: Code-Review; OWASP Top 10 CI/CD Security Risks CICD-SEC-1

### HSUP-12 Use protected environments and manual approval for production deploys · default Should
- **Tags**: `ci`
- **Do**: Configure GitHub Environments with required reviewers and restricted deployment branches. Keep production secrets only at the environment level. Bind the cloud-side OIDC role trust condition to the environment.
- **Breaks**: Pipelines without approval, or from unprotected branches, cannot get production credentials to deploy.
- **Applies when**: There is a production deployment pipeline
- **AWS**: OIDC sub condition environment:production; CodePipeline manual approval action
- **GCP**: Cloud Deploy approvals + WIF conditions
- **Alibaba Cloud**: Alibaba Cloud DevOps Flow manual gates + RAM conditions
- **Self-hosted**: GitLab protected environments
- **Verify**: gh api repos/<o>/<r>/environments ; grep -rn 'environment:' .github/workflows
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-1; GitHub Docs: Security hardening your deployments

### HSUP-13 Separate push and pull permissions on artifact registries · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`, `cloud`
- **Do**: Only the release pipeline's dedicated role can push. Runtime nodes and services can only pull. Developers are read-only by default. Repository policies forbid public or cross-account writes.
- **Breaks**: A leaked build-node or runtime-node credential cannot push a poisoned image to the registry.
- **Applies when**: You use ECR / Artifact Registry / ACR
- **AWS**: ECR repository policy allows ecr:PutImage/InitiateLayerUpload only for the release role; node roles use only AmazonEC2ContainerRegistryReadOnly
- **GCP**: Artifact Registry: grant the release SA roles/artifactregistry.writer and node SAs only roles/artifactregistry.reader
- **Alibaba Cloud**: ACR Enterprise Edition: RAM policies separate cr:PushRepository from cr:PullRepository; grant access credentials per namespace
- **Self-hosted**: Harbor project-level robot accounts with separate push and pull
- **Verify**: aws ecr get-repository-policy --repository-name <r> ; gcloud artifacts repositories get-iam-policy <r> --location <l>
- **Source**: CIS Amazon EKS Benchmark v1.5.0 5.1.2; CIS Amazon EKS Benchmark v1.5.0 5.1.3; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.1.2; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.1.3; NIST SP 800-190 4.2.3

### HSUP-14 Make image tags immutable and deploy by digest · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Enable tag immutability on the registry. Record and deploy release artifacts by digest. Do not use mutable tags such as latest for production.
- **Breaks**: Even with push access, an attacker cannot quietly replace a released version.
- **Applies when**: You use a container image registry
- **AWS**: ECR imageTagMutability=IMMUTABLE
- **GCP**: Artifact Registry immutable tags
- **Alibaba Cloud**: Set image tags to immutable in the ACR Enterprise Edition repository
- **Self-hosted**: Harbor tag immutability rule
- **Verify**: aws ecr describe-repositories --query 'repositories[].[repositoryName,imageTagMutability]'
- **Source**: NIST SP 800-190 4.2.2

### HSUP-15 Tier CI secrets and minimize their exposure · default Should
- **Tags**: `ci`
- **Do**: Scope secrets to the smallest environment/repository. Keep them invisible in fork PRs, logs and build artifacts. Rotate them regularly and remove unused ones. Never echo secrets or use set -x.
- **Breaks**: Reduces the number and lifetime of credentials an attacker gets from one compromised pipeline.
- **Applies when**: You use CI/CD
- **AWS**: Secrets Manager + rotation
- **GCP**: Secret Manager + rotation
- **Alibaba Cloud**: KMS Secrets Manager + automatic rotation
- **Self-hosted**: Vault dynamic credentials
- **Verify**: gh secret list ; gh secret list --org <org> ; grep -rnE 'set -x|echo .*secrets\.' .github/workflows
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-6; OWASP CI/CD Security Cheat Sheet

### HSUP-16 Harden and control access to the CI/CD system itself · default Should
- **Tags**: `ci`
- **Do**: Enable SSO + MFA and least privilege on Jenkins/GitLab/ArgoCD and similar systems, and upgrade plugins promptly. Disable anonymous access, keep the script console away from regular users, and do not expose admin interfaces to the internet.
- **Breaks**: Prevents a weak configuration of the CI platform itself from handing over every pipeline credential.
- **Applies when**: Self-hosted CI/CD platforms
- **AWS**: Private subnet + ALB + Cognito/IdP
- **GCP**: Protect admin interfaces with IAP
- **Alibaba Cloud**: Inside a VPC + Application Load Balancer + IDaaS
- **Self-hosted**: SSO, plugin allowlist, regular upgrades
- **Verify**: Check whether the CI admin entry is reachable from the internet (curl -I); review the user and role lists
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-2; OWASP Top 10 CI/CD Security Risks CICD-SEC-7

### HSUP-17 Automate and review dependency updates · default Nice
- **Tags**: `all`
- **Do**: Enable Dependabot/Renovate to track updates to dependencies, Actions and base images. Update PRs go through normal review and CI.
- **Breaks**: Shortens the exposure window for dependencies with known vulnerabilities.
- **Applies when**: All projects
- **Self-hosted**: Self-hosted Renovate
- **Verify**: ls .github/dependabot.yml renovate.json 2>/dev/null
- **Source**: OpenSSF Scorecard: Dependency-Update-Tool

### HSUP-18 Do not commit binary artifacts; keep builds reproducible · default Nice
- **Tags**: `all`
- **Do**: Do not commit executables, jars or prebuilt libraries to the repository. Build from source in a controlled environment, and try reproducible-build comparisons for key artifacts.
- **Breaks**: Stops backdoors smuggled in through binaries that cannot be reviewed.
- **Applies when**: All projects
- **Verify**: git ls-files | grep -E '\.(jar|exe|dll|so|dylib|bin)$'
- **Source**: OpenSSF Scorecard: Binary-Artifacts; SLSA v1.0

### HSUP-19 Retain CI/CD audit logs centrally and alert on anomalies · default Should
- **Tags**: `ci`, `cloud`
- **Do**: Keep the GitHub organization audit log (workflow changes, secret access, runner registration, permission changes) and cloud-side CloudTrail/audit logs. Alert on unexpected image pushes, use of new OIDC roles and similar events.
- **Breaks**: Pipeline abuse can be detected and traced quickly.
- **Applies when**: You use CI/CD and a cloud
- **AWS**: CloudTrail records ecr:PutImage and AssumeRoleWithWebIdentity; alert with EventBridge
- **GCP**: Cloud Audit Logs record Artifact Registry writes and STS token exchanges
- **Alibaba Cloud**: ActionTrail records ACR pushes and AssumeRoleWithOIDC
- **Self-hosted**: Stream the GitHub audit log to a SIEM
- **Verify**: aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=PutImage
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-10

### HSUP-20 Dockerfile baseline: no secrets in image layers; use BuildKit secrets · default Should
- **Tags**: `docker`
- **Do**: Pass build-time secrets with RUN --mount=type=secret. Never pass secrets through ARG/ENV or COPY .env. Use COPY rather than ADD with a remote URL. With multi-stage builds, keep build tools out of the final image.
- **Breaks**: Prevents secrets from being extracted through docker history or image layers.
- **Applies when**: You build container images
- **Verify**: grep -rnE '^(ARG|ENV) .*(KEY|TOKEN|SECRET|PASSWORD)|^ADD https?://' --include=Dockerfile* . ; docker history --no-trunc <image>
- **Source**: CIS Docker Benchmark v1.7.0 4.10; CIS Docker Benchmark v1.7.0 4.9; NIST SP 800-190 4.1.4

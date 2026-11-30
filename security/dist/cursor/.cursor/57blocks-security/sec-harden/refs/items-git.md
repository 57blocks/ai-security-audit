# Code repositories and git leaks

Items `HGIT-01`…`HGIT-17`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HGIT-01 Never expose .git or other metadata directories from web servers · default Must
- **Tags**: `public-web`, `dapp-frontend`
- **Do**: Deployment artifacts do not include .git. Nginx/Apache/CDN rules deny paths such as /.git, /.svn, /.hg and /.env. Apply the same configuration to static site hosting.
- **Breaks**: Stops attackers from downloading the full source and any secrets in its history through /.git/.
- **Applies when**: You serve a website or static site publicly
- **AWS**: S3 + CloudFront: exclude .git on upload; block /.git with a CloudFront Function or WAF rule
- **GCP**: Exclude .git when uploading Cloud Storage static sites; Cloud Armor rules
- **Alibaba Cloud**: Exclude .git when uploading to OSS; block with a WAF custom rule
- **Self-hosted**: nginx: location ~ /\.(git|svn|hg|env) { deny all; return 404; }
- **Verify**: curl -s -o /dev/null -w '%{http_code}' https://<host>/.git/HEAD (should be 403/404) ; grep -rn '\.git' nginx/ deploy/
- **Source**: OWASP Web Security Testing Guide: Review Old Backup and Unreferenced Files (WSTG-CONF-04)

### HGIT-02 Exclude .git, .env and key files in .dockerignore · default Must
- **Tags**: `docker`
- **Do**: For every image build, put the exclusions where Docker actually reads them: `.dockerignore` at the root of the **build context** (the path given to `docker build`, not the Dockerfile's folder), or a Dockerfile-specific `<Dockerfile name>.dockerignore` next to that Dockerfile (BuildKit), which takes precedence. List at least .git, .env*, *.pem, *.key, node_modules and target. This keeps COPY . . from baking history and secrets into the image.
- **Breaks**: Prevents source history and secrets from being extracted after the image is distributed.
- **Applies when**: You build container images
- **Verify**: for each `docker build` / compose `build:` / CI build step, note the context path and Dockerfile, then check `<context>/.dockerignore` or `<Dockerfile>.dockerignore` for .git and .env entries (an ignore file in the Dockerfile's folder does nothing when the context is elsewhere); docker run --rm <image> ls -la /app/.git
- **Source**: CIS Docker Benchmark v1.6.0 4.10; NIST SP 800-190 4.1.4; Docker Docs: .dockerignore file

### HGIT-03 Cover env files, credentials and local config in .gitignore · default Must
- **Tags**: `all`
- **Do**: .gitignore includes .env*, *.pem, *.key, id_rsa*, *.tfstate, .aws/, credentials.json, kubeconfig and similar files. Provide a .env.example instead of real values.
- **Breaks**: Reduces accidental secret commits at the source.
- **Applies when**: All repositories
- **Verify**: grep -nE '\.env|\.pem|tfstate|kubeconfig' .gitignore ; git ls-files | grep -E '\.env$|\.pem$|tfstate'
- **Source**: OWASP Secrets Management Cheat Sheet

### HGIT-04 Run gitleaks / trufflehog in a local pre-commit hook · default Should
- **Tags**: `all`
- **Do**: The repository ships a .pre-commit-config.yaml that runs gitleaks git --staged (gitleaks protect in releases before v8.19) / trufflehog git, so developer machines scan the staged changes before each commit.
- **Breaks**: Catches secrets before they enter git history.
- **Applies when**: All repositories
- **Verify**: grep -nE 'gitleaks|trufflehog' .pre-commit-config.yaml
- **Source**: OWASP Secrets Management Cheat Sheet; gitleaks official documentation

### HGIT-05 Scan the full history for secrets in CI and block on findings · default Must
- **Tags**: `all`
- **Do**: CI on PRs and the default branch runs gitleaks/trufflehog, incrementally with --since-commit and periodically over the full history. The job fails when it finds a valid secret.
- **Breaks**: Finds leaks before merge even when the local hook is bypassed.
- **Applies when**: All repositories
- **Alibaba Cloud**: Codeup sensitive information detection
- **Self-hosted**: GitLab Secret Detection
- **Verify**: grep -rnE 'gitleaks|trufflehog' .github/workflows .gitlab-ci.yml
- **Source**: OWASP Secrets Management Cheat Sheet; OWASP Top 10 CI/CD Security Risks CICD-SEC-6

### HGIT-06 Enable GitHub secret scanning and push protection by default at the org level · default Must
- **Tags**: `all`
- **Do**: In the organization settings, enable secret scanning, push protection and validity checks for all repositories, including new ones. Bypasses require approval.
- **Breaks**: The platform blocks pushes of secrets in known formats and notifies you when one leaks.
- **Applies when**: You use GitHub
- **Verify**: gh api repos/<o>/<r> --jq '.security_and_analysis' ; gh api orgs/<org>/secret-scanning/alerts
- **Source**: GitHub Docs: About secret scanning; GitHub Docs: About push protection

### HGIT-07 Revoke and rotate leaked secrets first, then clean history · default Must
- **Tags**: `all`
- **Do**: When a secret is found in history, revoke and rotate it on the cloud or service side immediately and check its usage logs. Then rewrite history with git filter-repo, tell everyone with a clone to re-clone, and if needed ask the platform to purge cached views.
- **Breaks**: Deleting a file does not undo a leak; only revocation cuts off credentials that have already been copied.
- **Applies when**: A secret is found in a repository
- **AWS**: Delete the access key in IAM and check its usage in CloudTrail
- **GCP**: Delete the SA key and check Cloud Audit Logs
- **Alibaba Cloud**: Disable the AccessKey in RAM and check ActionTrail
- **Self-hosted**: git filter-repo --invert-paths --path <file>
- **Verify**: trufflehog git file://. --only-verified ; gitleaks detect --log-opts='--all'
- **Source**: OWASP Secrets Management Cheat Sheet; GitHub Docs: Removing sensitive data from a repository

### HGIT-08 Make repositories private by default and audit public ones regularly · default Must
- **Tags**: `team`
- **Do**: The organization forbids members from creating public repositories or changing visibility. Regularly list public/internal repositories and confirm each one still needs to be.
- **Breaks**: Prevents client source code and infrastructure configuration from being published by mistake.
- **Applies when**: You use GitHub/GitLab/Codeup
- **Alibaba Cloud**: Codeup repositories private by default, with public visibility restricted
- **Self-hosted**: Restrict visibility levels in GitLab
- **Verify**: gh repo list <org> --visibility public --limit 200 ; gh api orgs/<org> --jq '.members_can_create_public_repositories'
- **Source**: GitHub Docs: Setting repository visibility; OWASP Top 10 CI/CD Security Risks CICD-SEC-2

### HGIT-09 Enforce 2FA / SSO for the organization · default Must
- **Tags**: `team`
- **Do**: Enable Require two-factor authentication on the GitHub organization, and SAML SSO on Enterprise. Require 2FA for outside collaborators too.
- **Breaks**: A single leaked password does not give direct access to code and CI.
- **Applies when**: You use GitHub/GitLab/Codeup
- **Alibaba Cloud**: Enable two-step verification for the Alibaba Cloud DevOps organization / MFA on Alibaba Cloud accounts
- **Self-hosted**: GitLab Require 2FA
- **Verify**: gh api orgs/<org> --jq '.two_factor_requirement_enabled' ; gh api orgs/<org>/members?filter=2fa_disabled
- **Source**: GitHub Docs: Requiring two-factor authentication in your organization; OWASP Top 10 CI/CD Security Risks CICD-SEC-2

### HGIT-10 Use read-only, per-repository deploy keys; prefer short-lived GitHub App tokens · default Should
- **Tags**: `ci`, `team`
- **Do**: Deployment machines use only read-only deploy keys, one per repository. When cross-repository or write access is needed, use GitHub App installation tokens (short-lived, fine-grained), not personal PATs.
- **Breaks**: If a deployment machine is compromised, the attacker cannot write to the repository or access other repositories.
- **Applies when**: Servers or CI need to pull code
- **AWS**: Store the key in Secrets Manager
- **GCP**: Store the key in Secret Manager
- **Alibaba Cloud**: Store the key in KMS Secrets Manager
- **Verify**: gh api repos/<o>/<r>/keys --jq '.[] | [.title,.read_only]' ; gh api orgs/<org>/personal-access-tokens
- **Source**: GitHub Docs: Managing deploy keys; OWASP Top 10 CI/CD Security Risks CICD-SEC-2

### HGIT-11 Restrict fine-grained and classic PATs · default Should
- **Tags**: `team`
- **Do**: The organization policy requires approval and an expiry for fine-grained PATs, and restricts or disables classic PAT access to organization resources.
- **Breaks**: Reduces the impact of leaked long-lived, broad personal tokens.
- **Applies when**: You use GitHub
- **Verify**: gh api orgs/<org>/personal-access-token-requests ; check the policy on the organization's Personal access tokens settings page
- **Source**: GitHub Docs: Setting a personal access token policy for your organization

### HGIT-12 Give outside collaborators least privilege and review regularly · default Should
- **Tags**: `team`
- **Do**: Client staff and contractors are outside collaborators with the lowest role on only the repositories they need. Revoke access when they leave. Review members and team permissions quarterly.
- **Breaks**: Reduces code and CI risk from departed staff or compromised third-party accounts.
- **Applies when**: Repositories shared by several parties
- **Verify**: gh api orgs/<org>/outside_collaborators ; gh api repos/<o>/<r>/collaborators --jq '.[]|[.login,.role_name]'
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-2

### HGIT-13 Fork policy: no forks of private repos; approval before fork PR workflows run · default Should
- **Tags**: `team`, `ci`
- **Do**: The organization forbids forking private repositories. Public repositories set Require approval for all outside collaborators before fork PR workflows run, and fork PRs receive no secrets.
- **Breaks**: Prevents private code leaking through forks and fork PRs triggering pipelines that hold secrets.
- **Applies when**: You use GitHub
- **Verify**: gh api orgs/<org> --jq '.members_can_fork_private_repositories' ; gh api repos/<o>/<r>/actions/permissions/fork-pr-contributor-approval
- **Source**: GitHub Docs: Managing the forking policy for your organization; GitHub Docs: Approving workflow runs from public forks; OWASP Top 10 CI/CD Security Risks CICD-SEC-4

### HGIT-14 Sign commits and block unsigned merges to key branches · default Nice
- **Tags**: `team`
- **Do**: Enable Require signed commits in a ruleset. Developers sign with SSH/GPG or Sigstore gitsign.
- **Breaks**: Makes it harder to impersonate another committer and makes the audit trail more trustworthy.
- **Applies when**: You use GitHub/GitLab
- **Verify**: gh api repos/<o>/<r>/rulesets ; git log --show-signature -5
- **Source**: GitHub Docs: About commit signature verification

### HGIT-15 Keep plaintext credentials and tfstate out of IaC and config repositories · default Must
- **Tags**: `cloud`, `k8s`
- **Do**: Store Terraform state in an encrypted remote backend (S3 + DynamoDB lock / GCS / OSS) with restricted access. Manage secrets in kubeconfig and Helm values with SOPS, Sealed Secrets or an external secret manager.
- **Breaks**: Prevents cloud admin credentials and database passwords from being read straight out of the repository.
- **Applies when**: The repository contains infrastructure code
- **AWS**: S3 backend + SSE-KMS + bucket policy
- **GCP**: GCS backend + CMEK
- **Alibaba Cloud**: OSS backend + KMS encryption + TableStore lock
- **Self-hosted**: SOPS + age
- **Verify**: git ls-files | grep -E 'tfstate|kubeconfig|\.kube/config' ; grep -rnE 'password:|secret:' helm/ k8s/ | grep -v 'secretKeyRef'
- **Source**: OWASP Secrets Management Cheat Sheet; NIST SP 800-190 4.1.4

### HGIT-16 Check release artifacts for .git and source map leaks before packaging · default Should
- **Tags**: `public-web`, `dapp-frontend`
- **Do**: Do not publish source maps with frontend builds (or upload them only to the error-monitoring platform). Before publishing a zip/tar, list its contents and confirm there is no .git or .env.
- **Breaks**: Prevents source code and internal addresses leaking through source maps or packaging leftovers.
- **Applies when**: You publish a frontend or package deliverables
- **Verify**: tar -tf <pkg>.tgz | grep -E '\.git/|\.env|\.map$' ; curl -sI https://<host>/static/js/main.js.map
- **Source**: OWASP Web Security Testing Guide: Review Old Backup and Unreferenced Files (WSTG-CONF-04)

### HGIT-17 Set org-level defaults for Dependabot alerts and code security features · default Should
- **Tags**: `all`
- **Do**: An organization-level security configuration enables Dependabot alerts, secret scanning and push protection on all repositories by default, and new repositories inherit it.
- **Breaks**: Keeps new repositories from missing security scanning.
- **Applies when**: You use GitHub
- **Verify**: gh api orgs/<org>/code-security/configurations
- **Source**: GitHub Docs: About enabling security features at scale

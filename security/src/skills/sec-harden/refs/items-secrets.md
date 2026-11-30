# Secrets and credentials

Items `HKEY-01`…`HKEY-18`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HKEY-01 Store all runtime secrets in a managed secrets service, with per-service read access · default Must
- **Tags**: `all`
- **Do**: Keep database passwords, API keys, JWT signing keys and third-party tokens in Secrets Manager / Secret Manager / KMS Secrets Manager. Store each secret as its own resource, readable only by the matching service role.
- **Breaks**: Removes the leak surface of secrets scattered across config files, wikis and chat logs, and makes access auditable and revocable.
- **Applies when**: All projects
- **AWS**: AWS Secrets Manager or SSM Parameter Store SecureString (CMK-encrypted); resource policy/IAM scoping secretsmanager:GetSecretValue to specific ARNs
- **GCP**: Secret Manager, granting roles/secretmanager.secretAccessor per secret
- **Alibaba Cloud**: KMS Secrets Manager (generic secrets / RDS secrets / RAM secrets / ECS secrets)
- **Self-hosted**: HashiCorp Vault / OpenBao, or SOPS + age encrypted files with restricted decryption keys
- **Verify**: grep -rnE '(password|passwd|secret|api_key|token)\s*[:=]\s*["\x27][^"\x27]{8,}' --include=*.{yml,yaml,json,env,properties,toml,ts,js,py,go} .; aws secretsmanager list-secrets
- **Source**: OWASP Secrets Management Cheat Sheet; AWS Secrets Manager docs: Best practices; Google Cloud Secret Manager docs: Best practices; Alibaba Cloud KMS docs: Secrets Manager

### HKEY-02 Zero plaintext secrets in the repo and its history: pre-commit, CI scanning, push protection · default Must
- **Tags**: `all`
- **Do**: Install gitleaks/trufflehog pre-commit hooks on developer machines and run full scans (including history) in CI. Enable GitHub secret scanning push protection. Add .env, *.pem, *.key and SA JSON files to .gitignore.
- **Breaks**: Blocks the most common credential leak path: "secret committed to Git -> public repo or outsourcing handover leak".
- **Applies when**: All projects
- **Self-hosted**: gitleaks detect --log-opts='--all'; trufflehog git file://. --only-verified
- **Verify**: gitleaks detect --source . --log-opts='--all'; cat .gitignore | grep -E '\.env|\.pem|\.key'; git log --all --diff-filter=A --name-only | grep -E '\.env$|\.pem$|credentials'
- **Source**: OWASP Secrets Management Cheat Sheet; GitHub docs: Push protection for repositories

### HKEY-03 Keep secrets out of image layers, build args and artifacts · default Must
- **Tags**: `docker`, `ci`, `dapp-frontend`
- **Do**: Dockerfiles do not pass secrets via ARG/ENV/COPY; build-time private dependency credentials use BuildKit --mount=type=secret. Scan images for secrets in layers before release. Frontend build output never embeds server-side secrets.
- **Breaks**: Anyone who pulls the image (via leaked registry credentials or a public image) cannot extract secrets from docker history or layer files.
- **Applies when**: Uses container images or packaged artifacts
- **AWS**: Enable ECR enhanced scanning (Inspector)
- **GCP**: Artifact Analysis
- **Alibaba Cloud**: ACR Enterprise Edition security scanning
- **Self-hosted**: trivy image --scanners secret IMAGE
- **Verify**: grep -nE '^(ARG|ENV).*(KEY|SECRET|TOKEN|PASSWORD)' Dockerfile*; docker history --no-trunc IMAGE | grep -iE 'secret|token|password'; trivy image --scanners secret IMAGE
- **Source**: OWASP Secrets Management Cheat Sheet; Docker docs: Build secrets

### HKEY-04 Fetch secrets from the secrets service at runtime; avoid plaintext environment variables · default Should
- **Tags**: `all`
- **Do**: Prefer having the application read secrets at startup through the SDK, or from in-memory files mounted by the CSI Secrets Store. If environment variables are required, have the platform inject them (ECS secrets / Cloud Run secret references); never write plaintext values in task definitions, compose files or K8s manifests.
- **Breaks**: Lowers the risk of /proc/*/environ, crash dumps, docker inspect or debug endpoints leaking every secret.
- **Applies when**: All runtime services
- **AWS**: ECS task definition secrets.valueFrom referencing a Secrets Manager ARN; on EKS, Secrets Store CSI Driver + ASCP
- **GCP**: Cloud Run --set-secrets; GKE Secret Manager add-on / CSI
- **Alibaba Cloud**: On ACK, sync from KMS Secrets Manager with ack-secret-manager or the CSI plugin
- **Self-hosted**: Vault Agent rendering to tmpfs files; enable etcd encryption for K8s Secrets (EncryptionConfiguration + KMS provider)
- **Verify**: grep -rnE 'environment:|env:' -A5 docker-compose*.yml k8s/ | grep -iE 'password|secret|key'; docker inspect CONTAINER --format '{{.Config.Env}}'
- **Source**: OWASP Secrets Management Cheat Sheet; Kubernetes docs: Encrypting Confidential Data at Rest; CIS Google Cloud Platform Foundation Benchmark v4.0.0

### HKEY-05 Redact secrets and tokens in logs, errors and traces · default Must
- **Tags**: `all`
- **Do**: Configure field-level redaction in the logging framework (Authorization, Cookie, password, private_key, mnemonic). Never log whole config objects or request headers. Enable sensitive-field filtering in APM/Sentry.
- **Breaks**: Stops the logging platform, which usually has wider access, from becoming a secret leak source.
- **Applies when**: All projects
- **AWS**: CloudWatch Logs data protection policy to detect and mask credentials
- **GCP**: Sensitive Data Protection scanning of logs
- **Alibaba Cloud**: SLS data masking
- **Self-hosted**: Add regex redaction in the log pipeline (Fluent Bit/Vector)
- **Verify**: grep -rnE 'log.*(password|secret|token|privateKey|mnemonic)' src/; grep -rn 'console.log(process.env' src/
- **Source**: OWASP Secrets Management Cheat Sheet; OWASP Logging Cheat Sheet

### HKEY-06 Use KMS envelope encryption for data at rest and sensitive application fields · default Should
- **Tags**: `pii`, `payments`, `custody`, `cloud`
- **Do**: Encrypt databases, disks, object storage and backups with customer-managed keys (CMK). Envelope-encrypt sensitive application fields with KMS GenerateDataKey, and keep data keys only in memory.
- **Breaks**: Stolen disk snapshots, backups or database files cannot be decrypted, and disabling the KMS key stops the damage in one step.
- **Applies when**: Stores sensitive data
- **AWS**: KMS CMK + EBS encryption by default, RDS/S3 SSE-KMS; AWS Encryption SDK
- **GCP**: CMEK (Cloud KMS) for GCS/Cloud SQL/BigQuery; Tink envelope encryption
- **Alibaba Cloud**: KMS customer master keys for OSS/RDS/cloud disk encryption; KMS GenerateDataKey
- **Self-hosted**: Vault Transit engine for envelope encryption; LUKS disk encryption
- **Verify**: aws ec2 get-ebs-encryption-by-default; aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,StorageEncrypted,KmsKeyId]'
- **Source**: NIST SP 800-57 Part 1 Rev. 5; CIS AWS Foundations Benchmark v3.0.0 2.2.1; CIS AWS Foundations Benchmark v3.0.0 2.3.1; AWS KMS docs: Envelope encryption

### HKEY-07 Enable automatic KMS key rotation, split keys by purpose, restrict key administration · default Should
- **Tags**: `cloud`
- **Do**: Enable automatic rotation on symmetric CMKs. Use different keys for different data domains and environments. Separate key administrators from key users in the key policy, and deny kms:ScheduleKeyDeletion / PutKeyPolicy to application roles.
- **Breaks**: Limits the impact of one leaked or misused key, and stops an attacker from deleting keys for ransom-style damage.
- **Applies when**: Uses KMS
- **AWS**: aws kms enable-key-rotation; key policy separating Administrators from Users
- **GCP**: Cloud KMS rotation period ≤ 90 days; keep roles/cloudkms.admin separate from cryptoKeyEncrypterDecrypter
- **Alibaba Cloud**: Enable automatic rotation on KMS keys
- **Self-hosted**: Vault Transit key auto_rotate_period
- **Verify**: aws kms get-key-rotation-status --key-id X; gcloud kms keys list --keyring R --location L --format='value(name,rotationPeriod)'
- **Source**: CIS AWS Foundations Benchmark v3.0.0 3.6; CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.10; NIST SP 800-57 Part 1 Rev. 5 (cryptoperiods and separation of duties)

### HKEY-08 Rotate database and third-party credentials automatically · default Should
- **Tags**: `postgres`, `mysql`, `api`
- **Do**: Rotate database passwords on a schedule through managed rotation (Secrets Manager rotation Lambda / RDS-managed master password / KMS Secrets Manager RDS secrets). The application reads the latest value from the secrets service each time, so rotation causes no downtime.
- **Breaks**: Shortens the lifetime of leaked credentials; a leak can be contained by rotating immediately.
- **Applies when**: Uses a database or long-lived third-party API keys
- **AWS**: RDS manage-master-user-password; Secrets Manager rotation schedule
- **GCP**: Secret Manager rotation notifications + Cloud Functions to perform rotation
- **Alibaba Cloud**: Automatic rotation of RDS secrets in KMS Secrets Manager
- **Self-hosted**: Vault database secrets engine rotating root and static roles
- **Verify**: aws secretsmanager describe-secret --secret-id X --query 'RotationEnabled'; aws rds describe-db-instances --query 'DBInstances[].MasterUserSecret'
- **Source**: OWASP Secrets Management Cheat Sheet (Rotation); AWS Secrets Manager docs: Rotate secrets; Alibaba Cloud KMS docs: RDS secrets

### HKEY-09 Prefer short-lived or dynamic credentials over static database passwords · default Nice
- **Tags**: `postgres`, `mysql`
- **Do**: Applications connect to the database with IAM database authentication (RDS IAM auth, Cloud SQL IAM database authentication) or Vault dynamic credentials. Each instance gets its own account valid for minutes to hours.
- **Breaks**: Captured credentials expire quickly, and each credential traces back to a specific instance.
- **Applies when**: Uses PostgreSQL/MySQL
- **AWS**: RDS/Aurora IAM database authentication (rds-db:connect); RDS Proxy + IAM
- **GCP**: Cloud SQL IAM database authentication + Cloud SQL Auth Proxy --auto-iam-authn
- **Alibaba Cloud**: PolarDB/RDS with dynamic RDS secrets from KMS Secrets Manager
- **Self-hosted**: Vault database secrets engine dynamic roles (default_ttl=1h)
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].IAMDatabaseAuthenticationEnabled'; gcloud sql instances describe X --format='value(settings.databaseFlags)' | grep iam_authentication
- **Source**: AWS RDS docs: IAM database authentication; Google Cloud SQL docs: IAM database authentication; HashiCorp Vault docs: Database secrets engine

### HKEY-10 Write and rehearse a secret-leak response runbook · default Must
- **Tags**: `all`, `team`
- **Do**: Write a runbook: detect leak -> revoke or rotate immediately -> review usage in audit logs -> assess impact -> clean Git history (a supplement only; revocation comes first). Name an owner and rotation steps for each secret type (cloud access keys, DB, third-party, on-chain private keys). Rehearse yearly.
- **Breaks**: Cuts post-leak response from hours of improvisation to minutes, limiting the attacker's window.
- **Applies when**: All projects
- **AWS**: aws iam update-access-key --status Inactive; revoke older instance role sessions with AWSRevokeOlderSessions
- **GCP**: gcloud iam service-accounts keys disable; disable the SA
- **Alibaba Cloud**: Disable the AccessKey in RAM; link with Security Center AccessKey leak alerts
- **Self-hosted**: vault lease revoke -prefix
- **Verify**: Check the repo/docs for a SECURITY.md or incident runbook that lists the rotation commands and owner for each secret type
- **Source**: OWASP Secrets Management Cheat Sheet (Incident Response); NIST SP 800-57 Part 1 Rev. 5 (compromise recovery); AWS IAM docs: Revoking IAM role temporary security credentials

### HKEY-11 Presigned URLs: short expiry, narrow scope, least-privilege signing identity · default Should
- **Tags**: `object-storage`
- **Do**: Set upload/download presigned URL expiry to 5-15 minutes depending on the use case. Restrict to a specific object key, Content-Type and size (POST policy). The signing role can access only the matching prefix.
- **Breaks**: A forwarded or leaked URL expires quickly and cannot be used to overwrite or read other objects.
- **Applies when**: Uses S3/GCS/OSS presigned URLs
- **AWS**: ExpiresIn ≤ 900; the s3:signatureAge condition can enforce limits; content-length-range in presigned POST
- **GCP**: Set a short expiration on V4 signed URLs
- **Alibaba Cloud**: Set a short Expires on OSS signed URLs and sign with STS temporary credentials
- **Self-hosted**: Set short expiry on MinIO presigned URLs as well
- **Verify**: grep -rnE 'ExpiresIn|expiresIn|expires_in|getSignedUrl|generate_presigned_url|signUrl' src/ and check the values
- **Source**: AWS S3 docs: Sharing objects with presigned URLs; Google Cloud Storage docs: Signed URLs; Alibaba Cloud OSS docs: Use signed URLs

### HKEY-12 Use managed TLS certificates with auto-renewal; keep private keys out of app repos · default Should
- **Tags**: `public-web`, `api`
- **Do**: Use ACM / Certificate Manager / Alibaba Cloud SSL Certificates Service, or cert-manager + ACME, for automatic renewal. Never commit certificate private keys. Remove expired certificates and monitor expiry.
- **Breaks**: Prevents man-in-the-middle attacks from leaked certificate keys, and outages or downgrade bypasses from expired certificates.
- **Applies when**: Serves HTTPS / mTLS
- **AWS**: ACM-managed certificates (private key not exportable); delete expired certificates from IAM
- **GCP**: Certificate Manager / Google-managed SSL certificates
- **Alibaba Cloud**: Certificate Management Service; managed certificates on SLB/ALB
- **Self-hosted**: Auto-renew with cert-manager or certbot; private key permissions 0600
- **Verify**: git ls-files | grep -E '\.(pem|key|p12|pfx)$'; aws iam list-server-certificates; openssl s_client -connect host:443 | openssl x509 -noout -enddate
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.19; NIST SP 800-57 Part 1 Rev. 5

### HKEY-13 Local .env handling: dev-only credentials, templates, never share prod values · default Must
- **Tags**: `all`, `team`
- **Do**: The repo holds only .env.example with no real values. Developers use their own short-lived dev-account credentials, or pull dev secrets via 1Password/Doppler/SOPS. Nobody can obtain production secrets locally.
- **Breaks**: A stolen or infected developer laptop does not leak production credentials, and contractor offboarding does not require mass rotation.
- **Applies when**: All projects
- **AWS**: aws sso login to get short-lived dev-account credentials
- **GCP**: gcloud auth application-default login using a personal identity
- **Alibaba Cloud**: Alibaba Cloud CLI with CloudSSO short-lived credentials
- **Self-hosted**: sops -d secrets.dev.enc.yaml; direnv + 1Password CLI op run
- **Verify**: git ls-files | grep -E '(^|/)\.env($|\.)' | grep -v example; compare .env.example against production secret names and confirm dev values differ
- **Source**: OWASP Secrets Management Cheat Sheet

### HKEY-14 Isolate CI secrets by environment; prod secrets visible only to protected branches/environments · default Must
- **Tags**: `ci`
- **Do**: Use CI environment secrets with required approvers, so PR and fork builds cannot read production secrets. Replace CI secrets with OIDC where possible (see HIAM-06).
- **Breaks**: Blocks the chain "malicious PR / poisoned dependency reads production secrets in CI".
- **Applies when**: Uses CI/CD
- **Self-hosted**: GitHub Environments required reviewers; GitLab protected variables + protected branches
- **Verify**: Check .github/workflows for pull_request_target jobs that check out PR code and can access secrets; gh api repos/:owner/:repo/environments
- **Source**: OWASP Secrets Management Cheat Sheet (CI/CD); GitHub docs: Security hardening for GitHub Actions

### HKEY-15 Audit secret access and alert on unusual reads · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Enable data access logs on the secrets service. Alert when production secrets are read by unexpected principals, in bulk, or outside working hours.
- **Breaks**: Detects a stolen identity bulk-exporting secrets in time.
- **Applies when**: Uses a managed secrets service
- **AWS**: CloudTrail records GetSecretValue/Decrypt; EventBridge/GuardDuty alerts
- **GCP**: Secret Manager / Cloud KMS Data Access audit logs
- **Alibaba Cloud**: ActionTrail records KMS GetSecretValue
- **Self-hosted**: Vault audit device writing to centralized logs
- **Verify**: gcloud projects get-iam-policy P --format=json | jq '.auditConfigs'; vault audit list
- **Source**: OWASP Secrets Management Cheat Sheet (Auditing); Google Cloud docs: Secret Manager audit logging

### HKEY-16 Classify secrets and register their lifecycle (creation, distribution, use period, destruction) · default Should
- **Tags**: `all`, `team`
- **Do**: Keep a secrets inventory: purpose, location, owner, cryptoperiod, rotation method and destruction method. On project handover or decommissioning, revoke each entry on the list.
- **Breaks**: Prevents valid credentials that nobody knows about from lingering after an outsourcing handover or project shutdown.
- **Applies when**: All projects (especially outsourced deliveries)
- **AWS**: Secrets Manager tags owner/rotation
- **GCP**: Secret Manager labels + annotations
- **Alibaba Cloud**: KMS Secrets Manager tags
- **Self-hosted**: Vault metadata / inventory sheet
- **Verify**: Check the delivery docs for a secrets inventory; aws secretsmanager list-secrets --query 'SecretList[].[Name,Tags,LastAccessedDate]'
- **Source**: NIST SP 800-57 Part 1 Rev. 5（key states and lifecycle）; OWASP Secrets Management Cheat Sheet

### HKEY-17 Sign JWTs/sessions with asymmetric keys and support multi-key rotation · default Nice
- **Tags**: `api`, `public-web`
- **Do**: Keep the signing private key in KMS or a secrets service. Publish a JWKS that supports multiple keys by kid, and rotate regularly. Do not use a hardcoded HS256 shared secret.
- **Breaks**: A leaked signing key can be rotated smoothly, and services holding a shared secret can no longer forge tokens.
- **Applies when**: Runs its own authentication / issues JWTs
- **AWS**: KMS asymmetric RSA/ECC key Sign
- **GCP**: Cloud KMS asymmetric signing key
- **Alibaba Cloud**: KMS asymmetric key AsymmetricSign
- **Self-hosted**: Vault Transit signing
- **Verify**: grep -rnE 'jwt\.sign\(|HS256|JWT_SECRET' src/
- **Source**: OWASP Secrets Management Cheat Sheet; NIST SP 800-57 Part 1 Rev. 5

### HKEY-18 Treat Terraform state and deploy tool caches as sensitive data · default Should
- **Tags**: `cloud`, `k8s`
- **Do**: Store tfstate in an encrypted remote backend (S3+KMS+DynamoDB lock / GCS CMEK / OSS+KMS) with restricted access. Mark sensitive variables as sensitive. Never commit *.tfstate, .terraform/ or kubeconfig.
- **Breaks**: Prevents someone from obtaining every infrastructure secret at once from a state file or kubeconfig.
- **Applies when**: Uses IaC
- **AWS**: S3 backend with SSE-KMS, versioning and Block Public Access
- **GCP**: GCS backend with CMEK + uniform bucket-level access
- **Alibaba Cloud**: OSS backend + KMS encryption + TableStore lock
- **Verify**: git ls-files | grep -E '\.tfstate|kubeconfig|\.terraform/'; grep -rn 'backend "' terraform/
- **Source**: HashiCorp Terraform docs: Sensitive data in state; OWASP Secrets Management Cheat Sheet

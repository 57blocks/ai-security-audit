# Cloud IAM and least privilege

Items `HIAM-01`…`HIAM-21`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HIAM-01 Give each service or job its own runtime identity; never share one privileged role · default Must
- **Tags**: `cloud`
- **Do**: Give every service, every class of CI job and every scheduled job its own role or service account. Each policy lists only the Actions the service actually calls and the specific resource ARNs, never "*". Build runners and production applications never share an instance role.
- **Breaks**: If one container or runner is compromised, its credentials can only touch its own resources and cannot be used to take over the whole account laterally.
- **Applies when**: All cloud projects
- **AWS**: A separate IAM Role per ECS Task/Lambda/EC2; policy Resource scoped to exact ARNs; use IAM Access Analyzer policy generation to build a least-privilege policy from CloudTrail
- **GCP**: A separate user-managed service account per workload; grant predefined roles at resource level (bucket/topic/secret) instead of project-level Editor
- **Alibaba Cloud**: A separate RAM role per application; custom policy Resource scoped down to acs:oss:*:*:bucket/xxx level
- **Self-hosted**: A separate system user and separate database/middleware account per service; do not share root or admin
- **Verify**: grep -rnE '"Action"\s*:\s*"\*"|"Resource"\s*:\s*"\*"|roles/(owner|editor)|AdministratorAccess|AliyunFullAccess' infra/ terraform/ ; aws iam list-entities-for-policy --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
- **Source**: AWS IAM docs: Security best practices in IAM (Apply least-privilege permissions); Google Cloud IAM docs: Use IAM securely; Alibaba Cloud RAM docs: Security best practices; CIS AWS Foundations Benchmark v3.0.0 1.16

### HIAM-02 Do not attach full-admin policies to workloads or everyday users · default Must
- **Tags**: `cloud`
- **Do**: Do not attach AdministratorAccess / roles/owner / roles/editor / AdministratorAccess (Alibaba Cloud) to any application role, CI role or service account. Obtain admin rights only through approved, temporary elevation (break-glass).
- **Breaks**: One stolen credential no longer means losing the whole cloud account.
- **Applies when**: All cloud projects
- **AWS**: Audit and remove customer-managed policies with "Effect":"Allow","Action":"*","Resource":"*"; use IAM Identity Center permission sets with session duration limits
- **GCP**: Do not grant basic or admin roles such as roles/owner, roles/editor or roles/iam.securityAdmin to service accounts
- **Alibaba Cloud**: Do not grant AdministratorAccess to RAM roles or users; perform admin operations through CloudSSO access configurations
- **Verify**: aws iam list-policies --scope Local, then run get-policy-version on each one and check for Action:*; gcloud projects get-iam-policy PROJECT --flatten='bindings[].members' --filter='bindings.role:(roles/owner OR roles/editor) AND bindings.members:serviceAccount'
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.16; CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.5; CIS Alibaba Cloud Foundation Benchmark v2.0.0

### HIAM-03 Get credentials from instance or task roles; keep no long-lived access keys on machines · default Must
- **Tags**: `cloud`
- **Do**: EC2/ECS/Lambda, GCE and Alibaba Cloud ECS get auto-rotated temporary credentials from the metadata service. No ~/.aws/credentials, SA JSON key or Alibaba Cloud AccessKey config file exists on the machine.
- **Breaks**: An attacker who compromises the host gets no long-lived access key to use offline; the credentials expire on their own.
- **Applies when**: All projects running on cloud hosts or containers
- **AWS**: EC2 Instance Profile、ECS Task Role、Lambda Execution Role
- **GCP**: Attach a dedicated service account to the VM (not the default Compute SA); set access scope to cloud-platform and control permissions with IAM
- **Alibaba Cloud**: ECS instance RAM role; SDK uses EcsRamRole / the default credential chain
- **Self-hosted**: If a VPS must use an access key, exchange it for short-lived credentials via AWS IAM Roles Anywhere / external OIDC, or at minimum use a dedicated least-privilege key and rotate it regularly
- **Verify**: grep -rnE 'AKIA[0-9A-Z]{16}|LTAI[0-9A-Za-z]{12,}|"type":\s*"service_account"' . ; on the host: ls ~/.aws/credentials ~/.alibabacloud/ ~/.config/gcloud/
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.18; AWS IAM docs: Security best practices in IAM (Require workloads to use temporary credentials); Alibaba Cloud RAM docs: Security best practices

### HIAM-04 Enforce IMDSv2 with hop limit 1 to block container access to instance metadata · default Must
- **Tags**: `cloud`, `docker`, `k8s`, `ci`, `untrusted-code`
- **Do**: Set HttpTokens=required and HttpPutResponseHopLimit=1 on every EC2 instance so containers (one extra hop) cannot get a token. Containers that need cloud permissions use Task Role/IRSA/Pod Identity, not the node role. Set HttpEndpoint=disabled on instances that do not need metadata.
- **Breaks**: Cuts the chain "container escape/SSRF -> 169.254.169.254 -> instance role credentials" (the core step in this audit incident).
- **Applies when**: Uses cloud hosts, or runs containers or CI runners on cloud hosts
- **AWS**: aws ec2 modify-instance-metadata-options --http-tokens required --http-put-response-hop-limit 1; Launch Template MetadataOptions; account-level ec2 modify-instance-metadata-defaults; SCP denying ec2:RunInstances when ec2:MetadataHttpTokens != required
- **GCP**: GCE metadata needs only the Metadata-Flavor header and has no token mechanism: on GKE enable Workload Identity (the GKE metadata server hides the node SA); for containers on GCE, use iptables to drop traffic from the container subnet to 169.254.169.254
- **Alibaba Cloud**: ModifyInstanceMetadataOptions --HttpTokens required (hardened mode); --HttpEndpoint disabled when unused; note that Windows instances do not support hardened mode
- **Self-hosted**: On self-hosted runner hosts, DROP outbound traffic from docker0 and other container subnets to 169.254.169.254 in host iptables/nftables
- **Verify**: aws ec2 describe-instances --query 'Reservations[].Instances[].[InstanceId,MetadataOptions.HttpTokens,MetadataOptions.HttpPutResponseHopLimit]'; inside a container, curl -s -m 2 http://169.254.169.254/latest/meta-data/ should fail; grep -rn 'http_tokens\|HttpTokens\|hop_limit' terraform/
- **Related**: HCTR-10, HNET-08, HUNT-14 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS AWS Foundations Benchmark v3.0.0 5.6; AWS Security Hub control EC2.8; AWS EC2 docs: Configure the instance metadata options; Alibaba Cloud ECS API docs: ModifyInstanceMetadataOptions

### HIAM-05 Use pod-level workload identity in Kubernetes; pods must not inherit the node role · default Must
- **Tags**: `k8s`
- **Do**: Use EKS Pod Identity or IRSA on EKS, Workload Identity Federation for GKE on GKE, and RRSA on ACK, mapping each ServiceAccount to its own cloud role. The node role keeps only the permissions needed for image pulls, CNI and logging.
- **Breaks**: A compromised pod gets only that pod's permissions, not the cloud permissions of the whole node or cluster.
- **Applies when**: Uses managed Kubernetes such as EKS/GKE/ACK
- **AWS**: EKS Pod Identity Agent + aws eks create-pod-identity-association, or IRSA (OIDC provider + eks.amazonaws.com/role-arn annotation); node IMDS hop limit=1
- **GCP**: Enable --workload-pool=PROJECT.svc.id.goog on the cluster and --workload-metadata=GKE_METADATA on node pools; bind the KSA to roles/iam.workloadIdentityUser
- **Alibaba Cloud**: Enable RRSA on the ACK cluster, bind a RAM role via ServiceAccount annotation, and restrict the trust policy oidc:sub to system:serviceaccount:ns:sa
- **Self-hosted**: On self-managed K8s, issue short-lived identities with SPIFFE/SPIRE or Vault Kubernetes auth
- **Verify**: kubectl get sa -A -o yaml | grep -E 'eks.amazonaws.com/role-arn|iam.gke.io/gcp-service-account|pod-identity'; aws eks list-pod-identity-associations --cluster-name X; gcloud container node-pools describe --format='value(config.workloadMetadataConfig.mode)'
- **Source**: AWS EKS docs: EKS Pod Identity / IAM roles for service accounts; Google Cloud GKE docs: Workload Identity Federation for GKE; Alibaba Cloud ACK docs: Use RRSA to configure RAM permissions for a ServiceAccount

### HIAM-06 Use OIDC federation in CI/CD for short-lived credentials; remove long-lived cloud keys · default Must
- **Tags**: `ci`
- **Do**: GitHub Actions/GitLab CI exchange an OIDC token with the cloud STS for 15-60 minute credentials, with the trust policy restricted to repository and branch/environment (the sub claim). CI variables no longer hold AWS_ACCESS_KEY_ID, GCP SA JSON or Alibaba Cloud access keys.
- **Breaks**: A leaked CI variable or a fork PR stealing secrets yields no long-lived cloud credential; the sub restriction stops other repositories or branches from assuming the role.
- **Applies when**: Uses hosted CI to deploy to the cloud
- **AWS**: IAM OIDC provider token.actions.githubusercontent.com; trust policy Condition StringEquals token.actions.githubusercontent.com:sub = repo:org/repo:environment:prod
- **GCP**: Workload Identity Federation pool + provider; attribute-condition restricting assertion.repository and assertion.ref
- **Alibaba Cloud**: RAM OIDC identity provider + AssumeRoleWithOIDC, with a condition restricting oidc:sub
- **Self-hosted**: Self-hosted runners also use OIDC or Vault JWT auth; store no static credentials on runner hosts
- **Verify**: grep -rnE 'AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|GOOGLE_CREDENTIALS|ALIBABA_CLOUD_ACCESS_KEY' .github/ .gitlab-ci.yml; grep -rn 'id-token: write' .github/workflows; check that the trust policy has a sub condition and no wildcard repo:org/*
- **Source**: AWS IAM docs: Create a role for OpenID Connect federation; Google Cloud IAM docs: Workload Identity Federation with deployment pipelines; Alibaba Cloud RAM docs: OIDC-based role SSO

### HIAM-07 Split CI registry credentials: builds pull read-only; only release jobs push, to specific repositories · default Must
- **Tags**: `ci`, `docker`
- **Do**: Build and test jobs get only read permissions such as ecr:BatchGetImage. Push permission goes to a separate release role scoped to specific repository ARNs. Runners fetch tokens dynamically with a credential helper and keep no long-lived auth in ~/.docker/config.json.
- **Breaks**: A compromised runner cannot poison the production image registry (supply-chain attack); any Docker credentials it holds are read-only.
- **Applies when**: Uses a container image registry (ECR/Artifact Registry/ACR)
- **AWS**: ECR read-only: AmazonEC2ContainerRegistryReadOnly or a custom policy scoped to ARNs; push role scoped to arn:aws:ecr:region:acct:repository/app; runners use amazon-ecr-credential-helper; enable tag immutability on repositories
- **GCP**: Grant roles/artifactregistry.reader at repository level; only the release SA has roles/artifactregistry.writer; use the gcloud auth configure-docker credential helper
- **Alibaba Cloud**: ACR Enterprise Edition: authorize by namespace/repository, build accounts read-only; use temporary login tokens (GetAuthorizationToken) instead of a fixed password
- **Self-hosted**: Harbor robot accounts with per-project pull/push permissions and an expiry time
- **Verify**: On the runner, cat ~/.docker/config.json and check auths for static base64 credentials; aws ecr describe-repositories --query 'repositories[].[repositoryName,imageTagMutability]'; check whether the CI role policy contains ecr:PutImage
- **Source**: AWS ECR docs: Private repository policies / Amazon ECR managed policies; Google Cloud Artifact Registry docs: Access control with IAM; AWS IAM docs: Security best practices in IAM

### HIAM-08 Isolate dev/staging/prod in separate accounts or projects; keep prod credentials out of non-prod · default Must
- **Tags**: `cloud`, `signer`
- **Do**: Use AWS Organizations multi-account, GCP folders plus projects, or Alibaba Cloud Resource Directory member accounts. Production, non-production, CI/build, log audit and on-chain signing each get their own account. Cross-environment access happens only through explicit AssumeRole.
- **Breaks**: A compromised dev or build environment cannot reach production data and keys directly; the account boundary limits the blast radius.
- **Applies when**: All cloud projects with a production environment
- **AWS**: AWS Organizations + Control Tower, with separate prod/staging/dev/shared-ci/log-archive/security accounts
- **GCP**: Organization -> Folder (prod/nonprod) -> Project, with one project per environment
- **Alibaba Cloud**: Resource Directory with multiple member accounts, one per environment
- **Self-hosted**: Use different hosts/VPCs, different credentials and different SSH CAs per environment
- **Verify**: aws organizations list-accounts; gcloud projects list --filter='parent.id=FOLDER'; grep config files to check whether the prod account id/project id appears in dev config
- **Source**: AWS Security Reference Architecture / Organizing Your AWS Environment Using Multiple Accounts; Google Cloud docs: Enterprise foundations blueprint; Alibaba Cloud Resource Directory docs

### HIAM-09 Organization guardrails: SCPs / org policies / control policies deny high-risk actions · default Should
- **Tags**: `cloud`
- **Do**: At the organization level, deny: disabling CloudTrail/audit, leaving the organization, creating IAM user access keys, unapproved regions, launching instances without enforced IMDSv2, public buckets and similar. Guardrails also bind administrators inside the account.
- **Breaks**: Even with high privileges inside an account, an attacker cannot disable auditing, create persistent access keys or expose data publicly.
- **Applies when**: Uses a multi-account / organization structure
- **AWS**: SCP: Deny cloudtrail:StopLogging/DeleteTrail, organizations:LeaveOrganization, iam:CreateAccessKey (break-glass exception), ec2:RunInstances with condition ec2:MetadataHttpTokens != required; restrict regions with aws:RequestedRegion
- **GCP**: Org policies: iam.disableServiceAccountKeyCreation, iam.automaticIamGrantsForDefaultServiceAccounts, storage.publicAccessPrevention, sql.restrictPublicIp, gcp.resourceLocations
- **Alibaba Cloud**: Resource Directory control policies denying actiontrail:DeleteTrail/StopLogging, ram:CreateAccessKey and similar
- **Verify**: aws organizations list-policies --filter SERVICE_CONTROL_POLICY; gcloud org-policies list --organization=ORG_ID; Alibaba Cloud console: Resource Directory -> Control Policies
- **Source**: AWS Organizations docs: Service control policies (SCPs); Google Cloud docs: Organization policy constraints; Alibaba Cloud Resource Directory docs: Control policies

### HIAM-10 Use permissions boundaries to prevent self-service privilege escalation · default Should
- **Tags**: `cloud`, `ci`
- **Do**: When developers or automation can create roles, require every new role to carry a Permissions Boundary and deny changes to or removal of the boundary itself. This stops anyone from creating a role more powerful than their own.
- **Breaks**: Blocks the escalation chain "stolen identity with iam:CreateRole/AttachRolePolicy -> self-made admin role".
- **Applies when**: Has pipelines or teams that create IAM roles self-service
- **AWS**: iam:PermissionsBoundary condition key: Deny iam:CreateRole unless the specified boundary is attached; Deny iam:DeleteRolePermissionsBoundary
- **GCP**: Do not grant roles/iam.roleAdmin / setIamPolicy to workloads; use IAM Deny policies and Principal Access Boundary
- **Alibaba Cloud**: Grant ram:CreateRole/AttachPolicyToRole only to a few admin identities
- **Verify**: grep -rn 'permissions_boundary\|PermissionsBoundary' terraform/; aws iam get-role --role-name X --query Role.PermissionsBoundary
- **Source**: AWS IAM docs: Permissions boundaries for IAM entities; Google Cloud IAM docs: Deny policies

### HIAM-11 Root / main account: no access keys, hardware MFA, used only for rare tasks · default Must
- **Tags**: `cloud`, `team`
- **Do**: Delete all access keys on the AWS root / Alibaba Cloud main account and enable MFA (hardware or phishing-resistant preferred). Do daily administration through SSO identities. Alert on root logins.
- **Breaks**: Prevents an unrecoverable full-account takeover from theft of the highest-privilege credential.
- **Applies when**: All cloud accounts
- **AWS**: Check the IAM credential report for root access_key_1_active=false; hardware MFA on root; EventBridge rule watching root ConsoleLogin
- **GCP**: Enable 2SV/security keys on super admin accounts; keep organization admin accounts separate from daily accounts
- **Alibaba Cloud**: Delete access keys on the main account and enable MFA; use RAM users/CloudSSO day to day
- **Verify**: aws iam get-account-summary --query 'SummaryMap.AccountAccessKeysPresent' (should be 0); aws iam generate-credential-report
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.4; CIS AWS Foundations Benchmark v3.0.0 1.5; CIS AWS Foundations Benchmark v3.0.0 1.6; CIS Alibaba Cloud Foundation Benchmark v2.0.0; Alibaba Cloud RAM docs: Security best practices

### HIAM-12 People sign in via SSO + MFA; no personal IAM users or long-lived keys · default Must
- **Tags**: `cloud`, `team`
- **Do**: People sign in through IAM Identity Center / Cloud Identity / Alibaba Cloud CloudSSO, and the CLI uses short-lived sessions (aws sso login, gcloud auth login). Where an IAM user is unavoidable, grant permissions only through groups and enable MFA.
- **Breaks**: After an employee leaves, a laptop is stolen or someone is phished, there is no long-lived personal access key to abuse.
- **Applies when**: All cloud projects
- **AWS**: IAM Identity Center permission sets; IAM users get permissions only via groups; enforce MFA for console users
- **GCP**: Cloud Identity/Workspace accounts with 2SV; no personal Gmail accounts
- **Alibaba Cloud**: CloudSSO or RAM role SSO; enable MFA for RAM users
- **Self-hosted**: SSH uses short-lived certificates (SSH CA / Teleport / cloud SSM Session Manager), not shared private keys
- **Verify**: aws iam list-users; aws iam list-access-keys --user-name X; check the credential report for users with password_enabled=true and mfa_active=false
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.10; CIS AWS Foundations Benchmark v3.0.0 1.15; CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.1; CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.2; AWS IAM docs: Security best practices in IAM (Require human users to use federation)

### HIAM-13 Disable GCP service account key creation and strip default service account grants · default Must
- **Tags**: `gcp`
- **Do**: Enforce iam.disableServiceAccountKeyCreation (or iam.managed.disableServiceAccountKeyCreation) at the organization level. Delete existing user-managed keys or move them to Workload Identity Federation. Stop the default Compute SA from automatically getting Editor.
- **Breaks**: Removes the most common source of long-lived GCP credential leaks (SA JSON keys committed to repositories or baked into images).
- **Applies when**: Uses GCP
- **GCP**: Org policies iam.disableServiceAccountKeyCreation, iam.disableServiceAccountKeyUpload, iam.automaticIamGrantsForDefaultServiceAccounts; VMs do not use the default SA
- **Verify**: gcloud iam service-accounts keys list --iam-account=SA --managed-by=user; gcloud compute instances list --format='value(name,serviceAccounts[].email)' | grep compute@developer
- **Source**: CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.4; CIS Google Cloud Platform Foundation Benchmark v4.0.0 4.1; CIS Google Cloud Platform Foundation Benchmark v4.0.0 4.2; Google Cloud IAM docs: Best practices for managing service account keys; Google Cloud docs: Organization policy constraints

### HIAM-14 Do not grant service account impersonation (Service Account User / Token Creator) at project level · default Should
- **Tags**: `cloud`
- **Do**: Grant roles/iam.serviceAccountUser and roles/iam.serviceAccountTokenCreator only on individual service account resources, and only to principals that need them. On AWS, scope iam:PassRole to specific role ARNs and iam:PassedToService.
- **Breaks**: Blocks the escalation path "low-privilege identity borrows a high-privilege service account via impersonation/PassRole".
- **Applies when**: All cloud projects
- **AWS**: Set the Resource of iam:PassRole to specific role ARNs, with Condition iam:PassedToService
- **GCP**: Grant serviceAccountUser/TokenCreator on the SA resource, not on the project
- **Alibaba Cloud**: Scope ram:PassRole to specific roles
- **Verify**: gcloud projects get-iam-policy P --flatten=bindings --filter='bindings.role:(roles/iam.serviceAccountUser OR roles/iam.serviceAccountTokenCreator)'; grep -rn 'iam:PassRole' and check whether Resource is *
- **Source**: CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.6; AWS IAM docs: Granting a user permissions to pass a role to an AWS service

### HIAM-15 Use Access Analyzer / Recommender to trim unused permissions and external sharing · default Should
- **Tags**: `cloud`
- **Do**: Enable the external access analyzer to find resources shared outside the account. Enable the unused access analyzer to find roles, access keys and permissions unused for 90 days, and tighten them. Review quarterly.
- **Breaks**: Continuously removes permission creep, leaving a stolen identity fewer spare permissions and less unexpected cross-account or public access.
- **Applies when**: All cloud projects
- **AWS**: IAM Access Analyzer external access analyzer + unused access analyzer; IAM last accessed information
- **GCP**: IAM Recommender (role recommendations), Policy Analyzer, and Activity Analyzer to see when SAs were last used
- **Alibaba Cloud**: In the RAM console, check AccessKey last-used time and user last-login time; tighten using ActionTrail
- **Verify**: aws accessanalyzer list-analyzers; aws accessanalyzer list-findings --analyzer-arn X; gcloud recommender recommendations list --recommender=google.iam.policy.Recommender
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.20; AWS Security Hub control IAM.28; AWS IAM docs: IAM Access Analyzer unused access; Google Cloud docs: Role recommendations

### HIAM-16 Remove idle credentials; rotate remaining long-lived keys every 90 days, one per user · default Should
- **Tags**: `cloud`
- **Do**: Disable passwords and access keys unused for 45 days. Rotate unavoidable long-lived keys (third-party integrations) every 90 days, keep at most one active key per user, and bind a source IP condition.
- **Breaks**: Shortens the window in which a leaked key is usable and removes forgotten backdoor credentials.
- **Applies when**: IAM user access keys / SA keys / RAM access keys still exist
- **AWS**: Check access_key_last_used in the credential report; Security Hub IAM.3, IAM.22
- **GCP**: Rotate SA keys every 90 days; restrict and rotate API keys
- **Alibaba Cloud**: Rotate RAM user AccessKeys regularly and delete inactive ones
- **Verify**: aws iam generate-credential-report && aws iam get-credential-report --query Content --output text | base64 -d; gcloud iam service-accounts keys list --iam-account=SA
- **Source**: CIS AWS Foundations Benchmark v3.0.0 1.12; CIS AWS Foundations Benchmark v3.0.0 1.13; CIS AWS Foundations Benchmark v3.0.0 1.14; CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.7

### HIAM-17 Use condition keys to lock credentials inside network and organization boundaries · default Should
- **Tags**: `cloud`, `object-storage`
- **Do**: On sensitive resources (S3/KMS/Secrets), use conditions such as aws:SourceVpce, aws:SourceVpc, aws:PrincipalOrgID and aws:ResourceOrgID. Build a data perimeter so credentials fail when used outside the VPC.
- **Breaks**: Stolen instance credentials are denied when used from the attacker's own machine, which greatly reduces the value of exfiltrated credentials.
- **Applies when**: Uses critical resources such as object storage/KMS/Secrets
- **AWS**: Resource policy Deny when aws:SourceVpce does not equal the designated endpoint; aws:PrincipalOrgID; for EC2 credentials, the aws:EC2InstanceSourceVPC / aws:EC2InstanceSourcePrivateIPv4 conditions
- **GCP**: A VPC Service Controls perimeter around the Storage/Secret Manager/KMS projects; IAM Conditions
- **Alibaba Cloud**: RAM policy Condition acs:SourceVpc, acs:SourceIp; OSS Bucket Policy restricted to the VPC
- **Verify**: grep -rnE 'aws:SourceVpce|aws:SourceVpc|aws:PrincipalOrgID|acs:SourceVpc' terraform/ policies/; gcloud access-context-manager perimeters list
- **Source**: AWS IAM docs: AWS global condition context keys; AWS whitepaper: Building a data perimeter on AWS; Google Cloud docs: VPC Service Controls overview

### HIAM-18 Cross-account role trust policies must name the principal and require ExternalId · default Should
- **Tags**: `cloud`
- **Do**: Cross-account AssumeRole trust policies name the specific role ARN, not arn:aws:iam::ACCOUNT:root or "*". Roles for third-party SaaS require sts:ExternalId. Trust for AWS service principals adds aws:SourceAccount/aws:SourceArn to prevent the confused deputy problem.
- **Breaks**: Stops arbitrary external accounts or third-party tenants from assuming the role (confused deputy).
- **Applies when**: Has cross-account or third-party integration roles
- **AWS**: Trust policy Principal set to exact ARNs, with Condition sts:ExternalId, aws:SourceAccount, aws:SourceArn
- **GCP**: Grant cross-project access as resource-level roles to specific SAs; never grant allUsers/allAuthenticatedUsers
- **Alibaba Cloud**: RAM role trust policy restricted to trusted accounts and specific RAM roles
- **Verify**: In aws iam list-roles --query 'Roles[].AssumeRolePolicyDocument', look for "AWS":"*" or :root with no Condition; review Access Analyzer external access findings
- **Source**: AWS IAM docs: The confused deputy problem; AWS IAM docs: Security best practices in IAM

### HIAM-19 Resource policies must not allow public or wildcard principals · default Must
- **Tags**: `cloud`
- **Do**: Resource policies on S3/OSS/GCS, KMS key policies, SQS/SNS and Secrets must not contain an unconditioned Principal "*", allUsers or allAuthenticatedUsers. KMS keys are never public.
- **Breaks**: Prevents a mistaken resource policy from exposing data or encryption keys directly to the internet.
- **Applies when**: All cloud projects
- **AWS**: Access Analyzer external access + account-level S3 Block Public Access
- **GCP**: Org policy iam.allowedPolicyMemberDomains to restrict domains; check that KMS grants nothing to allUsers
- **Alibaba Cloud**: OSS Block Public Access; KMS key policies not open externally
- **Verify**: grep -rnE '"Principal"\s*:\s*"\*"|allUsers|allAuthenticatedUsers' .; gcloud kms keys get-iam-policy KEY --keyring R --location L
- **Source**: CIS Google Cloud Platform Foundation Benchmark v4.0.0 1.9; CIS AWS Foundations Benchmark v3.0.0 1.20; Google Cloud docs: Organization policy constraints

### HIAM-20 Audit and alert on IAM changes, unusual AssumeRole and credentials used from unexpected places · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Enable all-region CloudTrail / Cloud Audit Logs / ActionTrail. Alert on IAM policy changes, root logins and new access keys. Enable GuardDuty / Security Command Center / Security Center to detect instance credentials used from external IPs.
- **Breaks**: Credential misuse is detected and revoked within minutes, which shortens attacker dwell time.
- **Applies when**: All cloud projects
- **AWS**: Multi-region CloudTrail trail; GuardDuty finding InstanceCredentialExfiltration.OutsideAWS; EventBridge alerts on iam:Create*/Attach*/Put*Policy
- **GCP**: Admin Activity audit logs + Data Access logs (Secret Manager/KMS); Security Command Center
- **Alibaba Cloud**: ActionTrail delivering to SLS; Security Center AccessKey leak detection
- **Self-hosted**: auditd + centralized logging; alerts on SSH logins
- **Verify**: aws cloudtrail describe-trails; aws guardduty list-detectors; gcloud logging sinks list
- **Source**: CIS AWS Foundations Benchmark v3.0.0 3.1; AWS GuardDuty docs: Finding types (UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration); Alibaba Cloud ActionTrail docs

### HIAM-21 Shorten STS session lifetimes and tag sessions · default Nice
- **Tags**: `cloud`, `ci`
- **Do**: Set AssumeRole MaxSessionDuration to 1 hour where possible, and shorter for privileged human sessions. Set RoleSessionName on CI sessions to the pipeline ID for audit tracing.
- **Breaks**: Shortens how long stolen temporary credentials stay usable and lets audits trace activity to a specific job.
- **Applies when**: Uses AssumeRole / federated identity
- **AWS**: aws iam update-role --max-session-duration 3600; sts:TagSession / sts:SourceIdentity
- **GCP**: Service account impersonation token lifetime defaults to 1 hour; do not enable constraints/iam.allowServiceAccountCredentialLifetimeExtension
- **Alibaba Cloud**: Set a short DurationSeconds on AssumeRole; RAM role maximum session duration
- **Verify**: aws iam get-role --role-name X --query Role.MaxSessionDuration
- **Source**: AWS IAM docs: Temporary security credentials in IAM; Google Cloud IAM docs: Create short-lived credentials for a service account

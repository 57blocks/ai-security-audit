# People, identity and access

Items `HPPL-01`…`HPPL-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HPPL-01 People sign in to cloud platforms through central SSO; remove long-lived personal IAM/RAM users · default Must
- **Tags**: `team`, `cloud`
- **Do**: Cloud console and CLI access goes through federation with the company IdP (IAM Identity Center / Cloud Identity / Alibaba Cloud CloudSSO), with permission sets mapped by group. Keep only the needed break-glass accounts and machine accounts that cannot be federated.
- **Breaks**: Offboarding, MFA and password policy take effect centrally, and unmanaged long-lived personal accounts scattered across accounts disappear.
- **Applies when**: All projects that use a cloud platform
- **AWS**: AWS IAM Identity Center + external IdP (SCIM sync)
- **GCP**: Cloud Identity / Google Workspace or Workforce Identity Federation; use only corporate domain accounts
- **Alibaba Cloud**: CloudSSO or RAM role SSO (SAML)
- **Self-hosted**: Connect servers and internal tools to the IdP (OIDC/SAML/LDAP); do not create local personal accounts
- **Verify**: aws iam list-users (human accounts must be empty or break-glass only); aws iam generate-credential-report then get-credential-report; gcloud projects get-iam-policy <p> | grep -E 'user:.*@gmail.com'
- **Source**: AWS Well-Architected Security Pillar SEC02-BP04 Rely on a centralized identity provider; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.1; CIS AWS Foundations Benchmark v5.0.0 1.14; NIST SP 800-53 Rev.5 AC-2

### HPPL-02 Require MFA for everyone, and phishing-resistant MFA (FIDO2 security keys/passkeys) for admin and production access · default Must
- **Tags**: `all`
- **Do**: Enforce MFA for everyone at the IdP, and do not allow SMS or voice as the only factor. People with admin, production write or IdP admin rights must use FIDO2/WebAuthn security keys or platform passkeys.
- **Breaks**: Cuts off the whole class of attacks where phishing, credential stuffing or AiTM proxy phishing steals an account and then logs in to the cloud console.
- **Applies when**: All projects
- **AWS**: IAM Identity Center requires MFA restricted to security key / built-in authenticator; IAM user MFA (Security Hub IAM.5)
- **GCP**: Enforced 2-Step Verification + Security Key Enforcement for admins
- **Alibaba Cloud**: Enforce MFA for RAM users/CloudSSO (CIS compliance package rule "RAM users have MFA enabled")
- **Self-hosted**: IdP (Okta/Entra ID/Keycloak) conditional access policy requires WebAuthn
- **Verify**: aws iam generate-credential-report && aws iam get-credential-report --query Content --output text | base64 -d | awk -F, '$4=="true" && $8=="false"' (console password without MFA); export admins without a registered security key from the IdP admin console
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.9; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.2; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.3; NIST SP 800-53 Rev.5 IA-2(1); NIST SP 800-53 Rev.5 IA-2(2); NIST SP 800-63B Digital Identity Guidelines (phishing-resistant authenticators); CISA Fact Sheet: Implementing Phishing-Resistant MFA; OWASP Multifactor Authentication Cheat Sheet

### HPPL-03 Root/main account: no access keys, hardware MFA, no daily use; remove root credentials from member accounts centrally · default Must
- **Tags**: `cloud`, `team`
- **Do**: Delete root access keys and enable hardware MFA on root. Use a team distribution list with MFA as the root email. Never use root for daily work. Enable centralized root access management in AWS Organizations to remove member account root credentials. On Alibaba Cloud, create no AccessKey for the main account and enable MFA.
- **Breaks**: A leaked root/main account credential compromises the whole account and cannot be constrained by policy. This removes the highest-value target.
- **Applies when**: All projects that use a cloud platform
- **AWS**: Security Hub IAM.4/IAM.6/IAM.9; AWS Organizations centralized root access management
- **GCP**: Limit the number of org super admins (Workspace/Cloud Identity Super Admin) and enforce security keys; never use them for daily work
- **Alibaba Cloud**: The main account (Alibaba Cloud account) has no AccessKey and has MFA enabled (CIS compliance package rules)
- **Self-hosted**: Disable direct root login on servers and seal the root password
- **Verify**: aws iam get-account-summary --query 'SummaryMap.[AccountAccessKeysPresent,AccountMFAEnabled]' (must be 0 and 1); aws iam list-virtual-mfa-devices (root must not rely only on virtual MFA)
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.3; CIS AWS Foundations Benchmark v5.0.0 1.4; CIS AWS Foundations Benchmark v5.0.0 1.5; CIS Alibaba Cloud Foundation Benchmark v2.0.0; Alibaba Cloud Cloud Config CIS compliance package (main account has no AccessKey, main account has MFA enabled)

### HPPL-04 Set up a break-glass process: sealed credentials, alert on every use, regular drills · default Should
- **Tags**: `team`, `cloud`
- **Do**: Prepare 1-2 emergency admin entry points that do not depend on the IdP (such as a separate IAM user with hardware MFA, or root). Store the credentials split or sealed. Any login alerts the security owner immediately. Drill every six months and rotate after each use.
- **Breaks**: Access can be recovered when the IdP fails or is locked, and quiet abuse of the emergency account is prevented.
- **Applies when**: All production projects
- **AWS**: Separate break-glass IAM user/role + EventBridge rule watching its ConsoleLogin
- **GCP**: Separate break-glass super admin account (security key) + login alerts
- **Alibaba Cloud**: Main account or a separate RAM user + ActionTrail login event alerts
- **Self-hosted**: Emergency SSH keys/passwords stored offline in a safe or a shared password manager vault
- **Verify**: Check that break-glass documentation and the last drill record exist; check aws events list-rules for a rule watching break-glass user logins
- **Source**: AWS Well-Architected Security Pillar SEC03-BP03 Establish emergency access process; NIST SP 800-53 Rev.5 AC-2(2)

### HPPL-05 Revoke all access within 24 hours when someone leaves, changes role, or a contractor's term ends · default Must
- **Tags**: `team`
- **Do**: Make the IdP the single entry point and deactivate downstream accounts automatically through SCIM. The offboarding checklist covers cloud accounts, code repos, CI, the password manager, VPN, personal access keys, SSH keys and third-party SaaS. Contractor and temporary accounts have an expiry date.
- **Breaks**: Cuts off the common intrusion path where former staff, or their leaked credentials, keep accessing systems after they leave.
- **Applies when**: All projects
- **AWS**: IAM Identity Center SCIM auto-sync; check for leftover IAM users and access keys
- **GCP**: Suspend users in Cloud Identity; check for leftover service account keys
- **Alibaba Cloud**: CloudSSO user sync (SCIM); disable RAM users and delete AccessKeys
- **Self-hosted**: Remove from authorized_keys, local accounts and VPN config
- **Verify**: Compare the HR leavers list with aws iam get-credential-report, GitHub org members and active IdP users; grep -rn '<leaver public key fingerprint>' ~/.ssh/authorized_keys (in bulk)
- **Source**: NIST SP 800-53 Rev.5 PS-4; NIST SP 800-53 Rev.5 PS-5; NIST SP 800-53 Rev.5 PS-7; NIST SP 800-53 Rev.5 AC-2(3); AWS Well-Architected Security Pillar SEC03-BP06 Manage access based on lifecycle

### HPPL-06 No shared accounts: everyone signs in as themselves; shared system credentials are checked out and audited in a password manager · default Must
- **Tags**: `team`
- **Do**: Cloud consoles, servers, databases and third-party platforms do not use account passwords shared by several people. System accounts that must be shared live in the team password manager, with per-person grants and access logging.
- **Breaks**: Every action is traceable to a person, access can be revoked individually when people change, and shared passwords stop spreading over time.
- **Applies when**: All projects
- **AWS**: Everyone signs in separately through Identity Center; no shared IAM users
- **GCP**: No Google account shared by several people
- **Alibaba Cloud**: Separate RAM user/CloudSSO user per person
- **Self-hosted**: Separate server account per person, or personal login through session management; 1Password/Bitwarden team vault
- **Verify**: In aws iam get-credential-report, check whether one IAM user logs in from several regions/devices (distribution of CloudTrail sourceIPAddress); interview the team to confirm there are no shared accounts such as admin@
- **Source**: NIST SP 800-53 Rev.5 AC-2(9); NIST SP 800-53 Rev.5 IA-2(5)

### HPPL-07 Grant production admin rights just-in-time; no standing high privilege by default · default Should
- **Tags**: `team`, `cloud`
- **Do**: People have only read-only or development environment rights by default. Production write or admin rights come through an approval workflow as a time-limited session (for example 1-4 hours) that expires automatically and is logged throughout.
- **Breaks**: Even if a personal account is phished, the attacker usually gets only read-only rights, which shrinks the high-privilege exposure window.
- **Applies when**: Projects with a production environment
- **AWS**: IAM Identity Center + TEAM (Temporary Elevated Access Management, an AWS open source solution) or a third-party PAM
- **GCP**: Privileged Access Manager (PAM) grants time-limited roles
- **Alibaba Cloud**: CloudSSO access configurations + approval workflow; or a third-party PAM
- **Self-hosted**: Teleport Access Requests / HashiCorp Boundary
- **Verify**: Count the people with standing AdministratorAccess/Owner/AdministratorAccess (RAM): aws sso-admin list-account-assignments, gcloud projects get-iam-policy <p> --flatten=bindings --filter='bindings.role:roles/owner'
- **Source**: AWS Well-Architected Security Pillar SEC03-BP02 Grant least privilege access; NIST SP 800-53 Rev.5 AC-6(5); NIST SP 800-53 Rev.5 AC-2(2); Google Cloud: Privileged Access Manager overview

### HPPL-08 Separate duties: split daily and admin accounts, and do not concentrate sensitive roles (SA impersonation, KMS admin) in one person · default Should
- **Tags**: `team`, `cloud`
- **Do**: Admins use a separate privileged identity or permission set and do not operate production from the session they use for email and browsing. Do not grant "Service Account User/Token Creator" at project level. Separate KMS admins from KMS users. Do not grant AWSCloudShellFullAccess.
- **Breaks**: Prevents a single compromised account from holding both escalation (service account impersonation) and data decryption abilities.
- **Applies when**: Projects with a production environment
- **AWS**: Separate permission sets; no AWSCloudShellFullAccess (Security Hub IAM.27); restrict iam:PassRole to specific resources
- **GCP**: Do not grant roles/iam.serviceAccountUser or roles/iam.serviceAccountTokenCreator at project level; separate KMS roles
- **Alibaba Cloud**: Separate AliyunRAMFullAccess and AliyunKMSFullAccess from business permissions in RAM
- **Self-hosted**: Group sudo rules by role
- **Verify**: gcloud projects get-iam-policy <p> --flatten=bindings --filter='bindings.role:(roles/iam.serviceAccountUser OR roles/iam.serviceAccountTokenCreator)'；aws iam list-entities-for-policy --policy-arn arn:aws:iam::aws:policy/AWSCloudShellFullAccess
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.6; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.8; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.11; CIS AWS Foundations Benchmark v5.0.0 1.21; NIST SP 800-53 Rev.5 AC-5; NIST SP 800-53 Rev.5 AC-6(2)

### HPPL-09 People hold no long-lived cloud API keys and use SSO short-lived CLI credentials; rotate legacy keys every 90 days and disable after 45 days unused · default Must
- **Tags**: `team`, `cloud`
- **Do**: Developers get short-lived credentials with aws sso login, gcloud auth login, or the Alibaba Cloud CLI CloudSSO mode. Do not create IAM user access keys or GCP service account keys for people (block it with org policy). Bring legacy keys under rotation and cleanup.
- **Breaks**: Long-lived keys leaked from dev machines, repos and logs are the most common starting point of cloud breaches. This makes leaked credentials expire within hours.
- **Applies when**: All projects that use cloud CLIs/SDKs
- **AWS**: IAM Identity Center short-lived CLI credentials; Security Hub IAM.3, IAM.22
- **GCP**: Org Policy iam.disableServiceAccountKeyCreation; GCP-managed keys only
- **Alibaba Cloud**: CloudSSO CLI login or STS temporary credentials; rotate RAM AccessKeys regularly (CIS compliance package rule)
- **Verify**: Decode aws iam get-credential-report and check access_key_1_active and last_rotated; gcloud iam service-accounts keys list --iam-account <sa> --managed-by=user; grep -rn 'AKIA[0-9A-Z]\{16\}\|LTAI[0-9A-Za-z]\{12,\}' in repos and ~/.aws ~/.aliyun
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.11; CIS AWS Foundations Benchmark v5.0.0 1.13; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.4; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.7; AWS Well-Architected Security Pillar SEC02-BP02 Use temporary credentials; AWS Well-Architected Security Pillar SEC02-BP05 Audit and rotate credentials periodically

### HPPL-10 Review access every quarter and remove unused accounts, permissions and external shares · default Should
- **Tags**: `team`
- **Do**: Export the people and permissions for each account/project and have the project owner confirm each one. Use unused access analysis and permission recommendations to remove idle permissions. Check resources shared with external accounts or the public.
- **Breaks**: Continuously reverses permission creep and forgotten accounts, reducing exploitable over-privilege.
- **Applies when**: All projects
- **AWS**: IAM Access Analyzer (external access + unused access analysis, Security Hub IAM.28); IAM last accessed
- **GCP**: IAM Recommender (role recommendations); Policy Analyzer
- **Alibaba Cloud**: Check RAM users' recent logins (CIS compliance package rule "RAM users have logged in within the specified period"); ActionTrail
- **Self-hosted**: Export IdP group members and server account lists for manual review
- **Verify**: aws accessanalyzer list-analyzers；aws accessanalyzer list-findings-v2 --analyzer-arn <arn>；gcloud recommender recommendations list --recommender=google.iam.policy.Recommender --project <p> --location=global
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.19; AWS Well-Architected Security Pillar SEC03-BP04 Reduce permissions continuously; AWS Well-Architected Security Pillar SEC03-BP07 Analyze public and cross-account access; NIST SP 800-53 Rev.5 AC-2

### HPPL-11 Outsourcing identity boundary: our staff enter client clouds through external identities or cross-account roles, revoked together at project end · default Must
- **Tags**: `team`, `cloud`
- **Do**: Do not create long-lived personal accounts for our staff in client accounts. Use external users in the client IdP, or assume roles in the client account from our account with ExternalId/MFA conditions. At handover, transfer all admin rights and provide a permission inventory, then revoke access against that inventory when the project ends.
- **Breaks**: Prevents leftover high-privilege accounts and keys from becoming a long-term backdoor in the client environment after the engagement, and limits how many clients one compromised account of ours can affect.
- **Applies when**: Outsourced delivery projects (all client projects)
- **AWS**: Cross-account IAM roles with trust policy Condition sts:ExternalId and aws:MultiFactorAuthPresent
- **GCP**: Grant limited roles to our Google group in the client org, or use Workforce Identity Federation
- **Alibaba Cloud**: RAM role cross-account authorization (trusting our Alibaba Cloud account) + MFA condition
- **Self-hosted**: On client servers, create personal accounts for our staff with an expiry date (chage -E)
- **Verify**: Client side: aws iam list-roles and check roles trusting our account and their conditions; list all identities in the client account that are not client employees; sign-off on the end-of-project checklist
- **Source**: AWS Well-Architected Security Pillar SEC03-BP09 Share resources securely with a third party; NIST SP 800-53 Rev.5 PS-7; NIST SP 800-53 Rev.5 AC-2

### HPPL-12 Org-level guardrails: SCPs/org policies block disabling audit, leaving the org and creating resources in unused regions · default Should
- **Tags**: `cloud`
- **Do**: At the org level, deny stopping/deleting CloudTrail, GuardDuty and Config, leaving the organization, creating IAM user access keys (except an allowlist) and creating resources in unapproved regions. Add explicit denies for the root user.
- **Breaks**: Even if an account admin identity is stolen, the attacker cannot turn off logs to hide traces or mine crypto in obscure regions.
- **Applies when**: Projects that use AWS Organizations, a GCP organization or Alibaba Cloud Resource Directory
- **AWS**: Service Control Policies（SCP）、Resource Control Policies（RCP）
- **GCP**: Organization Policy constraints (such as gcp.resourceLocations, iam.disableServiceAccountKeyCreation)
- **Alibaba Cloud**: Resource Directory Control Policy
- **Verify**: aws organizations list-policies --filter SERVICE_CONTROL_POLICY and describe-policy to see the Deny statements; gcloud resource-manager org-policies list --organization <id>
- **Source**: AWS Well-Architected Security Pillar SEC03-BP05 Define permission guardrails for your organization; NIST SP 800-53 Rev.5 AC-6

### HPPL-13 Alert in real time on root logins, logins without MFA, IAM/permission changes and owner changes · default Should
- **Tags**: `cloud`, `team`
- **Do**: Use audit logs to alert on root/main account login and use, console logins without MFA, IAM policy changes, project owner changes, new access keys and spikes in failed logins.
- **Breaks**: Account takeover or privilege escalation is detected and handled within minutes.
- **Applies when**: All projects that use a cloud platform
- **AWS**: CloudTrail + CloudWatch metric filters/EventBridge (root use, login without MFA, IAM policy changes)
- **GCP**: Log-based metric alerts: project ownership changes, audit config changes, custom role changes
- **Alibaba Cloud**: ActionTrail tracking all events + CloudMonitor/EventBridge alerts
- **Self-hosted**: auth.log login alerts (root login, sudo use)
- **Verify**: Check that aws cloudwatch describe-alarms and aws logs describe-metric-filters cover root and IAM changes; gcloud logging metrics list; review Alibaba Cloud EventBridge rules
- **Source**: CIS AWS Foundations Benchmark v1.4.0 4.3; CIS AWS Foundations Benchmark v1.4.0 4.4; CIS AWS Foundations Benchmark v1.4.0 4.2; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.4; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.5; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.6; Alibaba Cloud Cloud Config CIS compliance package (ActionTrail tracks all events)

### HPPL-14 Set sensible console and CLI session lengths and restrict high-privilege access by device or network context · default Should
- **Tags**: `team`, `cloud`
- **Do**: High-privilege sessions last no more than 1-4 hours. Production admin rights require context such as a managed device or the company VPN. The IdP requires re-authentication when it detects a risky login.
- **Breaks**: Reduces long-term reuse of stolen session cookies/tokens and production access from unmanaged devices.
- **Applies when**: Projects with a production environment
- **AWS**: IAM Identity Center permission set session duration; IAM condition aws:SourceIp (use with care)
- **GCP**: Google Cloud session length control (reauthentication policy); Context-Aware Access
- **Alibaba Cloud**: CloudSSO session duration; RAM user login IP mask (security settings)
- **Self-hosted**: IdP session policy; SSH ClientAliveInterval / session timeout
- **Verify**: aws sso-admin describe-permission-set --query 'PermissionSet.SessionDuration'; review the IdP conditional access policy configuration
- **Source**: NIST SP 800-53 Rev.5 AC-12; NIST SP 800-207 Zero Trust Architecture

### HPPL-15 Dev machine baseline: full-disk encryption, auto-lock, auto-update, EDR, all managed by MDM · default Should
- **Tags**: `team`
- **Do**: Every laptop that can reach client code or cloud environments enables FileVault/BitLocker/LUKS, auto-locks within 5 minutes, auto-updates the OS and browser, and runs EDR. MDM manages and checks compliance, and non-compliant devices cannot access the IdP.
- **Breaks**: Reduces cloud account compromise after device loss or malware stealing session cookies and credentials.
- **Applies when**: All developers and operators
- **GCP**: Endpoint Verification + Context-Aware Access deny non-compliant devices
- **Self-hosted**: MDM (Jamf/Intune/Kandji, etc.) + IdP device trust
- **Verify**: fdesetup status (macOS) / manage-bde -status (Windows); MDM compliance report
- **Source**: CIS Apple macOS Benchmark; NIST SP 800-53 Rev.5 AC-11; NIST SP 800-53 Rev.5 SC-28; NIST SP 800-53 Rev.5 SI-3

### HPPL-16 Keep production credentials out of plaintext on dev machines; protect SSH and signing keys with a passphrase or hardware key · default Should
- **Tags**: `team`
- **Do**: Do not store long-lived production keys in ~/.aws/credentials, ~/.aliyun/config.json or .env; use SSO short-lived credentials or aws-vault/the system keychain instead. SSH keys use ed25519-sk (FIDO2), or a passphrase with an agent timeout. Do not keep production database passwords on the local machine.
- **Breaks**: When a dev machine is hit by a malicious dependency or infostealer, far fewer production credentials are available to steal.
- **Applies when**: All developers and operators
- **AWS**: aws sso login; aws-vault or credential_process
- **GCP**: gcloud auth login (short-lived OAuth); avoid downloading service account JSON keys
- **Alibaba Cloud**: aliyun configure --mode CloudSSO or StsToken
- **Self-hosted**: ssh-keygen -t ed25519-sk；ssh-add -t 3600
- **Verify**: grep -n 'aws_access_key_id' ~/.aws/credentials；find ~ -name '*.json' -exec grep -l '"type": "service_account"' {} + 2>/dev/null；grep -n 'access_key_id' ~/.aliyun/config.json
- **Source**: OWASP Secrets Management Cheat Sheet; AWS Well-Architected Security Pillar SEC02-BP02 Use temporary credentials; NIST SP 800-53 Rev.5 IA-5

### HPPL-17 Bring code hosting, CI/CD, image registries and password managers under SSO+MFA too, and audit their tokens · default Should
- **Tags**: `team`, `ci`
- **Do**: Enforce SSO and 2FA on GitHub/GitLab orgs. Restrict personal access tokens (fine-grained, expiring, approval required). Regularly clean up deploy keys and OAuth app grants. CI platform admins also go through JIT.
- **Breaks**: A taken-over code platform leads to supply chain poisoning and credential leaks; this closes that entry point.
- **Applies when**: All projects
- **AWS**: CodeCommit/CodeBuild accessed through IAM Identity Center
- **GCP**: Cloud Source/Cloud Build accessed through Cloud Identity
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Codeup/Flow connected to company SSO and MFA
- **Self-hosted**: GitLab enforced 2FA (require_two_factor_authentication) + SAML; Jenkins connected to the IdP
- **Verify**: gh api orgs/<org> --jq '.two_factor_requirement_enabled'; gh api orgs/<org>/personal-access-tokens (fine-grained token list); gh api orgs/<org>/credential-authorizations
- **Source**: OWASP CI/CD Security Cheat Sheet; NIST SP 800-53 Rev.5 IA-2(1)

### HPPL-18 Resist social engineering: MFA resets, password resets and access requests require verifiable identity checks · default Should
- **Tags**: `team`
- **Do**: Before the help desk or an admin resets MFA or a password, verify identity by video, a callback to a registered channel or manager confirmation. Run regular phishing drills and security awareness training, focused on AiTM phishing, fake IT support and malicious OAuth consent.
- **Breaks**: Stops attackers from impersonating staff to get an MFA reset and bypass every technical control.
- **Applies when**: All projects
- **Self-hosted**: IdP admin actions require two-person approval; log every MFA reset ticket
- **Verify**: Sample MFA reset tickets from the last 3 months for verification records; review phishing drill reports
- **Source**: NIST SP 800-53 Rev.5 AT-2; NIST SP 800-63B Digital Identity Guidelines (account recovery); CISA Fact Sheet: Implementing Phishing-Resistant MFA

### HPPL-19 Enforce length and reuse policies on accounts that still have local passwords · default Nice
- **Tags**: `team`
- **Do**: Local accounts that cannot be federated (IAM users, RAM users, databases, local server accounts) use passwords of at least 14 characters, block reuse, and are checked against breached password lists.
- **Breaks**: Reduces guessing and credential stuffing against legacy local accounts.
- **Applies when**: Projects that still have local accounts
- **AWS**: IAM account password policy MinimumPasswordLength>=14, PasswordReusePrevention (Security Hub IAM.15/IAM.16)
- **GCP**: Cloud Identity password policy
- **Alibaba Cloud**: RAM user password strength settings (CIS compliance package rule "RAM password policy compliant")
- **Self-hosted**: pam_pwquality minlen=14；pam_pwhistory remember=24
- **Verify**: aws iam get-account-password-policy；grep -E 'minlen|remember' /etc/security/pwquality.conf /etc/pam.d/common-password
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.7; CIS AWS Foundations Benchmark v5.0.0 1.8; NIST SP 800-63B Digital Identity Guidelines

### HPPL-20 Set security contacts and a support role so security notices are delivered and acted on · default Nice
- **Tags**: `cloud`, `team`
- **Do**: Set a security contact on cloud accounts (a team mailbox, not a person). Configure Essential Contacts on the GCP org. Create a least-privilege role for contacting AWS Support. Put the on-call roster and escalation path in the runbook.
- **Breaks**: Ensures provider abuse/leak notices (such as leaked key alerts) are not missed because they went to someone who has left.
- **Applies when**: All projects that use a cloud platform
- **AWS**: Account alternate contact SECURITY (Security Hub Account.1); AWSSupportAccess role (IAM.18)
- **GCP**: Essential Contacts (Security category)
- **Alibaba Cloud**: Message Center security message recipients; Security Center notification settings (CIS compliance package rule)
- **Verify**: aws account get-alternate-contact --alternate-contact-type SECURITY；gcloud essential-contacts list --organization <id>
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.2; CIS AWS Foundations Benchmark v5.0.0 1.16; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.16; Alibaba Cloud Cloud Config CIS compliance package (Security Center notification method set)

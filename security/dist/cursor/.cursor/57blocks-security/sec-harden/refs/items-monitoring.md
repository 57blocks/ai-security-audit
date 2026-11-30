# Monitoring and incident response

Items `HMON-01`…`HMON-23`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HMON-01 Enable cloud-native threat detection in all accounts and all regions · default Must
- **Tags**: `cloud`
- **Do**: Enable threat detection in every account and region through an organization delegated administrator, together with extended protections such as S3, Kubernetes, runtime and malware scanning. Enable it in unused regions too, because attackers often launch mining instances in obscure regions.
- **Breaks**: Gives out-of-the-box detection of credential abuse, mining, C2 traffic and unusual API calls. It is the first alert that would catch an incident like this one.
- **Applies when**: All cloud projects
- **AWS**: Amazon GuardDuty (delegated administrator, auto-enable for all member accounts; S3 Protection, EKS Protection, Runtime Monitoring, Malware Protection)
- **GCP**: Security Command Center Premium/Enterprise: Event Threat Detection, Container Threat Detection, VM Threat Detection
- **Alibaba Cloud**: Security Center Advanced or Enterprise edition, with the security agent installed on all assets
- **Self-hosted**: Wazuh/OSSEC host intrusion detection + Suricata network detection
- **Verify**: aws guardduty list-detectors (in every region); aws guardduty get-detector --detector-id <id>; gcloud scc settings describe --organization <org>; check agent online rate in the Security Center console
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 8.1; CIS Alibaba Cloud Foundation v2.0.0 8.2; AWS Well-Architected SEC04-BP01; NIST SP 800-61r3

### HMON-02 Run continuous configuration compliance checks (CIS baseline) · default Should
- **Tags**: `cloud`
- **Do**: Enable the cloud provider's security posture / configuration compliance service and subscribe to the CIS Foundations baseline. High-severity non-compliant items go into tickets with a fix deadline.
- **Breaks**: Keeps finding preconditions such as public buckets, unencrypted storage, open admin ports and disabled logging, so they get fixed before anyone exploits them.
- **Applies when**: All cloud projects
- **AWS**: AWS Config + AWS Security Hub CSPM with CIS AWS Foundations Benchmark v5.0.0 and AWS Foundational Security Best Practices enabled
- **GCP**: Security Command Center Security Health Analytics / Compliance Manager (CIS GCP framework)
- **Alibaba Cloud**: Cloud Config CIS compliance pack; Security Center cloud platform configuration check (CSPM)
- **Self-hosted**: Scheduled scans with open-source tools such as Prowler/ScoutSuite
- **Verify**: aws securityhub get-enabled-standards; gcloud scc findings list <org> --filter='state="ACTIVE" AND severity="HIGH"'
- **Source**: CIS AWS Foundations v3.0.0 4.16; CIS AWS Foundations v3.0.0 3.3; CIS Alibaba Cloud Foundation v2.0.0 8.6; AWS Well-Architected SEC04-BP04

### HMON-03 Set up real-time alerts for critical control plane events · default Must
- **Tags**: `cloud`
- **Do**: Cover at least: root/main account sign-in and use, console sign-in without MFA, spikes in console authentication failures, spikes in unauthorized API calls, IAM/RAM policy and role changes, audit config changes, CMK disable or scheduled deletion, bucket policy changes, and changes to security groups/firewalls, NACLs, routes, gateways, VPCs and the organization.
- **Breaks**: Makes an attacker's privilege escalation, persistence and defense evasion visible as they happen, instead of in log reviews afterwards.
- **Applies when**: All cloud projects
- **AWS**: EventBridge rules or CloudWatch Logs metric filter + alarm (based on CloudTrail), notifying SNS
- **GCP**: Logs-based metrics + Cloud Monitoring alert policies (project ownership, audit config, custom roles, firewall, routes, network, Storage IAM, Cloud SQL changes)
- **Alibaba Cloud**: ActionTrail + SLS alerts / CloudMonitor event alerts (RAM roles, Cloud Firewall, VPC routes, VPC, OSS permissions, RDS configuration, unauthorized API calls, sign-in without MFA, root use, authentication failures, CMK deletion, Bucket Policy, security group changes)
- **Self-hosted**: Log alerts for sudo, new users, sshd config changes and firewall rule changes
- **Verify**: Compare aws cloudwatch describe-alarms and aws events list-rules against the list; gcloud alpha monitoring policies list; trigger a security group change from a test account and confirm the alert arrives
- **Source**: CIS AWS Foundations v3.0.0 4.1; CIS AWS Foundations v3.0.0 4.2; CIS AWS Foundations v3.0.0 4.3; CIS AWS Foundations v3.0.0 4.4; CIS AWS Foundations v3.0.0 4.7; CIS AWS Foundations v3.0.0 4.8; CIS AWS Foundations v3.0.0 4.10; CIS AWS Foundations v3.0.0 4.14; CIS AWS Foundations v3.0.0 4.15; CIS GCP Foundations v3.0.0 2.4; CIS GCP Foundations v3.0.0 2.6; CIS GCP Foundations v3.0.0 2.7; CIS GCP Foundations v3.0.0 2.10; CIS GCP Foundations v3.0.0 2.11; CIS Alibaba Cloud Foundation v2.0.0 2.10; CIS Alibaba Cloud Foundation v2.0.0 2.16; CIS Alibaba Cloud Foundation v2.0.0 2.17; CIS Alibaba Cloud Foundation v2.0.0 2.18; CIS Alibaba Cloud Foundation v2.0.0 2.20; CIS Alibaba Cloud Foundation v2.0.0 2.22

### HMON-04 Detect instance credentials used outside the instance · default Must
- **Tags**: `cloud`
- **Do**: Detect when temporary credentials of an instance role or service account are used from outside that instance, VPC or account. Also enforce IMDSv2 with a hop limit of 1, which makes it harder for containers to read the host's credentials.
- **Breaks**: Covers this incident's attack chain directly: an alert fires as soon as EC2 credentials taken through a container escape are used externally.
- **Applies when**: Uses cloud instance roles / service accounts
- **AWS**: GuardDuty finding types UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.OutsideAWS and InsideAWS; EC2 HttpTokens=required, HttpPutResponseHopLimit=1; SCP/role policy conditions aws:EC2InstanceSourceVPC, aws:EC2InstanceSourcePrivateIPv4
- **GCP**: No fully equivalent managed detection: build a log-based alert for VM service accounts (principalEmail is the VM service account and requestMetadata.callerIp is outside this VPC / Google internal); block use outside the perimeter with VPC Service Controls; use Workload Identity on GKE and block Pod access to node metadata
- **Alibaba Cloud**: Security Center AccessKey leak detection and anomalous call alerts; ECS metadata hardened mode (token-based access only); ActionTrail alerts on the source IP of STS role sessions
- **Self-hosted**: Do not use long-lived cloud credentials in self-hosted environments; if you must, bind them to a source IP condition
- **Verify**: aws ec2 describe-instances --query 'Reservations[].Instances[].[InstanceId,MetadataOptions.HttpTokens,MetadataOptions.HttpPutResponseHopLimit]'; aws guardduty list-findings --finding-criteria '{"Criterion":{"type":{"Eq":["UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.OutsideAWS"]}}}'
- **Source**: CIS AWS Foundations v3.0.0 5.6; AWS Well-Architected SEC04-BP01

### HMON-05 Alert as soon as access keys or service account keys are created · default Must
- **Tags**: `cloud`
- **Do**: Alert in real time on creation of IAM user access keys, service account keys, RAM AccessKeys, new IAM users and login profiles, and require each to be linked to a change ticket. Use organization policies to block long-lived key creation where possible.
- **Breaks**: The most common persistence move after an attacker gets temporary credentials is to create a long-lived key or a new user. The alert catches it before the temporary credentials expire.
- **Applies when**: All cloud projects
- **AWS**: EventBridge matching iam:CreateAccessKey, CreateUser, CreateLoginProfile, UpdateAssumeRolePolicy; SCP restricting iam:CreateAccessKey
- **GCP**: Log-based alert matching google.iam.admin.v1.CreateServiceAccountKey; Organization Policy iam.disableServiceAccountKeyCreation
- **Alibaba Cloud**: ActionTrail alerts matching CreateAccessKey, CreateUser, CreateLoginProfile
- **Self-hosted**: Monitor changes to ~/.ssh/authorized_keys and /etc/passwd (auditd -w)
- **Verify**: Check aws events list-rules for a CreateAccessKey rule; gcloud resource-manager org-policies describe iam.disableServiceAccountKeyCreation --organization <org>
- **Source**: AWS Well-Architected SEC04-BP01; NIST SP 800-61r3

### HMON-06 Restrict and monitor API calls from unused regions and unusual sources · default Should
- **Tags**: `cloud`
- **Do**: Block unused regions with organization policies. Alert on console sign-ins and high-privilege API calls from new countries/ASNs, Tor or VPS hosting IPs, or outside working hours.
- **Breaks**: Stolen credentials are often used from the attacker's network or from obscure regions. Region blocks stop this outright, and source anomaly alerts help catch the rest.
- **Applies when**: All cloud projects
- **AWS**: SCP denying via aws:RequestedRegion; GuardDuty anomalous behavior findings (for example UnauthorizedAccess:IAMUser/ConsoleLoginSuccess.B); aws:SourceIp condition in IAM policies
- **GCP**: Organization Policy gcp.resourceLocations; Event Threat Detection for anomalous IAM grants and anomalous geographic access
- **Alibaba Cloud**: Resource Directory control policies restricting regions; Security Center unusual-location sign-in alerts
- **Self-hosted**: GeoIP alerts on SSH sign-in; fail2ban
- **Verify**: aws organizations describe-policy and check for the RequestedRegion condition; aws ec2 describe-instances --region <r> in a non-approved region should be denied
- **Source**: AWS Well-Architected SEC04-BP03; NIST SP 800-61r3

### HMON-07 Auto-remediate or auto-isolate high-risk configuration changes · default Should
- **Tags**: `cloud`
- **Do**: For high-risk changes such as a security group opening an admin port to 0.0.0.0/0, a bucket made public or logging turned off, configure automatic remediation (rollback) or automatic privilege reduction, and notify the owner.
- **Breaks**: Shrinks the window from misconfiguration to exploitation from hours or days to minutes.
- **Applies when**: All cloud projects
- **AWS**: AWS Config remediation (SSM Automation); EventBridge + Lambda to roll back security groups automatically
- **GCP**: SCC findings trigger Pub/Sub + Cloud Functions to remediate; Organization Policy for prevention
- **Alibaba Cloud**: Cloud Config rule remediation; Security Center automatic isolation (CIS 8.3 automatic isolation)
- **Self-hosted**: Scheduled script that compares against the baseline and rolls back
- **Verify**: aws configservice describe-remediation-configurations --config-rule-names <r>; open a security group in a test account and watch whether it is rolled back
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 8.3; AWS Well-Architected SEC04-BP04

### HMON-08 Deploy runtime detection on Kubernetes nodes and build hosts · default Must
- **Tags**: `k8s`, `docker`, `managed-containers`, `untrusted-code`, `build-service`, `ci`
- **Do**: Deploy Falco/Tetragon or the cloud provider's runtime detection. Rules must cover: privileged container start, access to docker.sock or host path mounts inside a container, nsenter/setns, access to 169.254.169.254 from a container, writes to /etc or /root/.ssh, reverse shells and cryptocurrency mining processes.
- **Breaks**: Raises alerts directly on the key steps of container escape and instance credential theft, covering in-host behavior that cloud API logs cannot see.
- **Applies when**: Uses Kubernetes, containers or a build service
- **AWS**: GuardDuty Runtime Monitoring (EKS/ECS/EC2); or Falco DaemonSet + Falcosidekick for alert delivery
- **GCP**: GKE Container Threat Detection, VM Threat Detection; or Falco
- **Alibaba Cloud**: Security Center container runtime protection, container escape detection and webshell detection
- **Self-hosted**: Falco/Tetragon/auditd rules; scheduled osquery queries
- **Verify**: kubectl get ds -A | grep -iE 'falco|tetragon'; run curl http://169.254.169.254/ in a test Pod and confirm an alert fires
- **Related**: HHOST-10, HUNT-23 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 8.4; AWS Well-Architected SEC04-BP01; AWS Well-Architected SEC10-BP06

### HMON-09 Monitor the build service specifically: egress allowlist and anomaly alerts · default Should
- **Tags**: `ci`, `untrusted-code`, `build-service`
- **Do**: Route build service egress through a proxy or firewall that allows only allowlisted domains such as package registries and code hosting. Alert when build machines access the metadata service, start privileged containers, or show unusual build duration or CPU usage (mining).
- **Breaks**: The build service runs untrusted code. Monitoring and egress limits make it hard for an exploited build job to exfiltrate credentials or persist.
- **Applies when**: Has CI/CD or a build service that runs user-submitted code
- **AWS**: AWS Network Firewall domain allowlist; Route 53 Resolver DNS Firewall; CloudWatch alarm on CPU anomalies
- **GCP**: Cloud NGFW / Secure Web Proxy domain allowlist; Cloud DNS response policy
- **Alibaba Cloud**: Cloud Firewall outbound access control; Alibaba Cloud DNS firewall
- **Self-hosted**: Squid/egress proxy allowlist; iptables OUTPUT default deny
- **Verify**: curl https://example.com (not allowlisted) from a build job should fail; check the firewall/proxy allowlist configuration
- **Source**: AWS Well-Architected SEC11-BP07; AWS Well-Architected SEC04-BP01

### HMON-10 Alert on cost anomalies and resource spikes (mining signals) · default Should
- **Tags**: `cloud`
- **Do**: Turn on cost anomaly detection and budget alerts. Alert separately on creation of GPU or large instances, sudden jumps in instance count, quota increase requests and instances started in obscure regions.
- **Breaks**: Mining and resource abuse often show up first as an unusual bill. The alert limits the damage before large charges build up.
- **Applies when**: All cloud projects
- **AWS**: AWS Cost Anomaly Detection (monitor + subscription); AWS Budgets; GuardDuty CryptoCurrency findings
- **GCP**: Cloud Billing budgets and alerts (programmatic notifications via Pub/Sub); Event Threat Detection mining detection
- **Alibaba Cloud**: Budget management and high-spend alerts in the Billing Center; Security Center mining program detection
- **Self-hosted**: Alerts on sustained high host CPU; detection by process name / mining pool domain
- **Verify**: aws ce get-anomaly-monitors; aws budgets describe-budgets --account-id <id>; gcloud billing budgets list --billing-account <id>
- **Source**: AWS Well-Architected SEC04-BP01

### HMON-11 Give every alert a clear recipient, on-call coverage and delivery checks · default Must
- **Tags**: `all`
- **Do**: Set security contacts on cloud accounts. Route alerts to an on-call tool (PagerDuty/Opsgenie/Feishu/DingTalk/WeCom), with an owner and response time for each alert type. Send test alerts regularly to confirm the path works.
- **Breaks**: An alert nobody receives is no alert at all. Security notices from the cloud provider also need to reach a person.
- **Applies when**: All projects
- **AWS**: Account Alternate Contacts (Security); SNS → Chatbot/PagerDuty; route Security Hub findings to on-call
- **GCP**: Essential Contacts (Security category); Cloud Monitoring notification channels
- **Alibaba Cloud**: Account security contacts; configure CloudMonitor/Security Center notifications to DingTalk/SMS
- **Self-hosted**: Alertmanager routing to the on-call tool
- **Verify**: aws account get-alternate-contact --alternate-contact-type SECURITY; gcloud essential-contacts list --organization <org>
- **Source**: CIS AWS Foundations v3.0.0 1.2; CIS GCP Foundations v3.0.0 1.16; CIS Alibaba Cloud Foundation v2.0.0 8.5; AWS Well-Architected SEC10-BP01

### HMON-12 Write a security incident response plan with clear responsibilities for both parties · default Must
- **Tags**: `all`
- **Do**: The plan covers incident severity levels, roles (incident lead, technical, communications, legal), contacts and escalation paths for both the customer and the contractor team, when to notify the customer and regulators, and evidence preservation requirements. Keep an offline copy of the plan.
- **Breaks**: Cuts decision and communication delays during an incident, so containment is not held up by unclear permissions or responsibilities.
- **Applies when**: All projects
- **AWS**: AWS Security Incident Response (if applicable); AWS Support role
- **GCP**: SCC incident response integrations; Google Cloud support
- **Alibaba Cloud**: Security Center emergency response service
- **Self-hosted**: Plan document + on-call roster
- **Verify**: Check docs/ or the operations runbook for an incident-response document and contact table, and confirm when it was last updated
- **Source**: NIST SP 800-61r3; AWS Well-Architected SEC10-BP01; AWS Well-Architected SEC10-BP02; CIS AWS Foundations v3.0.0 1.17

### HMON-13 Prepare a leaked-credential response runbook · default Must
- **Tags**: `cloud`
- **Do**: Steps: 1) Confirm which credentials leaked and the scope. 2) Disable/delete the access keys and revoke previously issued sessions for roles. 3) Search audit logs by credential ID and list every call, including persistence such as new users, keys, instances and functions. 4) Remove persistence and rotate every key that may have been exposed. 5) Assess the scope of data access and decide whether to notify.
- **Breaks**: Turns "were the credentials abused?" into a standard procedure that takes tens of minutes. That is exactly the question this audit left to answer.
- **Applies when**: All cloud projects
- **AWS**: aws iam update-access-key --status Inactive; IAM role Revoke active sessions (attaches AWSRevokeOlderSessions, which denies by aws:TokenIssueTime); query by accessKeyId in CloudTrail Lake/Athena
- **GCP**: gcloud iam service-accounts keys disable/delete; disable the service account; search Logs Explorer by protoPayload.authenticationInfo.principalEmail and serviceAccountKeyName
- **Alibaba Cloud**: Disable the RAM AccessKey; revoke RAM role sessions (change the trust policy / disable the role); query ActionTrail events by AccessKeyId
- **Self-hosted**: Rotate SSH keys, database passwords and API tokens; check authorized_keys and crontab
- **Verify**: Check that the runbook contains these steps with copy-paste commands; time it during a drill
- **Source**: NIST SP 800-61r3; AWS Well-Architected SEC10-BP04

### HMON-14 Isolate and collect evidence from a compromised host before destroying and rebuilding it · default Must
- **Tags**: `cloud`, `selfhosted`, `docker`, `k8s`, `ci`
- **Do**: Do not reboot or terminate right away. First cut network access with an isolation security group or firewall (keeping a forensics channel). Take snapshots, capture memory and volatile data, and record instance metadata and tags. Then rebuild from IaC and a trusted image, and rotate every credential the host could reach.
- **Breaks**: Preserves evidence for judging the scope of the attack, and avoids running the business on a host that has a backdoor.
- **Applies when**: Has cloud hosts, build machines or container hosts
- **AWS**: Isolation Security Group (no inbound/outbound); detach the instance role or attach a deny policy; EBS snapshot; capture memory with SSM Run Command (for example AVML); enable termination protection on the instance
- **GCP**: Isolate with firewall rules by network tag; remove the VM service account; disk snapshot; keep serial port logs
- **Alibaba Cloud**: Move into an isolation security group; detach the RAM role; cloud disk snapshot; one-click isolation in Security Center
- **Self-hosted**: Disconnect from the network (switch/firewall); dd disk image; capture memory with LiME/AVML
- **Verify**: Check that the runbook includes an isolation SG template and a snapshot script; run one drill in a test environment and record the time taken
- **Source**: NIST SP 800-61r3; AWS Well-Architected SEC10-BP03; AWS Well-Architected SEC10-BP04

### HMON-15 Pre-provision emergency access and forensics tooling · default Should
- **Tags**: `cloud`
- **Do**: Create break-glass roles and forensics accounts in advance (separate credentials, MFA, alert on use). Prepare an isolation security group template, a forensics AMI/image, snapshot copy permissions and saved log queries. Do not request permissions ad hoc during an incident.
- **Breaks**: Shortens preparation time for containment and investigation, and avoids granting overly broad permissions for convenience during an incident.
- **Applies when**: All cloud projects
- **AWS**: Separate security/forensics account; IAM Identity Center emergency permission set; saved queries in Athena/CloudTrail Lake; Amazon Detective
- **GCP**: Separate forensics project; pre-provisioned IAM roles and saved Logs Explorer queries
- **Alibaba Cloud**: Separate security account; pre-provisioned RAM roles and SLS saved queries
- **Self-hosted**: Emergency accounts and a toolkit stored offline (forensics live USB)
- **Verify**: aws iam get-role --role-name <break-glass-role>; confirm that using the role triggers an alert
- **Source**: AWS Well-Architected SEC10-BP05; AWS Well-Architected SEC10-BP06

### HMON-16 Run incident drills regularly (tabletop + technical) · default Should
- **Tags**: `all`
- **Do**: At least every six months, run a tabletop exercise (leaked credentials, ransomware, data breach scenarios) and a technical drill (generate sample findings, simulate external use of credentials, restore a host). Record time to detect, time to contain and follow-up items.
- **Breaks**: Tests whether the plan, alerts and permissions actually work, and exposes gaps in the process.
- **Applies when**: All projects
- **AWS**: aws guardduty create-sample-findings; AWS Fault Injection Service
- **GCP**: SCC test findings; simulate external use of a service account key in a test project
- **Alibaba Cloud**: Security Center alert simulation; ActionTrail alert testing
- **Self-hosted**: Run open-source test cases such as Atomic Red Team in a test environment
- **Verify**: Check the drill records (date, scenario, MTTD/MTTR, follow-up items)
- **Source**: AWS Well-Architected SEC10-BP07; NIST SP 800-61r3; NIST SP 800-34r1

### HMON-17 Hold post-incident reviews and track follow-up items · default Should
- **Tags**: `all`
- **Do**: After each security incident or drill, hold a blameless review that produces a timeline, root cause, detection gaps and follow-up items. Put the follow-up items in the task system and track them to closure.
- **Breaks**: Stops the same attack chain from recurring and keeps closing detection and protection gaps.
- **Applies when**: All projects
- **Self-hosted**: Keep the review template in the repo under docs/postmortems/
- **Verify**: Check for review records and the closure status of the related follow-up tasks
- **Source**: AWS Well-Architected SEC10-BP08; NIST SP 800-61r3

### HMON-18 Leave an audit trail for authorized testing and audits so actions can be checked against logs · default Should
- **Tags**: `external-audit`
- **Do**: Before a security audit or penetration test, register the test identities, source IPs, time window and allowed actions. Testers use dedicated roles with session tags. Afterwards, export the full list of actions by test identities from the audit log, reconcile it with the report and clean up leftover test resources.
- **Breaks**: Lets you tell the auditor's privileged actions apart from real attacker abuse afterwards, and confirm that no backdoors or resources were left behind.
- **Applies when**: During security audits or penetration tests
- **AWS**: Dedicated IAM role + session tags / SourceIdentity; query CloudTrail Lake by userIdentity.arn and time window
- **GCP**: Dedicated service account/user; export from Logs Explorer by principalEmail and time window
- **Alibaba Cloud**: Dedicated RAM user/role; query and export from ActionTrail by identity and time window
- **Self-hosted**: Dedicated jump host account and session recording (for example Teleport/JumpServer)
- **Verify**: Check that an exported action list and a resource cleanup record exist after testing ends
- **Source**: NIST SP 800-61r3; AWS Well-Architected SEC10-BP05

### HMON-19 Publish a vulnerability disclosure channel (security.txt) · default Should
- **Tags**: `public-web`, `api`
- **Do**: Publish /.well-known/security.txt (Contact, Expires, Policy, Preferred-Languages) on public domains, with a security mailbox and a disclosure policy. Make sure someone follows up and replies.
- **Breaks**: Lets outside researchers report vulnerabilities to the right people, instead of you learning about them after public disclosure or exploitation.
- **Applies when**: Has a public website or API
- **Self-hosted**: Serve the file at /.well-known/security.txt from the web server with a valid Expires field
- **Verify**: curl -s https://<domain>/.well-known/security.txt; in the repo: find . -path '*well-known/security.txt'
- **Source**: RFC 9116; NIST SP 800-61r3

### HMON-20 Scan continuously for vulnerabilities and track host and image patching · default Should
- **Tags**: `cloud`, `selfhosted`, `docker`, `k8s`, `managed-containers`
- **Do**: Turn on continuous vulnerability scanning for cloud hosts, container images and functions, with fix deadlines for high-severity vulnerabilities. Update build hosts and container runtimes (runc, containerd, kernel) first.
- **Breaks**: Reduces attack paths such as container escape and privilege escalation that rely on known vulnerabilities.
- **Applies when**: Has cloud hosts or containers
- **AWS**: Amazon Inspector (EC2, ECR, Lambda); SSM Patch Manager
- **GCP**: Artifact Analysis image scanning; VM Manager OS patch management; SCC vulnerability findings
- **Alibaba Cloud**: Security Center vulnerability scanning (scan all servers regularly); ACR image scanning
- **Self-hosted**: Scan images with Trivy/Grype; unattended-upgrades
- **Verify**: aws inspector2 list-coverage; gcloud compute os-config patch-jobs list; trivy image <image>
- **Source**: CIS GCP Foundations v3.0.0 4.12; CIS Alibaba Cloud Foundation v2.0.0 4.5; CIS Alibaba Cloud Foundation v2.0.0 8.7

### HMON-21 Aggregate and correlate security findings · default Should
- **Tags**: `cloud`
- **Do**: Bring threat detection, configuration compliance, vulnerability and runtime alerts into one view (Security Hub/SCC/Security Center or a SIEM). Correlate them by resource and identity, cut duplicate alerts and assign by severity.
- **Breaks**: Joins signals scattered across services into one attack chain, which speeds up triage and response.
- **Applies when**: All cloud projects
- **AWS**: AWS Security Hub CSPM cross-account, cross-region aggregation; Amazon Detective; export to a SIEM
- **GCP**: Security Command Center organization-level view; Google Security Operations (SIEM)
- **Alibaba Cloud**: Security Center unified alerts and Security Center Cloud SIEM
- **Self-hosted**: Wazuh/OpenSearch Security Analytics as a SIEM
- **Verify**: aws securityhub get-finding-aggregator --finding-aggregator-arn <arn>
- **Source**: AWS Well-Architected SEC04-BP02; AWS Well-Architected SEC04-BP03

### HMON-22 Enable external access analysis to find resources shared outside by accident · default Should
- **Tags**: `cloud`
- **Do**: Enable an external access analyzer to keep finding roles, buckets, keys, snapshots and other resources shared with accounts outside the organization or with the public. Use it to detect attacker persistence, such as an external account added to a trust policy.
- **Breaks**: Finds cross-account backdoors an attacker left by changing trust policies or resource policies.
- **Applies when**: All cloud projects
- **AWS**: IAM Access Analyzer external access analyzer (organization level)
- **GCP**: Policy Analyzer; SCC Security Health Analytics public access findings
- **Alibaba Cloud**: RAM access analysis (if the account supports it); Cloud Config rules that check cross-account grants
- **Verify**: aws accessanalyzer list-analyzers; aws accessanalyzer list-findings --analyzer-arn <arn> --filter '{"status":{"eq":["ACTIVE"]}}'
- **Source**: CIS AWS Foundations v3.0.0 1.20; AWS Well-Architected SEC04-BP01

### HMON-23 Prepare a data breach notification process · default Should
- **Tags**: `pii`
- **Do**: Decide in advance the criteria for whether an event is a personal data breach, the deadlines and templates for notifying customers and regulators (GDPR: notify the supervisory authority within 72 hours; PIPL: take remedial action immediately and notify), and the list of forensic materials.
- **Breaks**: Avoids missing deadlines or sending incomplete notices because obligations were unclear during an incident, which lowers compliance penalties.
- **Applies when**: Handles personal data
- **Self-hosted**: Include notification templates and legal contacts in the response plan
- **Verify**: Check that the incident response plan has a section on notification deadlines and templates
- **Source**: GDPR Art. 33; PIPL Article 57; NIST SP 800-61r3

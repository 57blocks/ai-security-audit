# Logging

Items `HLOG-01`…`HLOG-22`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HLOG-01 Enable cloud audit logs in all regions and accounts with long retention · default Must
- **Tags**: `cloud`
- **Do**: On AWS, create an organization-wide, multi-region CloudTrail trail (management events, read and write). On GCP, confirm Admin Activity logs and export them through an organization-level sink. On Alibaba Cloud, create a multi-account trail in the Resource Directory management account that delivers to SLS/OSS (default events are kept for only 90 days).
- **Breaks**: Without audit logs you cannot tell what stolen cloud credentials did. In this incident, the audit log is how we judged whether the credentials were abused.
- **Applies when**: All cloud projects
- **AWS**: aws cloudtrail create-trail --is-multi-region-trail --is-organization-trail; management events ReadWriteType=All
- **GCP**: Admin Activity is on by default; export with an organization-level aggregated sink to a log bucket in a separate project
- **Alibaba Cloud**: ActionTrail multi-account trail (Resource Directory), all regions, delivered to SLS + OSS
- **Self-hosted**: auditd + centralized syslog (rsyslog/Vector) shipped to a separate log server
- **Verify**: aws cloudtrail describe-trails --query 'trailList[].[Name,IsMultiRegionTrail,IsOrganizationTrail]'; aws cloudtrail get-trail-status --name <t>; gcloud logging sinks list --organization <org>; aliyun actiontrail DescribeTrails
- **Source**: CIS AWS Foundations v3.0.0 3.1; CIS GCP Foundations v3.0.0 2.1; CIS GCP Foundations v3.0.0 2.2; CIS Alibaba Cloud Foundation v2.0.0 2.1; NIST SP 800-92; AWS Well-Architected SEC04-BP01

### HLOG-02 Enable data event / Data Access audit logs for sensitive resources · default Should
- **Tags**: `cloud`, `object-storage`, `pii`
- **Do**: Turn on data-plane auditing (who read which object, who decrypted which key) for object storage, KMS, Secret Manager, Lambda and similar services that hold sensitive data. Limit the scope with advanced event selectors to control cost.
- **Breaks**: With only management events, you cannot see which objects an attacker downloaded or which secrets they read with stolen credentials, so the scope of the leak cannot be assessed.
- **Applies when**: Stores sensitive data or uses a secret management service
- **AWS**: CloudTrail advanced event selectors: AWS::S3::Object, AWS::Lambda::Function; KMS and Secrets Manager calls are already in management events
- **GCP**: Enable DATA_READ/DATA_WRITE in the IAM audit config for storage.googleapis.com, secretmanager.googleapis.com, cloudkms.googleapis.com
- **Alibaba Cloud**: Ship OSS real-time log query / access logs to SLS; KMS and Secrets Manager calls are recorded in ActionTrail
- **Self-hosted**: Enable audit logs on MinIO/object storage; enable a Vault audit device (file/syslog)
- **Verify**: aws cloudtrail get-event-selectors --trail-name <t>; gcloud projects get-iam-policy <p> --format=json | jq '.auditConfigs'
- **Source**: CIS AWS Foundations v3.0.0 3.8; CIS AWS Foundations v3.0.0 3.9; CIS GCP Foundations v3.0.0 2.1; CIS Alibaba Cloud Foundation v2.0.0 5.3

### HLOG-03 Centralize logs in a separate log archive account that workloads cannot delete or disable · default Must
- **Tags**: `cloud`
- **Do**: Deliver audit and security logs to a dedicated log-archive account or project. Workload accounts such as production and build get write access only. Use organization policies to block disabling or deleting trails and sinks.
- **Breaks**: Even with production account or admin credentials, an attacker cannot delete the record of their actions or stop it being written.
- **Applies when**: All cloud projects
- **AWS**: Organization trail delivered to S3 in the log-archive account; SCP Deny cloudtrail:StopLogging, DeleteTrail, UpdateTrail, PutEventSelectors; log bucket policy allows writes only from cloudtrail.amazonaws.com
- **GCP**: Organization-level aggregated sink writing to a log bucket in a separate project; IAM on the log project granted only to the security team; grant logging.sinks.update and logging.sinks.delete only to the security team through IAM
- **Alibaba Cloud**: Resource Directory multi-account trail delivered to SLS/OSS in the log account; control policy denying actiontrail:DeleteTrail/StopLogging in member accounts
- **Self-hosted**: Log server on a separate host with separate credentials; clients may only append (rsyslog TCP + TLS, no remote deletion)
- **Verify**: Run aws organizations list-policies --filter SERVICE_CONTROL_POLICY and check for cloudtrail:StopLogging; aws cloudtrail stop-logging attempted with a workload role should be denied
- **Source**: CIS GCP Foundations v3.0.0 2.2; CIS Alibaba Cloud Foundation v2.0.0 2.1; AWS Well-Architected SEC04-BP02; NIST SP 800-92

### HLOG-04 Store audit logs with WORM / immutable retention · default Must
- **Tags**: `cloud`
- **Do**: Turn on object lock or a retention policy (compliance mode) on log buckets, so nobody, including root, can delete or overwrite logs during the retention period. Confirm the retention period before locking, because it cannot be shortened afterwards.
- **Breaks**: Even if the log account itself is compromised, the attacker cannot alter or delete historical audit evidence.
- **Applies when**: All cloud projects
- **AWS**: S3 Object Lock (Compliance mode, default retention) + versioning; or set a retention period on a CloudTrail Lake event data store
- **GCP**: Cloud Storage bucket retention policy + Bucket Lock; or Cloud Logging log bucket locked retention
- **Alibaba Cloud**: OSS compliance retention policy (BucketWorm, locked within 24 hours of creation); SLS Logstore retention period
- **Self-hosted**: Write-once storage (for example a restic repository in append-only mode, MinIO with object lock), or package, sign and ship logs off-site on a schedule
- **Verify**: aws s3api get-object-lock-configuration --bucket <log-bucket>; gsutil retention get gs://<bucket>; query with ossutil worm; gcloud logging buckets describe <b> --location <l> and check locked
- **Source**: CIS GCP Foundations v3.0.0 2.3; NIST SP 800-92; AWS Well-Architected SEC04-BP02

### HLOG-05 Enable log integrity validation and encrypt log storage · default Should
- **Tags**: `cloud`
- **Do**: Turn on CloudTrail log file integrity validation (digest files). Encrypt log storage with a KMS CMK and grant decrypt only to the security team. During an investigation, verify first that the logs were not modified.
- **Breaks**: Makes log tampering provable, and stops people who read logs from also seeing sensitive fields in them.
- **Applies when**: All cloud projects
- **AWS**: CloudTrail EnableLogFileValidation=true; KmsKeyId set to a CMK; verify with aws cloudtrail validate-logs
- **GCP**: Use CMEK on the log bucket; rely on Bucket Lock for immutability
- **Alibaba Cloud**: KMS encryption on SLS/OSS; OSS compliance retention policy against tampering
- **Self-hosted**: Compute SHA-256 hashes when archiving logs and sign the manifest (for example GPG / sigstore)
- **Verify**: aws cloudtrail describe-trails --query 'trailList[].[Name,LogFileValidationEnabled,KmsKeyId]'; aws cloudtrail validate-logs --trail-arn <arn> --start-time <t>
- **Source**: CIS AWS Foundations v3.0.0 3.2; CIS AWS Foundations v3.0.0 3.5; NIST SP 800-92

### HLOG-06 Keep log buckets private and enable access logging on them · default Should
- **Tags**: `cloud`
- **Do**: Block public access to log buckets and enable access logging (who read or downloaded logs). Only the security team and investigation roles can read them.
- **Breaks**: Stops logs from becoming a new leak source, and shows whether an attacker is reading logs to evade detection.
- **Applies when**: All cloud projects
- **AWS**: Enable server access logging on the CloudTrail S3 bucket; S3 Block Public Access
- **GCP**: Enable Data Access logs on the log bucket; do not grant allUsers; Uniform bucket-level access
- **Alibaba Cloud**: Keep the OSS bucket that stores ActionTrail logs private and enable logging on it
- **Self-hosted**: Log server reachable only from the internal network; web UIs (Kibana/Grafana) behind SSO
- **Verify**: aws s3api get-bucket-logging --bucket <trail-bucket>; aws s3api get-bucket-policy-status --bucket <trail-bucket>
- **Source**: CIS AWS Foundations v3.0.0 3.4; CIS Alibaba Cloud Foundation v2.0.0 2.2; CIS Alibaba Cloud Foundation v2.0.0 5.3

### HLOG-07 Set retention per log category: at least 1 year for audit logs · default Must
- **Tags**: `all`
- **Do**: Keep cloud audit, authentication and security device logs for at least 365 days (queryable online for ≥ 90 days, the rest in cold storage). Application debug logs can be kept briefly. Document the retention periods and check them against the customer's compliance requirements.
- **Breaks**: Intrusions are often found months later. Too short a retention period leaves nothing to investigate.
- **Applies when**: All projects
- **AWS**: CloudWatch Logs retention ≥ 365 days, or archive to S3 + Lifecycle to Glacier; CloudTrail Lake retention period
- **GCP**: log bucket retention_days ≥ 365 (the _Default bucket keeps only 30 days by default; the _Required bucket keeps 400 days)
- **Alibaba Cloud**: SLS Logstore retention ≥ 365 days; RDS SQL audit retention > 6 months
- **Self-hosted**: logrotate + archive to object storage with a lifecycle policy
- **Verify**: aws logs describe-log-groups --query 'logGroups[?retentionInDays==null || retentionInDays<`365`].logGroupName'; gcloud logging buckets list --format='table(name,retentionDays)'
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 2.23; CIS Alibaba Cloud Foundation v2.0.0 6.4; NIST SP 800-92; OWASP Logging Cheat Sheet

### HLOG-08 Enable VPC flow logs · default Should
- **Tags**: `cloud`
- **Do**: Turn on flow logs for every VPC/subnet (record at least REJECT; ALL is recommended for production) and deliver them to the log account. Use them to see which addresses a compromised host contacted, and whether there was data exfiltration or connections to mining pools.
- **Breaks**: Provides network-level evidence that fills the forensic gap when an attacker wipes host logs.
- **Applies when**: All cloud projects
- **AWS**: VPC Flow Logs (traffic-type ALL) delivered to S3/CloudWatch Logs, optionally with a custom format including pkt-srcaddr and flow-direction
- **GCP**: Enable VPC Flow Logs on each subnet (enable-flow-logs, set sampling rate and metadata)
- **Alibaba Cloud**: VPC flow logs delivered to SLS
- **Self-hosted**: conntrack/nfacct, Zeek or pfSense traffic logs on the gateway
- **Verify**: aws ec2 describe-flow-logs; compare against aws ec2 describe-vpcs to find VPCs without flow logs; gcloud compute networks subnets list --format='table(name,enableFlowLogs)'
- **Source**: CIS AWS Foundations v3.0.0 3.7; CIS GCP Foundations v3.0.0 3.8; CIS Alibaba Cloud Foundation v2.0.0 2.5; CIS Alibaba Cloud Foundation v2.0.0 3.3

### HLOG-09 Enable DNS query logging · default Should
- **Tags**: `cloud`
- **Do**: Record DNS resolution requests inside the VPC and store them centrally. Use them to spot C2 domains, mining pool domains, DNS tunnel exfiltration and suspicious domains related to the metadata service.
- **Breaks**: Makes outbound activity from a compromised host detectable and traceable, even when the traffic uses HTTPS.
- **Applies when**: All cloud projects
- **AWS**: Associate Route 53 Resolver query logging with every VPC; GuardDuty analyzes DNS logs automatically
- **GCP**: Enable Cloud DNS logging (DNS policy --enable-logging) on all VPC networks
- **Alibaba Cloud**: Ship Alibaba Cloud DNS PrivateZone / internal DNS resolution logs to SLS
- **Self-hosted**: Enable query logs in CoreDNS/dnsmasq/unbound and collect them centrally
- **Verify**: aws route53resolver list-resolver-query-log-config-associations; gcloud dns policies list --format='table(name,enableLogging)'
- **Source**: CIS GCP Foundations v3.0.0 2.12; AWS Well-Architected SEC04-BP01

### HLOG-10 Enable Kubernetes control plane audit logs · default Must
- **Tags**: `k8s`
- **Do**: Turn on audit logs for managed Kubernetes and deliver them to central logging. The audit policy must record at least secrets, pods/exec, pods/attach, rolebindings and privileged Pod creation, with Metadata or RequestResponse level as appropriate.
- **Breaks**: Key attack steps such as container escape, kubectl exec into a Pod and reading Secrets leave a record only in the audit log.
- **Applies when**: Uses Kubernetes
- **AWS**: Enable audit and authenticator in EKS control plane logging; GuardDuty EKS Protection
- **GCP**: GKE records Admin Activity by default; enable Data Access logs for the Kubernetes Engine API; GKE Security Posture
- **Alibaba Cloud**: Enable API Server audit logs on ACK clusters, delivered to SLS; enable Log Service for the cluster
- **Self-hosted**: kube-apiserver --audit-policy-file and --audit-log-path / audit webhook, with logs sent to central storage
- **Verify**: aws eks describe-cluster --name <c> --query 'cluster.logging'; kubectl -n kube-system get cm to view the audit policy; check the cluster audit switch in the ACK console
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 2.4; CIS Alibaba Cloud Foundation v2.0.0 7.1; AWS Well-Architected SEC04-BP01

### HLOG-11 Collect host and container logs centrally so attackers cannot delete logs already shipped · default Should
- **Tags**: `cloud`, `selfhosted`, `docker`, `k8s`, `ci`
- **Do**: Install a log agent on build machines and application hosts. Ship auth.log/secure, auditd (execve, permission changes), journald and container stdout to central logging in real time. Keep local logs only as a buffer, never as the only copy.
- **Breaks**: Once an attacker has root, local logs can be wiped. Real-time shipping keeps the command and login records from before and after the intrusion.
- **Applies when**: Has VMs, build machines or container hosts
- **AWS**: CloudWatch Agent or Fluent Bit to CloudWatch Logs; SSM Session Manager session logs to S3/CloudWatch
- **GCP**: Ops Agent to Cloud Logging; OS Login auditing
- **Alibaba Cloud**: SLS Logtail for host and container logs; Security Center host logs
- **Self-hosted**: auditd rules (-a always,exit -F arch=b64 -S execve) + forwarding with Vector/Fluent Bit/rsyslog
- **Verify**: systemctl status amazon-cloudwatch-agent / google-cloud-ops-agent / ilogtail; auditctl -l; search the log platform for this host's logs from the last 5 minutes
- **Source**: NIST SP 800-92; AWS Well-Architected SEC04-BP01; AWS Well-Architected SEC10-BP03

### HLOG-12 Enable access logs on load balancers, WAF and security products · default Should
- **Tags**: `public-web`, `api`
- **Do**: Deliver access and security logs from load balancers, API gateways, CDN, WAF, cloud firewalls and DDoS protection to central logging, so you can trace the attack entry point and request source.
- **Breaks**: Provides the evidence chain at the application entry point, so an intrusion can be matched to specific requests and source IPs.
- **Applies when**: Has public-facing services
- **AWS**: ALB/NLB access logs to S3; API Gateway access logging; AWS WAF logging; CloudFront standard logs
- **GCP**: HTTP(S) Load Balancer logging (logConfig.enable); Cloud Armor logs
- **Alibaba Cloud**: SLB/ALB access logs, WAF logs, Cloud Firewall logs and Anti-DDoS logs delivered to SLS
- **Self-hosted**: Collect Nginx/Envoy access logs (JSON format) centrally
- **Verify**: aws elbv2 describe-load-balancer-attributes --load-balancer-arn <arn> | grep access_logs; gcloud compute backend-services describe <s> --global --format='value(logConfig.enable)'
- **Source**: CIS GCP Foundations v3.0.0 2.16; CIS Alibaba Cloud Foundation v2.0.0 2.6; CIS Alibaba Cloud Foundation v2.0.0 2.7; CIS Alibaba Cloud Foundation v2.0.0 2.8; CIS Alibaba Cloud Foundation v2.0.0 2.9

### HLOG-13 Enable database audit logs · default Should
- **Tags**: `postgres`, `mysql`, `mongodb`
- **Do**: Turn on auditing of connections, disconnections, DDL, permission changes and sensitive table access on managed databases (for example pgaudit, MySQL audit). Ship audit logs off the database and keep them for more than 6 months.
- **Breaks**: Lets you tell whether an attacker logged in with a stolen database password and which queries they ran.
- **Applies when**: Uses a database
- **AWS**: RDS PostgreSQL pgaudit + log_connections; Aurora MySQL Advanced Auditing; export to CloudWatch Logs
- **GCP**: Cloud SQL PostgreSQL cloudsql.enable_pgaudit=on, log_connections=on, log_disconnections=on; MySQL audit plugin
- **Alibaba Cloud**: Enable RDS SQL audit (SQL Explorer) with retention > 6 months; PostgreSQL log_connections/log_disconnections=ON
- **Self-hosted**: PostgreSQL pgaudit; MySQL audit_log plugin; ship logs to central storage
- **Verify**: aws rds describe-db-parameters --db-parameter-group-name <g> | grep -E 'pgaudit|log_connections'; gcloud sql instances describe <i> --format='value(settings.databaseFlags)'
- **Source**: CIS GCP Foundations v3.0.0 6.2.2; CIS GCP Foundations v3.0.0 6.2.3; CIS GCP Foundations v3.0.0 6.2.8; CIS Alibaba Cloud Foundation v2.0.0 6.3; CIS Alibaba Cloud Foundation v2.0.0 6.4; CIS Alibaba Cloud Foundation v2.0.0 6.7; CIS Alibaba Cloud Foundation v2.0.0 6.8

### HLOG-14 Keep keys, tokens, passwords and sensitive personal data out of logs · default Must
- **Tags**: `all`
- **Do**: Redact fields centrally in the logging library (Authorization, Cookie, password, token, secret, national ID, bank card). Do not log full request bodies or HTTP headers. Add a check in CI and a sensitive-pattern scan on the log platform.
- **Breaks**: Stops people with broad log platform access, or anyone who gets leaked logs, from obtaining working credentials directly (in this incident, credentials in logs would have widened the impact).
- **Applies when**: All projects
- **AWS**: CloudWatch Logs data protection policy to mask sensitive data identifiers
- **GCP**: Cloud Logging combined with Sensitive Data Protection detection; log exclusions / processing pipelines that strip sensitive fields
- **Alibaba Cloud**: SLS data transformation (e_mask and similar) to mask sensitive fields
- **Self-hosted**: Redaction in the logging library (for example pino redact, logback MaskingPatternLayout, structlog processor); strip fields with Vector remap
- **Verify**: In the repo: grep -rnE 'log.*(password|passwd|token|secret|authorization|cookie|api[_-]?key)' --include=*.{js,ts,py,go,java}; search the log platform for 'AKIA[0-9A-Z]{16}|eyJ[A-Za-z0-9_-]{10,}|-----BEGIN'
- **Source**: OWASP Logging Cheat Sheet; NIST SP 800-92

### HLOG-15 Prevent log injection: use structured logs and encode user input · default Should
- **Tags**: `all`
- **Do**: Use JSON structured logs and put user-controlled content in field values instead of concatenating it into the message template. Strip or escape CR/LF and control characters before output. Log viewers must not render HTML/ANSI.
- **Breaks**: Stops attackers from forging log lines to hide their tracks, or triggering XSS or terminal escape attacks in the log viewer.
- **Applies when**: All projects
- **Self-hosted**: Use a structured logging library (zap, logrus JSON, pino, structlog); do not enable HTML rendering in Kibana/Grafana
- **Verify**: In the repo: grep -rnE 'log\.(info|warn|error)\(.*\+.*req\.' to find concatenated logs; check that the logging config outputs JSON
- **Source**: OWASP Logging Cheat Sheet; CWE-117

### HLOG-16 Mask, truncate and isolate build logs and user-controlled output before logging · default Must
- **Tags**: `ci`, `untrusted-code`, `build-service`
- **Do**: The CI platform must mask registered secrets automatically. Forbid set -x, env/printenv and printing config files. Treat build logs and output from third-party PR builds as untrusted: cap the length, strip control characters, store them separately and restrict who can see them. Do not inject secrets into fork PR builds.
- **Breaks**: Build logs are a common source of credential leaks. With masking, cloud credentials are not exposed directly even if the build service is compromised or a log is shared.
- **Applies when**: Has CI/CD or a build service that accepts user-submitted content
- **AWS**: Use Secrets Manager/Parameter Store type environment variables in CodeBuild (masked automatically); add a data protection policy to the build log group
- **GCP**: Cloud Build availableSecrets + secretEnv; write build logs to a restricted log bucket
- **Alibaba Cloud**: Secret variables in Alibaba Cloud DevOps (Yunxiao) pipelines (masked in logs automatically); deliver build logs to SLS with restricted access
- **Self-hosted**: GitHub Actions ::add-mask::, GitLab masked variables; Jenkins Mask Passwords plugin
- **Verify**: In CI config: grep -rnE 'set -x|printenv|env$|cat .*\.env|echo .*\$\{?(SECRET|TOKEN|KEY)' .github .gitlab-ci.yml Jenkinsfile buildspec.yml cloudbuild.yaml
- **Source**: OWASP Logging Cheat Sheet; AWS Well-Architected SEC11-BP07

### HLOG-17 Synchronize time on all systems and use UTC timestamps · default Should
- **Tags**: `all`
- **Do**: Sync hosts, containers, databases and network devices to a trusted NTP source. Use ISO 8601 timestamps with a time zone in logs (UTC recommended). Monitor clock drift.
- **Breaks**: Inconsistent clocks across systems make it impossible to rebuild the attack timeline when correlating events, and can even cast doubt on the evidence.
- **Applies when**: All projects
- **AWS**: Point chrony at Amazon Time Sync Service (169.254.169.123 or IPv6 fd00:ec2::123)
- **GCP**: Point chrony at metadata.google.internal
- **Alibaba Cloud**: Point chrony at Alibaba Cloud NTP servers (ntp.cloud.aliyuncs.com internal / ntp.aliyun.com)
- **Self-hosted**: Configure several trusted upstreams in chrony; containers inherit the host clock
- **Verify**: chronyc tracking; chronyc sources -v; check the timestamp format in sample logs
- **Source**: NIST SP 800-92; OWASP Logging Cheat Sheet

### HLOG-18 Log application security events with a common vocabulary: who, when, where, what, result · default Should
- **Tags**: `public-web`, `api`
- **Do**: Write security event logs for login success/failure, MFA changes, permission changes, admin actions, sensitive data access, input validation failures and authorization failures. Include at least time, user/service identity, source IP, request ID, resource, action and result. Name events with the OWASP Logging Vocabulary (for example authn_login_fail, authz_fail, privilege_permissions_changed).
- **Breaks**: Lets detection rules recognize application-level abuse and correlate it with cloud audit logs by request ID or identity.
- **Applies when**: All projects with user accounts
- **Self-hosted**: Define a security_event field and an event enum in the logging library
- **Verify**: In the repo: grep -rnE 'authn_login_fail|authz_fail|security_event|audit_log' to confirm key paths emit security event logs
- **Source**: OWASP Logging Vocabulary Cheat Sheet; OWASP Logging Cheat Sheet

### HLOG-19 Grant least privilege on the log platform and audit log queries and exports · default Should
- **Tags**: `all`
- **Do**: Assign log read access by role (developers see application logs, the security team sees audit logs). Require SSO login with MFA. Log bulk exports and deletions of logs as well.
- **Breaks**: Stops lateral collection of sensitive data through the log platform, and stops insiders from quietly deleting or exporting evidence.
- **Applies when**: All projects
- **AWS**: Grant CloudWatch Logs access by log group ARN; grant the log-archive account only to security roles
- **GCP**: Grant roles/logging.viewAccessor per Cloud Logging log view; the _Required bucket cannot be deleted
- **Alibaba Cloud**: SLS RAM permissions scoped to Project/Logstore; ActionTrail records SLS operations
- **Self-hosted**: Connect Grafana/Kibana to SSO with role-based space isolation
- **Verify**: aws iam list-entities-for-policy to check the scope of logs:* grants; gcloud logging views list --bucket <b> --location <l>
- **Source**: NIST SP 800-92; AWS Well-Architected SEC04-BP02

### HLOG-20 Alert on stopped logging, logging config changes and log delays · default Must
- **Tags**: `cloud`
- **Do**: Raise high-priority alerts when a trail is stopped or deleted, audit config is changed, a sink or Logstore is deleted, log delivery fails, or a host sends no logs for a long time.
- **Breaks**: Attackers often disable logging first. The alert turns "logging was turned off" into an intrusion signal in itself.
- **Applies when**: All cloud projects
- **AWS**: EventBridge rule matching StopLogging, DeleteTrail, UpdateTrail, PutEventSelectors; CloudWatch alarm on CloudTrail delivery errors
- **GCP**: Log-based alert matching auditConfigDeltas in SetIamPolicy and google.logging.v2.ConfigServiceV2.DeleteSink/UpdateSink
- **Alibaba Cloud**: ActionTrail event alerts: DeleteTrail, StopLogging, UpdateTrail; SLS alert rule that detects missing logs
- **Self-hosted**: Heartbeat / no-data alert per host on the log platform
- **Verify**: aws events list-rules | grep -i cloudtrail; gcloud alpha monitoring policies list --format='value(displayName)'
- **Source**: CIS AWS Foundations v3.0.0 4.5; CIS GCP Foundations v3.0.0 2.5; NIST SP 800-92

### HLOG-21 Record resource configuration history and asset inventory · default Should
- **Tags**: `cloud`
- **Do**: Turn on configuration recording (all resource types, all regions) and keep the history of resource configuration changes. During an investigation, use it to confirm the state of security groups, IAM and instances at a given time.
- **Breaks**: Lets forensics answer "what was this machine or policy configured as when the attack happened, and who changed it".
- **Applies when**: All cloud projects
- **AWS**: AWS Config recorder (all supported resource types, including global resources) + delivery channel to log-archive
- **GCP**: Enable Cloud Asset Inventory and export to BigQuery/GCS on a schedule
- **Alibaba Cloud**: Enable resource recording in Cloud Config and deliver to OSS/SLS
- **Self-hosted**: IaC state and git history; export host configuration on a schedule (osquery)
- **Verify**: aws configservice describe-configuration-recorder-status; gcloud services list --enabled | grep cloudasset
- **Source**: CIS AWS Foundations v3.0.0 3.3; CIS GCP Foundations v3.0.0 2.13

### HLOG-22 Enable transparency logs for cloud provider staff access · default Nice
- **Tags**: `gcp`
- **Do**: On services that support it, turn on transparency logs and approval for cloud provider access to customer data. Include these logs in audit log retention and alerting.
- **Breaks**: Gives visibility into data access on the cloud provider side and meets some customer and regulator audit requirements.
- **Applies when**: Customers with strict compliance requirements
- **GCP**: Access Transparency and Access Approval (enabled at the organization level)
- **Verify**: gcloud access-approval settings get --organization <org>
- **Source**: CIS GCP Foundations v3.0.0 2.14; CIS GCP Foundations v3.0.0 2.15

# Backup and recovery

Items `HBAK-01`…`HBAK-19`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HBAK-01 List what must be backed up and automate backups with policies · default Must
- **Tags**: `all`
- **Do**: Use the data inventory to list every resource that needs backup: databases, object storage, disks, file systems, Kubernetes persistent volumes, configuration and secrets. Run backups automatically with tag-based backup plans instead of manual scripts.
- **Breaks**: Ensures a recoverable copy exists after ransomware, accidental deletion or instance rebuilds, with no blind spots where people only assume a backup exists.
- **Applies when**: All projects
- **AWS**: AWS Backup backup plan + tag-based resource selection; check coverage with AWS Backup Audit Manager
- **GCP**: Backup and DR Service backup plans (Compute Engine, Cloud SQL and others); Cloud SQL automated backups
- **Alibaba Cloud**: Cloud Backup policies covering whole ECS instances, files, databases, NAS and OSS; RDS automatic backups
- **Self-hosted**: Scheduled restic/borg/Velero jobs + a backup inventory file
- **Verify**: aws backup list-protected-resources; aws backup list-backup-plans; gcloud backup-dr backup-plans list --location <l>; compare against the data inventory to find uncovered resources
- **Source**: AWS Well-Architected REL09-BP01; AWS Well-Architected REL09-BP03; NIST SP 800-34r1

### HBAK-02 Define RPO/RTO per data class and design backup frequency and recovery to match · default Must
- **Tags**: `all`
- **Do**: Agree with the customer on the acceptable data loss (RPO) and downtime (RTO) for each system. Choose backup frequency, PITR, cross-region copies or hot standby based on those targets, and write them into the operations runbook.
- **Breaks**: Without targets you cannot judge whether existing backups meet business needs, and recovery during an incident often takes far longer than expected.
- **Applies when**: All projects
- **AWS**: Set a resiliency policy (RPO/RTO) in AWS Resilience Hub and assess against it
- **GCP**: Set backup frequency by RPO in Backup and DR plans; follow the Google Cloud disaster recovery planning guide
- **Alibaba Cloud**: Set Cloud Backup policy frequency by RPO; choose Hybrid Disaster Recovery (HDR) / cloud disaster recovery solutions by RTO
- **Self-hosted**: Record each system's RPO/RTO and its recovery steps in the operations runbook
- **Verify**: Check the repo/docs for RPO and RTO definitions: grep -rniE 'RPO|RTO' docs/; check that backup frequency meets them
- **Source**: AWS Well-Architected REL13-BP01; NIST SP 800-34r1

### HBAK-03 Follow the 3-2-1 rule and keep at least one offline or immutable copy · default Must
- **Tags**: `all`
- **Do**: Keep at least 3 copies of data on 2 different storage media or services, with 1 in a different location (region/account). In addition, make sure 1 copy is immutable or offline.
- **Breaks**: If ransomware or an operator mistake destroys both primary data and online backups, one copy the attacker cannot reach is still available for recovery.
- **Applies when**: All projects
- **AWS**: Primary data + AWS Backup vault in the same account + cross-account/cross-region copy to a vault protected by Vault Lock
- **GCP**: Primary data + Backup and DR backup vault + a copy in another region/project
- **Alibaba Cloud**: Primary data + Cloud Backup vault + cross-region/cross-account replication, with a copy under an OSS compliance retention policy
- **Self-hosted**: Local snapshots + off-site object storage (with object lock) + periodic offline media
- **Verify**: List the copy locations for each critical dataset and check for 3 copies / 2 media / 1 off-site / 1 immutable
- **Source**: CISA #StopRansomware Guide; NIST SP 800-34r1; AWS Well-Architected REL09-BP01

### HBAK-04 Protect backups with immutability (compliance-mode lock) · default Must
- **Tags**: `all`
- **Do**: Enable compliance-mode lock or an enforced minimum retention on backup vaults, so nobody (including admins/root) can delete backups or shorten retention during the retention period. Trial it in governance mode first, then switch to compliance mode once confirmed.
- **Breaks**: Breaks the attack chain where an attacker with admin credentials deletes backups and then demands a ransom.
- **Applies when**: All projects
- **AWS**: AWS Backup Vault Lock (compliance mode; it cannot be changed after the ChangeableForDays cooling-off period); S3 Object Lock compliance mode; logically air-gapped vault
- **GCP**: Set and lock an enforced minimum retention on the Backup and DR backup vault; Cloud Storage Bucket Lock
- **Alibaba Cloud**: Cloud Backup vault backup lock (cannot be turned off once enabled); OSS compliance retention policy (BucketWorm)
- **Self-hosted**: Put the restic repository on S3-compatible storage with object lock; borg append-only mode
- **Verify**: aws backup describe-backup-vault --backup-vault-name <v> and check Locked and MinRetentionDays; gcloud backup-dr backup-vaults describe <v> --location <l>; check the vault lock status in the Cloud Backup console
- **Source**: CISA #StopRansomware Guide; AWS Well-Architected REL09-BP02

### HBAK-05 Copy backups to a separate backup account/project that production credentials cannot delete from · default Must
- **Tags**: `cloud`
- **Do**: Copy backups to a dedicated backup account or project in the organization. No production role, including admins, has delete permission in the backup account. The backup account has its own admins and MFA.
- **Breaks**: When the production account is compromised (as with the credential leak in this incident), the attacker cannot reach backups in a different trust domain.
- **Applies when**: All cloud projects
- **AWS**: AWS Backup cross-account copy (enable cross-account backup in Organizations) to the backup account; backup vault access policy Deny backup:DeleteRecoveryPoint
- **GCP**: Put the backup vault in a separate project; grant production service accounts only write-related roles, never vault delete permission
- **Alibaba Cloud**: Cloud Backup cross-account backup; put the backup vault in a separate backup account under Resource Directory
- **Self-hosted**: The backup server pulls data from production; production hosts hold no write/delete credentials for backup storage
- **Verify**: aws backup delete-recovery-point on a backup account vault, attempted with the production admin role, should be denied; aws backup get-backup-vault-access-policy --backup-vault-name <v>
- **Source**: AWS Well-Architected REL09-BP02; CISA #StopRansomware Guide

### HBAK-06 Keep cross-region copies of critical data · default Should
- **Tags**: `cloud`
- **Do**: Keep cross-region copies of critical databases and object storage to cover regional failures and meet RTO. The copy region must be within what data residency rules allow.
- **Breaks**: Reduces the risk of data being unavailable when a single region fails or resources in one region are destroyed in bulk.
- **Applies when**: Has region-level disaster recovery requirements
- **AWS**: AWS Backup copy job to a second region; S3 Cross-Region Replication; Aurora Global Database
- **GCP**: Backup vault in a multi-region / second region; Cloud Storage dual-region/multi-region; Cloud SQL cross-region read replica
- **Alibaba Cloud**: Cloud Backup cross-region replication; OSS cross-region replication; RDS cross-region backup
- **Self-hosted**: Off-site object storage or a second data center
- **Verify**: aws backup list-copy-jobs; aws s3api get-bucket-replication --bucket <b>
- **Source**: AWS Well-Architected REL13-BP02; NIST SP 800-34r1

### HBAK-07 Encrypt backups with keys separated from production · default Should
- **Tags**: `all`
- **Do**: Encrypt backups with a KMS key in the backup account that the production account cannot disable or delete. Encrypt offline and self-hosted backups as well, keep their keys separately and have a recovery procedure for them.
- **Breaks**: Stops an attacker from making backups undecryptable by deleting or disabling the KMS key (ransom at the key level), and protects backup confidentiality if a copy is stolen.
- **Applies when**: All projects
- **AWS**: AWS Backup vault uses a CMK in the backup account; disabling the production CMK does not affect copies in the backup account
- **GCP**: Use CMEK from a separate project for the backup vault and GCS backups
- **Alibaba Cloud**: KMS encryption on the Cloud Backup vault; SSE-KMS on OSS backup buckets
- **Self-hosted**: Keep restic/borg repository passwords in an offline safe or a separate Vault
- **Verify**: aws backup describe-backup-vault --backup-vault-name <v> --query EncryptionKeyArn and confirm which account owns the key
- **Source**: AWS Well-Architected REL09-BP02; AWS Well-Architected SEC08-BP01

### HBAK-08 Enable automatic backups and point-in-time recovery (PITR) for databases · default Must
- **Tags**: `postgres`, `mysql`, `mongodb`, `object-storage`
- **Do**: Turn on automatic backups and log backups for managed databases, with a PITR retention of at least 7 days (14-35 days for critical systems). Enable versioning on object storage so overwritten objects can be restored.
- **Breaks**: Data that was deleted, tampered with or encrypted can be restored to an exact point before the attack.
- **Applies when**: Uses a database
- **AWS**: RDS BackupRetentionPeriod ≥ 7; DynamoDB PITR; S3 Versioning
- **GCP**: Cloud SQL automated backups + point-in-time recovery (binary log / WAL); Cloud Storage Object Versioning
- **Alibaba Cloud**: RDS automatic backups + log backups (point-in-time restore); OSS versioning
- **Self-hosted**: PostgreSQL WAL archiving (pgBackRest/WAL-G); MySQL binlog backups
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,BackupRetentionPeriod]'; gcloud sql instances describe <i> --format='value(settings.backupConfiguration)'; aws dynamodb describe-continuous-backups --table-name <t>
- **Source**: CIS GCP Foundations v3.0.0 6.7; AWS Well-Architected REL09-BP03

### HBAK-09 Enable deletion protection on critical resources; versioning and MFA Delete on object storage · default Should
- **Tags**: `all`
- **Do**: Turn on deletion protection for databases, critical instances and load balancers. Enable versioning on buckets that hold critical data, and on AWS enable MFA Delete on critical buckets.
- **Breaks**: Raises the bar for accidental and malicious deletion and leaves time to notice and stop it.
- **Applies when**: All projects
- **AWS**: RDS/Aurora DeletionProtection; EC2 DisableApiTermination; S3 Versioning + MFA Delete
- **GCP**: Cloud SQL deletion protection; Compute Engine deletionProtection; Cloud Storage soft delete
- **Alibaba Cloud**: ECS/RDS release protection; OSS versioning
- **Self-hosted**: Keep file system snapshots (ZFS/LVM)
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].DeletionProtection'; aws s3api get-bucket-versioning --bucket <b>
- **Source**: CIS AWS Foundations v3.0.0 2.1.2

### HBAK-10 Run restore drills regularly and record actual recovery times · default Must
- **Tags**: `all`
- **Do**: At least once a quarter, restore critical databases and storage into an isolated environment. Check data integrity and application availability, record the actual RPO/RTO and compare them with the targets. Write the restore steps as an executable runbook.
- **Breaks**: Untested backups are often found to be unusable only when they are needed. A drill is the only way to prove you can recover.
- **Applies when**: All projects
- **AWS**: AWS Backup restore testing (restore testing plan that restores and validates automatically)
- **GCP**: Restore with Backup and DR into a separate project to verify; Cloud SQL clone/restore drills
- **Alibaba Cloud**: Cloud Backup restore drills into test instances; verify with RDS clone instances
- **Self-hosted**: Scheduled script that restores the backup into a temporary container and runs validation queries
- **Verify**: aws backup list-restore-testing-plans; check the drill record for the date of the latest drill and the actual RTO
- **Source**: AWS Well-Architected REL09-BP04; AWS Well-Architected REL13-BP03; NIST SP 800-34r1

### HBAK-11 Monitor backup jobs and backup deletions · default Should
- **Tags**: `all`
- **Do**: Alert when a backup fails, a scheduled backup is missing, a recovery point is deleted, or Vault Lock or retention policies change. Route these alerts to on-call.
- **Breaks**: Catches a broken backup chain early, and catches an attacker deleting backups to prepare for ransom.
- **Applies when**: All projects
- **AWS**: AWS Backup sends BACKUP_JOB_FAILED and RECOVERY_POINT deletion events through EventBridge; AWS Backup Audit Manager frameworks
- **GCP**: Backup and DR job failure alerts (Cloud Monitoring); log-based alert matching backup vault deletion/modification
- **Alibaba Cloud**: Cloud Backup job failure alerts; ActionTrail alerts matching backup vault deletion and modification
- **Self-hosted**: Backup scripts push an alert on failure (healthchecks / dead man's switch)
- **Verify**: aws backup get-backup-vault-notifications --backup-vault-name <v>; aws events list-rules | grep -i backup
- **Source**: AWS Well-Architected REL09-BP03; CISA #StopRansomware Guide

### HBAK-12 Manage all infrastructure as code (IaC) so it can be rebuilt in a new account · default Must
- **Tags**: `cloud`
- **Do**: Manage network, IAM, compute, database and monitoring configuration with Terraform/CDK/Pulumi or similar. Build host images in a pipeline (golden images). A compromised instance can then be destroyed and rebuilt from code instead of being patched by logging in.
- **Breaks**: Makes rebuilding a compromised host fast and practical, and avoids leaving backdoors behind by patching an untrusted host.
- **Applies when**: All cloud projects
- **AWS**: Terraform/CloudFormation/CDK; build AMIs with EC2 Image Builder; replace instances with Auto Scaling
- **GCP**: Terraform / Infrastructure Manager; Packer or a custom image pipeline; Managed Instance Groups
- **Alibaba Cloud**: Terraform / Resource Orchestration Service (ROS); Image Builder; Auto Scaling
- **Self-hosted**: Ansible/Terraform + Packer; all host configuration in git
- **Verify**: Check the repo for an IaC directory (terraform/, cdk/, infra/); terraform plan in a clean workspace should show no unexpected diff; try applying from scratch in a test account
- **Source**: AWS Well-Architected REL13-BP05; AWS Well-Architected REL08-BP04

### HBAK-13 Detect configuration drift and fold manual changes back into code · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Run IaC drift detection on a schedule to find security groups, IAM and instance settings changed by hand in the console. If a change is legitimate, write it back to code. Otherwise roll it back and investigate.
- **Breaks**: Keeps manual changes from being lost on rebuild, and reveals persistence an attacker left behind (new security group rules, IAM users).
- **Applies when**: Uses IaC
- **AWS**: CloudFormation drift detection; scheduled terraform plan -detailed-exitcode
- **GCP**: Scheduled terraform plan; Cloud Asset Inventory change feed
- **Alibaba Cloud**: ROS stack drift detection; scheduled terraform plan
- **Self-hosted**: Scheduled terraform plan / ansible --check
- **Verify**: terraform plan -detailed-exitcode (exit code 2 means drift); aws cloudformation detect-stack-drift --stack-name <s>
- **Source**: AWS Well-Architected REL13-BP04

### HBAK-14 Include keys, certificates and critical configuration in backup and recovery plans · default Should
- **Tags**: `all`
- **Do**: Give KMS keys, secrets, TLS certificates, DNS zone files, CI/CD variables and domain registration details a recovery path (multi-region copies or secure exports). Document how they are kept in sync after credential rotation.
- **Breaks**: Avoids the case where data can be restored but the system cannot start because decryption keys or configuration are missing.
- **Applies when**: All projects
- **AWS**: KMS multi-Region keys; Secrets Manager replica secrets; Route 53 zones exported into IaC
- **GCP**: Secret Manager automatic replication policy; Cloud KMS multi-region keyring; Cloud DNS managed in IaC
- **Alibaba Cloud**: Multi-region Secrets Manager; KMS key backup; Alibaba Cloud DNS records exported or managed in IaC
- **Self-hosted**: Encrypted storage of Vault snapshots (raft snapshot); offline backups of certificate private keys
- **Verify**: Check that IaC manages DNS and the secret structure; aws secretsmanager describe-secret --secret-id <s> --query ReplicationStatus
- **Source**: AWS Well-Architected REL09-BP01; NIST SP 800-34r1

### HBAK-15 Back up code repositories, CI configuration and SaaS data · default Should
- **Tags**: `all`
- **Do**: Back up code repositories (including issues and wikis), CI/CD configuration and the list of variables, artifact registries, and project management and documentation SaaS to storage the customer controls, on a schedule.
- **Breaks**: If the code hosting or CI account is compromised or deleted, the deliverables and the ability to build can be restored.
- **Applies when**: All projects
- **AWS**: Store git bundle mirrors in S3 (Object Lock) as an independent copy of the externally hosted repositories
- **GCP**: Store repository mirrors in Cloud Storage (Bucket Lock)
- **Alibaba Cloud**: Store repository mirrors in OSS (compliance retention policy)
- **Self-hosted**: Scheduled git clone --mirror jobs; GitHub/GitLab export APIs
- **Verify**: Check that a repository mirror job exists and when the latest backup ran
- **Source**: AWS Well-Architected REL09-BP01; CISA #StopRansomware Guide

### HBAK-16 Confirm the recovery point is clean and restore into an isolated environment · default Should
- **Tags**: `all`
- **Do**: After ransomware or an intrusion, establish the intrusion timeline first and pick a recovery point from before it. Restore in an isolated network, scan for malware and backdoors, and switch traffic over only after confirming it is clean. Rotate all credentials at the same time.
- **Breaks**: Avoids restoring the attacker's backdoors or tampered data back into production.
- **Applies when**: All projects
- **AWS**: Restore into an isolated VPC/account; scan EBS with Amazon GuardDuty Malware Protection; AWS Backup recovery point scanning (integrated with GuardDuty)
- **GCP**: Restore into an isolated project and VPC; scan with SCC
- **Alibaba Cloud**: Restore into an isolated VPC; Security Center virus scanning
- **Self-hosted**: Restore in an air-gapped environment and scan with ClamAV/YARA
- **Verify**: Check that the IR/DR runbook includes the steps "choose recovery point", "isolated restore" and "malware scan"
- **Source**: CISA #StopRansomware Guide; NIST SP 800-61r3; NIST SP 800-34r1

### HBAK-17 Write a disaster recovery plan: dependency order, owners and contacts · default Should
- **Tags**: `all`
- **Do**: The DR plan includes a business impact analysis, system recovery priority and dependency order (network → identity → keys → databases → applications), an owner for each step, and the contact and authorization process for both the customer and the contractor. Keep an offline copy of the plan.
- **Breaks**: Lets recovery follow a set order during an incident, so it does not stall on dependencies or missing permissions.
- **Applies when**: All projects
- **AWS**: AWS Elastic Disaster Recovery (if needed); Resilience Hub
- **GCP**: Google Cloud disaster recovery planning guide
- **Alibaba Cloud**: Hybrid Disaster Recovery service / cloud disaster recovery
- **Self-hosted**: DR runbook as a paper or offline copy
- **Verify**: Check docs/ for a DR plan and its last update date
- **Source**: NIST SP 800-34r1; AWS Well-Architected REL13-BP02

### HBAK-18 Deploy databases and critical services across multiple availability zones · default Should
- **Tags**: `cloud`
- **Do**: Run production databases and critical services across at least two availability zones with automatic failover, to reduce the impact of a single-zone failure on RTO.
- **Breaks**: Reduces downtime and data loss from a single availability zone failure.
- **Applies when**: Production environments
- **AWS**: RDS Multi-AZ / Aurora Multi-AZ replicas; ALB across AZs
- **GCP**: Cloud SQL high availability (regional); regional MIG
- **Alibaba Cloud**: RDS High-availability Edition (multi-zone); multi-zone SLB
- **Self-hosted**: Primary-replica replication to another data center
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,MultiAZ]'; gcloud sql instances describe <i> --format='value(settings.availabilityType)'
- **Source**: CIS AWS Foundations Benchmark v5.0.0; AWS Well-Architected REL10-BP01

### HBAK-19 Align backup retention with data retention and deletion obligations · default Nice
- **Tags**: `pii`
- **Do**: Do not keep backups longer than the data retention policy allows. In responses to personal data deletion requests, explain that data in backups is destroyed automatically when retention expires. Make sure expired backups are actually deleted.
- **Breaks**: Stops backups from becoming a compliance risk by holding personal data too long, and reduces the data exposed if a backup leaks.
- **Applies when**: Handles personal data
- **AWS**: AWS Backup lifecycle DeleteAfterDays
- **GCP**: Retention setting in the backup plan
- **Alibaba Cloud**: Retention period in Cloud Backup policies
- **Self-hosted**: restic forget --keep-* policy
- **Verify**: aws backup get-backup-plan --backup-plan-id <id> --query 'BackupPlan.Rules[].Lifecycle'
- **Source**: GDPR Art. 17; AWS Well-Architected SEC07-BP04

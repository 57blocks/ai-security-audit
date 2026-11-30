# Data protection

Items `HDATA-01`…`HDATA-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HDATA-01 Classify data and keep a data asset inventory · default Must
- **Tags**: `all`
- **Do**: Classify data as public, internal, sensitive or highly sensitive (personal data, payments, credentials). For each class, record the databases, tables, buckets, logs and backups that hold it, and the owner. Tag storage resources (for example data-classification=confidential) so encryption, access and retention policies can key off the tag.
- **Breaks**: If you do not know where sensitive data lives, you cannot judge the scope of a leak. Classification is the prerequisite for every other data control: encryption, masking, alerting and retention.
- **Applies when**: All projects
- **AWS**: Tag resources with data-classification; use Amazon Macie to discover sensitive data in S3 automatically; record table-level classification in AWS Glue Data Catalog
- **GCP**: Label with Resource Manager tags / Dataplex Universal Catalog; scan BigQuery and Cloud Storage with Sensitive Data Protection discovery
- **Alibaba Cloud**: Resource tags; Data Security Center (DSC) sensitive data discovery and classification
- **Self-hosted**: Keep a data-inventory.yaml in the repo (location, class, owner, retention period); scan samples with an open-source tool such as Presidio
- **Verify**: Check the repo for a data inventory: ls docs/ | grep -i -E 'data-(inventory|classification)'; run aws resourcegroupstaggingapi get-resources --tag-filters Key=data-classification to find untagged storage resources
- **Source**: CIS AWS Foundations v3.0.0 2.1.3; CIS GCP Foundations v3.0.0 7.4; AWS Well-Architected SEC07-BP01; AWS Well-Architected SEC07-BP03

### HDATA-02 Block public object storage access at the account or organization level · default Must
- **Tags**: `object-storage`
- **Do**: Turn on public access blocking for object storage at the account or organization level instead of relying on each bucket's settings. Serve static assets that must be public through a CDN with private origin access (OAC or signed requests). Do not make the bucket publicly readable.
- **Breaks**: Stops an attacker from downloading a whole bucket anonymously because of one misconfigured bucket ACL or policy.
- **Applies when**: Uses object storage
- **AWS**: Enable all four account-level S3 Block Public Access settings (aws s3control put-public-access-block); use an SCP to deny s3:PutAccountPublicAccessBlock; use Origin Access Control on CloudFront
- **GCP**: Organization Policy constraints/storage.publicAccessPrevention and constraints/storage.uniformBucketLevelAccess; forbid allUsers/allAuthenticatedUsers bindings
- **Alibaba Cloud**: OSS Block Public Access (account level / bucket level); set bucket ACL to private; have the CDN fetch from a private bucket origin
- **Self-hosted**: Disable anonymous policies on self-hosted storage such as MinIO (mc anonymous set none); do not expose storage directories directly through Nginx
- **Verify**: aws s3control get-public-access-block --account-id <id>; gcloud resource-manager org-policies describe storage.publicAccessPrevention --project <p>; in IaC: grep -rnE 'public-read|allUsers|allAuthenticatedUsers|block_public_acls\s*=\s*false'
- **Source**: CIS AWS Foundations v3.0.0 2.1.4; CIS GCP Foundations v3.0.0 5.1; CIS GCP Foundations v3.0.0 5.2; CIS Alibaba Cloud Foundation v2.0.0 5.1; CIS Alibaba Cloud Foundation v2.0.0 5.2; CIS Alibaba Cloud Foundation v2.0.0 5.7

### HDATA-03 Encrypt all storage at rest; use customer-managed keys (CMK) for sensitive data · default Must
- **Tags**: `all`
- **Do**: Turn on encryption at rest for all block storage, databases, object storage and data warehouses. Encrypt sensitive and highly sensitive data with a KMS customer-managed key (CMK/CMEK/BYOK) instead of the service default key. This lets a key policy control who can decrypt, and every decryption shows up in the audit log.
- **Breaks**: If storage media, snapshots or backups are copied out, the data cannot be read without KMS decrypt permission. A CMK also makes decryption auditable and lets you disable it in one step.
- **Applies when**: All projects
- **AWS**: Enable EBS default encryption in every region; RDS/Aurora StorageEncrypted with a CMK; S3 default SSE-KMS + Bucket Key; EFS encryption
- **GCP**: Use CMEK for Compute/Cloud SQL/GCS/BigQuery; enforce with Organization Policy constraints/gcp.restrictNonCmekServices
- **Alibaba Cloud**: ECS cloud disk encryption (including default encryption); OSS server-side encryption SSE-KMS (BYOK); RDS TDE / cloud disk encryption with your own KMS key
- **Self-hosted**: LUKS full-disk encryption; database TDE or file system encryption; keep keys in Vault, not on the same host
- **Verify**: aws ec2 get-ebs-encryption-by-default --region <r>; aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,StorageEncrypted,KmsKeyId]'; in IaC: grep -rnE 'encrypted\s*=\s*false|storage_encrypted\s*=\s*false'
- **Source**: CIS AWS Foundations v3.0.0 2.2.1; CIS AWS Foundations v3.0.0 2.3.1; CIS AWS Foundations v3.0.0 2.4.1; CIS GCP Foundations v3.0.0 7.2; CIS GCP Foundations v3.0.0 7.3; CIS Alibaba Cloud Foundation v2.0.0 4.1; CIS Alibaba Cloud Foundation v2.0.0 4.2; CIS Alibaba Cloud Foundation v2.0.0 5.9; CIS Alibaba Cloud Foundation v2.0.0 6.5; CIS Alibaba Cloud Foundation v2.0.0 6.6; AWS Well-Architected SEC08-BP02

### HDATA-04 Separate KMS key duties, rotate keys automatically, protect against deletion · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Give key administrators (who can change policies or delete keys) and key users (who can Encrypt/Decrypt) different roles. Turn on automatic rotation for symmetric CMKs. Set the longest waiting period for scheduled key deletion and alert on disable and schedule-deletion events.
- **Breaks**: Stops an attacker who has taken over one application role from also changing the key policy or deleting the key (ransom by encryption or data destruction).
- **Applies when**: Uses KMS encryption
- **AWS**: Split kms:Create*/Put*/ScheduleKeyDeletion from kms:Decrypt in the KMS key policy; EnableKeyRotation; PendingWindowInDays=30
- **GCP**: In Cloud KMS, grant roles/cloudkms.admin and roles/cloudkms.cryptoKeyEncrypterDecrypter to different principals; rotation-period ≤ 90d; keep the key destroy scheduled duration at the default or longer
- **Alibaba Cloud**: KMS automatic key rotation; split KMS management and usage permissions in RAM; key deletion protection (waiting period before deletion)
- **Self-hosted**: Enable key rotation in the Vault Transit engine; split admin from encrypt/decrypt in policies
- **Verify**: aws kms get-key-rotation-status --key-id <id>; gcloud kms keys list --keyring <k> --location <l> --format='value(name,rotationPeriod)'
- **Source**: CIS AWS Foundations v3.0.0 3.6; CIS GCP Foundations v3.0.0 1.10; CIS GCP Foundations v3.0.0 1.11; AWS Well-Architected SEC08-BP01

### HDATA-05 Enforce TLS 1.2+ externally; reject plaintext requests to storage and APIs · default Must
- **Tags**: `all`
- **Do**: Serve only TLS 1.2 or later on every public entry point (load balancers, API gateways, CDN). Use HTTP only for a 301 redirect and enable HSTS. Deny non-TLS requests to object storage with a bucket policy, and allow only HTTPS presigned URLs.
- **Breaks**: Stops sniffing and man-in-the-middle tampering on public links, so credentials and session tokens cannot be captured in plaintext.
- **Applies when**: All projects
- **AWS**: Add a Deny with condition aws:SecureTransport=false to S3 bucket policies; use the ELBSecurityPolicy-TLS13-1-2 policy family on ALB/CloudFront; manage certificates with ACM
- **GCP**: HTTPS Load Balancer + SSL policy (MODERN/RESTRICTED, min TLS 1.2); Google-managed certificates
- **Alibaba Cloud**: OSS Bucket Policy denying acs:SecureTransport=false; choose a TLS 1.2+ security policy on SLB/ALB; force HTTPS redirect on the CDN
- **Self-hosted**: Nginx ssl_protocols TLSv1.2 TLSv1.3; certbot automatic renewal; add_header Strict-Transport-Security
- **Verify**: testssl.sh https://<host> or nmap --script ssl-enum-ciphers -p 443 <host>; in IaC: grep -rn 'aws:SecureTransport'
- **Source**: CIS AWS Foundations v3.0.0 2.1.1; CIS Alibaba Cloud Foundation v2.0.0 5.4; CIS Alibaba Cloud Foundation v2.0.0 5.6; AWS Well-Architected SEC09-BP02

### HDATA-06 Encrypt internal service and database connections too (TLS/mTLS) · default Should
- **Tags**: `postgres`, `mysql`, `redis`, `mongodb`, `kafka`, `rabbitmq`, `elasticsearch`, `k8s`
- **Do**: Enforce TLS on service calls, database, cache and message queue connections inside the VPC, and configure databases to reject non-SSL connections. Prefer mTLS between microservices (a service mesh or short-lived certificates from a private CA). Do not allow plaintext just because traffic is internal.
- **Breaks**: An attacker who compromises one internal host (for example through a build service container escape) cannot sniff database passwords and business data off the internal network.
- **Applies when**: Multiple services or managed databases
- **AWS**: RDS parameter rds.force_ssl=1 (PostgreSQL) / require_secure_transport=ON (MySQL); ElastiCache in-transit encryption; AWS Private CA + App Mesh/VPC Lattice or Istio
- **GCP**: Cloud SQL sslMode=ENCRYPTED_ONLY or TRUSTED_CLIENT_CERTIFICATE_REQUIRED; Memorystore in-transit encryption; Cloud Service Mesh mTLS STRICT
- **Alibaba Cloud**: Enable SSL on RDS and force encrypted connections; enable TLS on Redis; mTLS in the ASM service mesh; private CA (private certificates in the SSL Certificates Service)
- **Self-hosted**: PostgreSQL ssl=on + hostssl in pg_hba.conf; Istio/Linkerd mTLS; issue internal certificates with step-ca
- **Verify**: In the repo: grep -rnE 'sslmode=disable|ssl\s*[:=]\s*false|rejectUnauthorized:\s*false|verify=False|InsecureSkipVerify'; gcloud sql instances describe <i> --format='value(settings.ipConfiguration.sslMode)'
- **Source**: CIS GCP Foundations v3.0.0 6.4; CIS Alibaba Cloud Foundation v2.0.0 6.1; AWS Well-Architected SEC09-BP02; AWS Well-Architected SEC09-BP03

### HDATA-07 Use field-level encryption or tokenization for highly sensitive fields · default Should
- **Tags**: `pii`, `payments`
- **Do**: Encrypt highly sensitive fields such as national ID numbers, bank cards, phone numbers and keys in the application with envelope encryption (KMS data keys), or replace them with tokens. Store only ciphertext or tokens in the database. Grant decrypt permission only to the few services that need plaintext, and log every decryption.
- **Breaks**: Even if the database is dumped, or a read replica or backup leaks, highly sensitive fields cannot be recovered directly.
- **Applies when**: Handles personal or payment data
- **AWS**: Envelope encryption with AWS Encryption SDK + KMS CMK; DynamoDB Encryption Client; a tokenization service for card numbers
- **GCP**: Envelope encryption with Tink + Cloud KMS; de-identification with deterministic or format-preserving encryption in Sensitive Data Protection
- **Alibaba Cloud**: KMS envelope encryption (GenerateDataKey); data masking in Data Security Center; database encryption (fully encrypted database, available in some PolarDB/RDS editions)
- **Self-hosted**: Use the Vault Transit engine as the encryption service; applications hold only tokens
- **Verify**: Check column types and sample data for sensitive columns: SELECT id_card FROM users LIMIT 1 should return ciphertext; in the repo: grep -rnE 'GenerateDataKey|encrypt\(|Tink|transit/encrypt' to confirm encryption calls exist
- **Source**: AWS Well-Architected SEC07-BP02; AWS Well-Architected SEC08-BP01; OWASP Cryptographic Storage Cheat Sheet

### HDATA-08 Do not use production data in test or development environments · default Must
- **Tags**: `all`
- **Do**: Use synthetic data or irreversibly masked datasets in test, staging, development and audit environments. Mask on the production side before export. Never restore a production database snapshot directly into a test account.
- **Breaks**: Test environments usually have a weaker security baseline (in this audit the auditor performed privileged operations in the test environment). Keeping production data out means a breach of the test environment leaks no real data.
- **Applies when**: All projects
- **AWS**: Use SCPs/KMS key policies to block granting the production CMK to test accounts, so production snapshots cannot be restored there; produce masked exports with AWS Glue/DMS
- **GCP**: Generate masked copies with Sensitive Data Protection de-identification templates; use VPC Service Controls to stop copying production project data into test projects
- **Alibaba Cloud**: Generate masked databases with Data Security Center static masking tasks; DMS data masking; do not share production snapshots with test accounts
- **Self-hosted**: Masking scripts (for example pg_dump + custom masking SQL / data generated with Faker), run inside the production network before export
- **Verify**: Spot-check the test database: query phone/email fields in the test environment for real-looking formats and real domains; aws ec2 describe-snapshot-attribute / aws rds describe-db-snapshot-attributes to confirm production snapshots are not shared with test accounts
- **Source**: AWS Well-Architected SEC07-BP02

### HDATA-09 Put production data and build/test workloads in separate accounts or projects · default Must
- **Tags**: `cloud`, `ci`, `untrusted-code`, `build-service`
- **Do**: Keep production data only in a dedicated production account or project. Run CI/CD build services and test environments in other accounts. Build roles have no read access to production data stores, and deployment goes only through a restricted deploy role.
- **Breaks**: If a build container escapes to the host and takes the instance credentials, the account boundary stops those credentials from reading production data.
- **Applies when**: All cloud projects
- **AWS**: Multiple accounts with AWS Organizations (prod / nonprod / build / log-archive / security); build instance roles do not include s3:GetObject or rds-db:connect on production resources
- **GCP**: Separate projects and folders per environment; do not grant build service accounts data roles in production projects; wrap production data in a VPC Service Controls perimeter
- **Alibaba Cloud**: Multiple accounts with Resource Directory; the RAM role on build ECS instances has no production OSS/RDS permissions
- **Self-hosted**: Isolate production and build machines physically or by network; do not store production database credentials on build machines
- **Verify**: aws iam simulate-principal-policy --policy-source-arn <build-role> --action-names s3:GetObject --resource-arns <prod-bucket-arn>; check the resource scope of build role policies in IaC
- **Source**: AWS Well-Architected SEC07-BP02; AWS Well-Architected SEC01-BP01

### HDATA-10 Keep databases and data warehouses off the public internet · default Must
- **Tags**: `postgres`, `mysql`, `redis`, `mongodb`, `elasticsearch`
- **Do**: Allow access to managed databases, caches, search engines and data warehouses only from private networks. Do not assign public IPs or add 0.0.0.0/0 to allowlists. Route operator access through a bastion, session manager or private connection.
- **Breaks**: Stops internet scanning, weak-password brute force and unauthenticated access from dumping the database directly.
- **Applies when**: Uses a database
- **AWS**: RDS PubliclyAccessible=false; security groups allow only the application security group; deploy OpenSearch inside the VPC; SSM Session Manager port forwarding
- **GCP**: Cloud SQL with Private IP only, no 0.0.0.0/0 in authorizedNetworks; do not grant allUsers on BigQuery datasets
- **Alibaba Cloud**: RDS allowlist without 0.0.0.0/0, no public endpoint; Redis/Elasticsearch accessible from the VPC only
- **Self-hosted**: Databases listen only on internal addresses (bind 127.0.0.1 / internal IP); firewall allows only application servers; set requirepass on Redis and do not expose 6379
- **Verify**: aws rds describe-db-instances --query 'DBInstances[?PubliclyAccessible==`true`].DBInstanceIdentifier'; gcloud sql instances list --format='table(name,settings.ipConfiguration.ipv4Enabled)'; nmap from outside for 3306/5432/6379/9200/27017
- **Source**: CIS AWS Foundations v3.0.0 2.3.3; CIS GCP Foundations v3.0.0 6.5; CIS GCP Foundations v3.0.0 6.6; CIS GCP Foundations v3.0.0 7.1; CIS Alibaba Cloud Foundation v2.0.0 6.2

### HDATA-11 Never make snapshots, images or backups public or share them loosely across accounts · default Must
- **Tags**: `cloud`, `selfhosted`
- **Do**: Do not make EBS/disk snapshots, AMIs/custom images or database snapshots public. Share across accounts only with designated backup or deploy accounts inside the organization, and audit the share list regularly.
- **Breaks**: Stops anyone from mounting a public snapshot and reading the database files, keys and source code on the disk.
- **Applies when**: Uses snapshots or custom images
- **AWS**: Turn on EC2 Block Public Access for AMIs and EBS snapshot block public access; Security Hub controls EC2.1, RDS.1
- **GCP**: Do not grant allUsers/allAuthenticatedUsers in image and snapshot IAM; restrict image sources with Organization Policy constraints/compute.trustedImageProjects
- **Alibaba Cloud**: Share ECS snapshots/custom images only with named accounts, never as public images; check sharing status regularly in Cloud Config
- **Self-hosted**: Do not put backup files in the web root or behind public download links
- **Verify**: aws ec2 get-snapshot-block-public-access-state; aws ec2 describe-snapshots --owner-ids self --restorable-by-user-ids all; gcloud compute images get-iam-policy <image>
- **Source**: AWS Well-Architected SEC08-BP04; AWS Well-Architected SEC07-BP02

### HDATA-12 Restrict data store resource policies to known networks and identities · default Should
- **Tags**: `object-storage`, `cloud`
- **Do**: Add resource policies to sensitive buckets, keys and data services that allow access only from named VPC endpoints or service perimeters and named roles. Leaked credentials then do not work from outside networks.
- **Breaks**: Stolen instance credentials or access keys are rejected by the resource policy when used from the attacker's own network, which limits data exfiltration.
- **Applies when**: Object storage/KMS holding sensitive data
- **AWS**: S3 bucket policy Deny when aws:SourceVpce/aws:SourceVpc does not match; use aws:SourceVpce in KMS key policies; VPC endpoint policies limited to resources in your organization (aws:ResourceOrgID)
- **GCP**: VPC Service Controls service perimeter including storage.googleapis.com, bigquery.googleapis.com, cloudkms.googleapis.com; define access levels in Access Context Manager
- **Alibaba Cloud**: OSS Bucket Policy with acs:SourceVpc / acs:SourceIp conditions; RAM policy condition acs:SourceVpc
- **Self-hosted**: Object storage listens only on the internal network; API gateway enforces a source IP allowlist
- **Verify**: aws s3api get-bucket-policy --bucket <b> | grep -E 'SourceVpce|SourceVpc'; gcloud access-context-manager perimeters list --policy <id>
- **Source**: AWS Well-Architected SEC08-BP04; Google Cloud Well-Architected Framework security pillar

### HDATA-13 Keep presigned URLs and share links short-lived and narrow · default Should
- **Tags**: `object-storage`
- **Do**: Use presigned URLs for object downloads and uploads. Set expiry in minutes for the use case (no more than 1 hour by default), and sign a single object and a single operation. Do not create long-lived share links.
- **Breaks**: Reduces the risk that a forwarded, logged or crawled share link stays downloadable for a long time.
- **Applies when**: Distributes files from object storage
- **AWS**: S3 presigned URL ExpiresIn ≤ 3600; sign with temporary role credentials (the link stops working when the credentials expire)
- **GCP**: Set a short --duration on Cloud Storage V4 signed URLs
- **Alibaba Cloud**: Set OSS signed URL Expires ≤ 3600 seconds and allow HTTPS only
- **Self-hosted**: Set an expiry with the Nginx secure_link module
- **Verify**: In the repo: grep -rnE 'ExpiresIn|expires_in|Expires=|signed_url|generate_presigned_url|signUrl' and check the expiry values
- **Source**: CIS Alibaba Cloud Foundation v2.0.0 5.5; CIS Alibaba Cloud Foundation v2.0.0 5.6

### HDATA-14 Minimize data and set per-type retention with automatic deletion · default Should
- **Tags**: `all`
- **Do**: Collect only the fields the business needs. Define a retention period for each data type and delete or archive automatically with lifecycle rules or scheduled jobs. Clean up departed users' accounts, expired orders and temporary export files on schedule.
- **Breaks**: Reduces how much data can be stolen in a breach and lowers the compliance risk of keeping personal data too long.
- **Applies when**: All projects
- **AWS**: S3 Lifecycle expiration rules; DynamoDB TTL; CloudWatch Logs retention
- **GCP**: Cloud Storage Object Lifecycle Management; BigQuery table/partition expiration; Firestore TTL policy
- **Alibaba Cloud**: OSS lifecycle rules; SLS Logstore data retention period; Tablestore data lifecycle
- **Self-hosted**: cron cleanup jobs + monthly partition drops in the database
- **Verify**: aws s3api get-bucket-lifecycle-configuration --bucket <b>; bq show --format=prettyjson <dataset> | grep -i expiration; check that every data type in the inventory has a retention field
- **Source**: AWS Well-Architected SEC07-BP04; NIST SP 800-92

### HDATA-15 Enforce multi-tenant data isolation in the data layer · default Should
- **Tags**: `multi-tenant`
- **Do**: Tag every record with a tenant ID and enforce isolation in the data layer: database row-level security (RLS), a database or schema per tenant, or per-tenant prefixes in storage policies. High-value tenants can get their own KMS key. Do not rely only on WHERE clauses in application code.
- **Breaks**: Stops one tenant's session or a single query bug from reading other tenants' data, and lets you destroy one tenant's data on its own.
- **Applies when**: Multi-tenant SaaS
- **AWS**: Aurora PostgreSQL RLS; DynamoDB with tenant ID as partition key + IAM condition dynamodb:LeadingKeys; S3 prefixes + ABAC (aws:PrincipalTag)
- **GCP**: Cloud SQL PostgreSQL RLS; per-tenant project/dataset isolation; IAM Conditions restricting by resource name prefix
- **Alibaba Cloud**: PolarDB/RDS PostgreSQL RLS; per-tenant OSS prefixes + RAM policies; a separate KMS key per tenant
- **Self-hosted**: PostgreSQL CREATE POLICY ... USING (tenant_id = current_setting('app.tenant_id'))
- **Verify**: SQL: SELECT relname, relrowsecurity FROM pg_class WHERE relrowsecurity; in the repo: grep -rn 'tenant_id' to confirm every data access path filters by tenant; cross-tenant access test cases
- **Source**: AWS Well-Architected SEC07-BP02; AWS Well-Architected SEC08-BP04

### HDATA-16 Log and alert on data exports, bulk downloads and object-level data access · default Should
- **Tags**: `pii`, `payments`, `object-storage`
- **Do**: Turn on object-level read/write auditing for sensitive buckets and data services. In the application, record the actor, scope and row count for CSV/report exports, bulk downloads and admin views of personal data. Alert on a threshold for large reads in a short time.
- **Breaks**: Makes data exfiltration detectable and traceable to a specific identity and time, so you can determine the scope of a leak afterwards.
- **Applies when**: Stores sensitive data
- **AWS**: CloudTrail S3 data events (GetObject/PutObject) with advanced event selectors; Macie; CloudWatch metric alarm on GetObject spikes
- **GCP**: Enable Cloud Audit Logs Data Access (DATA_READ/DATA_WRITE) for storage.googleapis.com and bigquery.googleapis.com; audit exports via BigQuery INFORMATION_SCHEMA.JOBS
- **Alibaba Cloud**: Ship OSS access logs / real-time log query to SLS; Data Security Center anomaly detection; SLS alert rules
- **Self-hosted**: MinIO audit log webhook; application writes export operations to an audit table
- **Verify**: aws cloudtrail get-event-selectors --trail-name <t>; gcloud projects get-iam-policy <p> --format=json | jq .auditConfigs; in the repo: check that code found by grep -rnE 'export|download' calls the audit log
- **Source**: CIS AWS Foundations v3.0.0 3.8; CIS AWS Foundations v3.0.0 3.9; CIS GCP Foundations v3.0.0 2.1; CIS Alibaba Cloud Foundation v2.0.0 5.3; OWASP Logging Vocabulary Cheat Sheet

### HDATA-17 Turn on DLP discovery and continuous scanning for sensitive data · default Should
- **Tags**: `pii`
- **Do**: Run sensitive data discovery on object storage and data warehouses on a schedule. When personal data shows up in an unexpected place (log bucket, temp bucket, public bucket), raise an alert and open a ticket.
- **Breaks**: Finds shadow data: personal data or keys that someone exported to the wrong place.
- **Applies when**: Handles personal data
- **AWS**: Amazon Macie automated sensitive data discovery; send Macie findings to Security Hub
- **GCP**: Sensitive Data Protection discovery (BigQuery, Cloud Storage, Cloud SQL); publish results to Security Command Center
- **Alibaba Cloud**: Data Security Center (DSC) sensitive data discovery and data security risk detection
- **Self-hosted**: Run open-source scanners on a schedule over backup or export directories (for example trufflehog for keys, Presidio for personal data)
- **Verify**: aws macie2 get-automated-discovery-configuration; gcloud dlp ... / check the discovery scan configuration in the console
- **Source**: CIS AWS Foundations v3.0.0 2.1.3; CIS GCP Foundations v3.0.0 7.4; AWS Well-Architected SEC07-BP03

### HDATA-18 Keep production data and database dumps out of build artifacts, images and CI caches · default Should
- **Tags**: `ci`, `docker`
- **Do**: Never bake database dumps, production config, .env files or real test data into image layers or CI artifacts. Give build caches and artifacts a short retention period and restrict access to project members.
- **Breaks**: Stops production data from leaking when someone reads the image registry or CI artifacts, including when the build service is compromised.
- **Applies when**: Has CI/CD and container images
- **AWS**: Private ECR repositories + image scanning; encrypt CodeBuild artifacts and set an S3 lifecycle
- **GCP**: Private Artifact Registry + vulnerability scanning; restrict access to Cloud Build logs and artifact buckets
- **Alibaba Cloud**: ACR Enterprise Edition private repositories and image scanning; artifact retention period in Alibaba Cloud DevOps (Yunxiao) pipelines
- **Self-hosted**: Exclude *.sql, *.dump, .env in .dockerignore; inspect layers with docker history
- **Verify**: Check .dockerignore and CI config in the repo: grep -nE '\.sql|\.dump|\.env' .dockerignore; inspect image layers with dive or docker history <image>; trufflehog docker --image <image>
- **Source**: AWS Well-Architected SEC07-BP02; AWS Well-Architected SEC11-BP07

### HDATA-19 Personal data compliance engineering: inventory, purpose, rights requests, deletion paths · default Should
- **Tags**: `pii`
- **Do**: Keep a record of personal data processing (fields, purpose, legal basis/consent, retention period, recipients). Implement APIs or ops procedures for access, correction, deletion and export. Deletion must cover replicas, search indexes, caches and the data warehouse, and you must document how data in backups expires.
- **Breaks**: Lowers the risk of compliance penalties and shrinks the leak surface caused by nobody knowing where personal data was copied.
- **Applies when**: Handles personal data (GDPR or PIPL applies)
- **Self-hosted**: Mark purpose and retention period for personal data fields in the data inventory; deletion jobs write audit records
- **Verify**: Check for user deletion/export endpoints and matching tests: grep -rnE 'delete_account|erase|export_user_data|dsar'
- **Source**: GDPR Art. 17; GDPR Art. 32; PIPL Article 51; AWS Well-Architected SEC07-BP04

### HDATA-20 Define data residency and cross-border transfer boundaries · default Should
- **Tags**: `pii`
- **Do**: Decide which regions store personal data and important data, and restrict usable regions in the cloud with organization policies. Include logs, backups, monitoring and third-party SaaS (error tracking, customer support, analytics) in the cross-border assessment.
- **Breaks**: Prevents personal data from being copied to foreign regions or third-party services without anyone noticing, which creates compliance risk.
- **Applies when**: Handles personal data from mainland China, or customers have data residency requirements
- **AWS**: SCP denying non-approved regions with aws:RequestedRegion; AWS Control Tower Region deny
- **GCP**: Restrict locations with Organization Policy constraints/gcp.resourceLocations
- **Alibaba Cloud**: Resource Directory control policies to restrict usable regions; choose mainland China regions for OSS/SLS
- **Self-hosted**: Choose in-country nodes for third-party SaaS or self-host (for example self-hosted Sentry)
- **Verify**: Run aws organizations list-policies --filter SERVICE_CONTROL_POLICY and check for aws:RequestedRegion; in the repo: grep -rnE 'sentry|datadog|segment|mixpanel' to list third parties that receive data abroad
- **Source**: PIPL Article 38; GDPR Art. 44; Google Cloud Well-Architected Framework security pillar

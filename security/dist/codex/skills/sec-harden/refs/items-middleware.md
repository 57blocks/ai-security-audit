# Databases, caches, queues and storage

Items `HMW-01`…`HMW-28`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HMW-01 Keep PostgreSQL/MySQL off the public internet; reachable only from private networks and allowed security groups · default Must
- **Tags**: `postgres`, `mysql`
- **Do**: Disable public access on database instances. Security groups/firewalls allow only the application subnet or application security group. Operator access goes through a bastion/SSM/IAP/Cloud SQL Auth Proxy.
- **Breaks**: Blocks internet scanning, brute force and direct 0-day attacks on the database.
- **Applies when**: Uses PostgreSQL/MySQL
- **AWS**: RDS PubliclyAccessible=false; DB subnet group in private subnets
- **GCP**: Cloud SQL with Private IP only; org policy sql.restrictPublicIp; no 0.0.0.0/0 authorized networks
- **Alibaba Cloud**: Do not request a public endpoint for RDS; whitelist excludes 0.0.0.0/0; use a VPC
- **Self-hosted**: Bind listen_addresses / bind-address to an internal IP; pg_hba.conf contains no 0.0.0.0/0
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,PubliclyAccessible]'; gcloud sql instances describe X --format='value(settings.ipConfiguration)'; grep -nE '^listen_addresses|bind-address' postgresql.conf my.cnf
- **Source**: CIS AWS Foundations Benchmark v3.0.0 2.3.3; AWS Security Hub control RDS.2; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.5; CIS PostgreSQL Benchmark; CIS MySQL Benchmark

### HMW-02 Require TLS with certificate verification for database connections · default Should
- **Tags**: `postgres`, `mysql`
- **Do**: The server requires encrypted connections. Clients use sslmode=verify-full / ssl-mode=VERIFY_IDENTITY with a configured CA.
- **Breaks**: Prevents internal eavesdropping or man-in-the-middle capture of database credentials and data.
- **Applies when**: Uses PostgreSQL/MySQL
- **AWS**: PostgreSQL parameter group rds.force_ssl=1; MySQL require_secure_transport=ON
- **GCP**: Cloud SQL sslMode=ENCRYPTED_ONLY or TRUSTED_CLIENT_CERTIFICATE_REQUIRED
- **Alibaba Cloud**: Enable SSL encryption on RDS and download the CA
- **Self-hosted**: PostgreSQL ssl=on + hostssl in pg_hba; MySQL require_secure_transport=ON
- **Verify**: grep -rnE 'sslmode=(disable|allow|prefer)|ssl=false|useSSL=false' .; psql -c 'SHOW ssl;'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.4; CIS PostgreSQL Benchmark; CIS MySQL Benchmark

### HMW-03 Separate application, migration and admin database accounts · default Must
- **Tags**: `postgres`, `mysql`
- **Do**: The application runtime account has only DML rights (SELECT/INSERT/UPDATE/DELETE). DDL runs under a migration account used only in migration jobs. The master/root account is for emergencies only, with its credentials stored separately.
- **Breaks**: SQL injection or leaked app credentials cannot DROP tables, create functions, read other databases or escalate privileges.
- **Applies when**: Uses a relational database
- **AWS**: Keep the RDS master user only in Secrets Manager; never give it to the application
- **GCP**: Do not use the default Cloud SQL postgres/root user for the application
- **Alibaba Cloud**: Do not use the RDS privileged account for the application; create standard accounts
- **Self-hosted**: CREATE ROLE app_rw LOGIN; GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA app TO app_rw;
- **Verify**: grep -rnE 'DATABASE_URL|DB_USER' . to see whether it is postgres/root/admin; psql -c '\du'; MySQL: SELECT user,host,Super_priv FROM mysql.user;
- **Source**: CIS PostgreSQL Benchmark; CIS MySQL Benchmark; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.1.1

### HMW-04 Grant only the needed database/table/schema rights; revoke PUBLIC defaults · default Should
- **Tags**: `postgres`, `mysql`, `multi-tenant`
- **Do**: In PostgreSQL, revoke CREATE on the public schema and CONNECT/TEMP on the database from PUBLIC. In MySQL, do not grant *.* privileges, FILE, SUPER or PROCESS. Give each tenant or service its own database or schema.
- **Breaks**: Limits the data one service account can read or write, and blocks reading or writing server files via FILE/COPY PROGRAM.
- **Applies when**: Uses a relational database
- **GCP**: Cloud SQL MySQL local_infile=off、skip_show_database=on
- **Self-hosted**: REVOKE CREATE ON SCHEMA public FROM PUBLIC; REVOKE ALL ON DATABASE db FROM PUBLIC; MySQL local_infile=0
- **Verify**: psql -c '\dp'; MySQL: SHOW GRANTS FOR 'app'@'%'; check for ON *.* or FILE
- **Source**: CIS PostgreSQL Benchmark; CIS MySQL Benchmark; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.1.2; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.1.3

### HMW-05 Strong database authentication: no trust or empty passwords; use scram-sha-256 · default Must
- **Tags**: `postgres`, `mysql`, `selfhosted`
- **Do**: pg_hba.conf does not use trust or password (cleartext); use scram-sha-256 throughout. In MySQL, delete anonymous users and empty-password accounts, and allow root only from localhost.
- **Breaks**: Stops passwordless or weak-hash authentication from being exploited directly.
- **Applies when**: Self-hosted databases, or databases with configurable authentication
- **Self-hosted**: password_encryption=scram-sha-256; pg_hba METHOD=scram-sha-256; MySQL: DELETE FROM mysql.user WHERE user='';
- **Verify**: grep -vE '^#' pg_hba.conf | grep -E 'trust|password$'; MySQL: SELECT user,host FROM mysql.user WHERE authentication_string='' OR user='';
- **Source**: CIS PostgreSQL Benchmark; CIS MySQL Benchmark

### HMW-06 Database audit logging, encrypted backups and deletion protection · default Should
- **Tags**: `postgres`, `mysql`
- **Do**: Enable connection/DDL auditing (pgaudit, MySQL audit log). Encrypt automatic backups and copy them cross-account or cross-region. Enable deletion protection.
- **Breaks**: After an attack you can trace actions and restore data, and one command cannot delete both the database and its backups.
- **Applies when**: Uses a relational database
- **AWS**: RDS DeletionProtection, encrypted snapshots, AWS Backup cross-account vault lock; pgaudit parameters
- **GCP**: Cloud SQL automated backups, deletion_protection, cloudsql.enable_pgaudit=on, log_connections=on
- **Alibaba Cloud**: RDS SQL audit, backup encryption, cross-region backup, release protection
- **Self-hosted**: pgaudit + pgBackRest encrypted backups to an off-site location
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].[DeletionProtection,BackupRetentionPeriod]'; gcloud sql instances describe X --format='value(settings.backupConfiguration.enabled)'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.2.2; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.2.8; CIS Google Cloud Platform Foundation Benchmark v4.0.0 6.7; CIS AWS Foundations Benchmark v3.0.0 2.3.1

### HMW-07 Keep Redis off the public internet; leave protected-mode on and bind to internal addresses · default Must
- **Tags**: `redis`
- **Do**: Bind only to internal/loopback addresses, keep protected-mode yes, and let security groups allow only the application. Never disable protected-mode or bind 0.0.0.0 just to "get it to connect".
- **Breaks**: Blocks the classic intrusion chain where an unauthenticated public Redis is used to write SSH keys, crontabs or webshells.
- **Applies when**: Uses Redis
- **AWS**: Place ElastiCache in private subnets; security group allows only the application SG
- **GCP**: Memorystore with private service access only (PSA/PSC)
- **Alibaba Cloud**: Tair/Redis in a VPC; whitelist excludes 0.0.0.0/0
- **Self-hosted**: redis.conf: bind 127.0.0.1 10.x.x.x; protected-mode yes; run as the non-root redis user
- **Verify**: grep -nE '^(bind|protected-mode)' redis.conf; redis-cli -h PUBLIC_IP ping (should be unreachable from outside); ps -o user= -C redis-server
- **Source**: Redis official docs: Redis security (Network security / Protected mode)

### HMW-08 Enable Redis ACLs: one user per app, restricted commands and key prefixes, default user disabled · default Must
- **Tags**: `redis`
- **Do**: On Redis 6+, use ACLs and create a user per application, for example user app on >pwd ~app:* &app:* +@read +@write -@dangerous. Turn the default user off or give it a strong password. This replaces the old single requirepass.
- **Breaks**: A leaked credential or exploited app cannot run dangerous commands or access other applications' keys.
- **Applies when**: Uses Redis
- **AWS**: ElastiCache RBAC (User Groups, Access String) + AUTH, or IAM authentication
- **GCP**: Memorystore for Redis AUTH; IAM authentication on Memorystore for Redis Cluster
- **Alibaba Cloud**: Tair/Redis account management with read-only/read-write accounts
- **Self-hosted**: aclfile /etc/redis/users.acl; ACL SETUSER default off
- **Verify**: redis-cli ACL LIST; redis-cli ACL WHOAMI; grep -nE '^(requirepass|aclfile|user )' redis.conf
- **Source**: Redis official docs: Redis security (Authentication); Redis official docs: ACL

### HMW-09 Disable dangerous Redis commands: CONFIG/FLUSHALL/FLUSHDB/DEBUG/MODULE/EVAL/KEYS · default Must
- **Tags**: `redis`
- **Do**: Deny them via ACL -@dangerous -config -flushall -flushdb -module -debug -eval (-eval only when Lua is not used). On Redis 7+, keep enable-debug-command no and enable-module-command no. Older versions can use rename-command, which upstream marks as deprecated; prefer ACLs.
- **Breaks**: Cuts the chains of writing arbitrary files via CONFIG SET dir/dbfilename, RCE by loading a malicious .so via MODULE LOAD, and wiping data with FLUSHALL.
- **Applies when**: Uses Redis
- **AWS**: ElastiCache disables CONFIG and similar commands by default; use -@dangerous in the RBAC Access String
- **GCP**: Managed Memorystore already restricts CONFIG and other admin commands
- **Alibaba Cloud**: In the Tair/Redis console, use parameter #no_loose_disabled-commands to disable flushall, flushdb, keys and others
- **Self-hosted**: ACL SETUSER app -@dangerous; enable-debug-command no; enable-module-command no; rename-command CONFIG "" (older versions)
- **Verify**: redis-cli -u redis://app:pwd@host CONFIG GET dir (should return NOPERM); grep -nE 'enable-(debug|module)-command|rename-command' redis.conf
- **Source**: Redis official docs: Redis security (Disallowing specific commands / Code security); Redis official docs: ACL

### HMW-10 Enable Redis TLS and encryption at rest · default Should
- **Tags**: `redis`
- **Do**: Enable TLS for clients, replication and the cluster bus. On managed services, enable in-transit and at-rest encryption.
- **Breaks**: Prevents internal eavesdropping on AUTH passwords and on session tokens held in the cache.
- **Applies when**: Uses Redis with cross-host traffic
- **AWS**: ElastiCache TransitEncryptionEnabled=true、AtRestEncryptionEnabled=true
- **GCP**: Memorystore transit-encryption-mode=SERVER_AUTHENTICATION
- **Alibaba Cloud**: Enable SSL encryption and TDE on Tair/Redis
- **Self-hosted**: tls-port 6379; port 0; tls-replication yes; tls-cluster yes
- **Verify**: aws elasticache describe-replication-groups --query 'ReplicationGroups[].[ReplicationGroupId,TransitEncryptionEnabled,AtRestEncryptionEnabled]'; grep -nE '^(tls-port|port )' redis.conf
- **Source**: Redis official docs: Redis security (TLS support); Redis official docs: TLS

### HMW-11 Enable MongoDB authentication and RBAC; keep it off the public internet · default Must
- **Tags**: `mongodb`
- **Do**: Set security.authorization: enabled and bind net.bindIp to internal addresses only. Application users get readWrite only on their own database. Keep admin users separate from application users.
- **Breaks**: Blocks the common incident of unauthenticated public MongoDB instances being wiped for ransom.
- **Applies when**: Uses MongoDB
- **AWS**: DocumentDB in private subnets with TLS enforced
- **GCP**: MongoDB Atlas on GCP: IP Access List excludes 0.0.0.0/0; use Private Endpoint
- **Alibaba Cloud**: ApsaraDB for MongoDB in a VPC with a whitelist
- **Self-hosted**: mongod.conf: security.authorization: enabled; net.bindIp: 127.0.0.1,10.x.x.x
- **Verify**: grep -nE 'authorization|bindIp' /etc/mongod.conf; mongosh --eval 'db.getUsers()' to check roles; an unauthenticated mongosh host --eval 'db.adminCommand({listDatabases:1})' should fail
- **Source**: MongoDB docs: Security Checklist; CIS MongoDB Benchmark

### HMW-12 Require TLS and SCRAM-SHA-256 authentication on MongoDB · default Should
- **Tags**: `mongodb`
- **Do**: Set net.tls.mode: requireTLS and use SCRAM-SHA-256 or x.509 authentication. Replica set internal authentication uses keyFile or x.509.
- **Breaks**: Prevents credentials and data from being sniffed on the network and stops forged replica set members.
- **Applies when**: Uses MongoDB
- **AWS**: DocumentDB parameter tls=enabled
- **GCP**: Atlas uses TLS by default
- **Alibaba Cloud**: Enable SSL on ApsaraDB for MongoDB
- **Self-hosted**: net.tls.mode: requireTLS; security.keyFile or clusterAuthMode: x509
- **Verify**: grep -nE 'tls|keyFile|clusterAuthMode' /etc/mongod.conf; grep -rn 'mongodb://' . and check for tls=true
- **Source**: MongoDB docs: Security Checklist; CIS MongoDB Benchmark

### HMW-13 Disable MongoDB server-side JavaScript and enable auditing · default Nice
- **Tags**: `mongodb`
- **Do**: Set security.javascriptEnabled: false when $where/mapReduce are not used. Enable auditLog on Enterprise Edition/Atlas.
- **Breaks**: Reduces the server-side code execution surface during NoSQL injection and makes actions traceable.
- **Applies when**: Uses MongoDB
- **AWS**: Enable DocumentDB audit_logs export to CloudWatch
- **GCP**: Atlas Database Auditing
- **Alibaba Cloud**: ApsaraDB for MongoDB audit logs
- **Self-hosted**: security.javascriptEnabled: false; auditLog.destination: file
- **Verify**: grep -n javascriptEnabled /etc/mongod.conf; grep -rn '\$where' src/
- **Source**: MongoDB docs: Security Checklist; CIS MongoDB Benchmark

### HMW-14 Kafka: SASL/mTLS authentication and TLS encryption; no PLAINTEXT listeners · default Must
- **Tags**: `kafka`
- **Do**: listeners use only SASL_SSL or SSL, with SASL mechanism SCRAM-SHA-512 or OAUTHBEARER. Inter-broker traffic is also encrypted and authenticated.
- **Breaks**: Stops any internal host from anonymously producing or consuming messages or impersonating a broker.
- **Applies when**: Uses Kafka
- **AWS**: MSK with IAM access control or SASL/SCRAM (passwords in Secrets Manager); disable unauthenticated access; ClientBroker=TLS
- **GCP**: Google Cloud Managed Service for Apache Kafka (IAM/SASL authentication) or Confluent Cloud API keys + Private Service Connect
- **Alibaba Cloud**: ApsaraMQ for Kafka with a SASL_SSL endpoint, accessed inside the VPC
- **Self-hosted**: listeners=SASL_SSL://:9093; sasl.enabled.mechanisms=SCRAM-SHA-512; security.inter.broker.protocol=SASL_SSL
- **Verify**: grep -nE '^(listeners|advertised.listeners|security.inter.broker.protocol|sasl.enabled.mechanisms)' server.properties; aws kafka describe-cluster --cluster-arn X --query 'ClusterInfo.ClientAuthentication'
- **Source**: Apache Kafka docs: Security (Encryption and Authentication using SSL / SASL); AWS MSK docs: Authentication and authorization

### HMW-15 Kafka ACL authorization: default deny, grant per topic and consumer group · default Must
- **Tags**: `kafka`
- **Do**: Configure an authorizer (StandardAuthorizer on KRaft) with allow.everyone.if.no.acl.found=false. Each service gets Read/Write only on its own topics and Read on its own group. super.users contains only operator identities.
- **Breaks**: One leaked service credential cannot read other business topics (such as order or withdrawal events) or inject forged messages.
- **Applies when**: Uses Kafka
- **AWS**: MSK IAM policy kafka-cluster:ReadData/WriteData scoped to topic ARNs
- **GCP**: Managed Kafka with scoped IAM roles
- **Alibaba Cloud**: Kafka SASL users + ACL authorization
- **Self-hosted**: authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer; allow.everyone.if.no.acl.found=false; kafka-acls.sh --add --allow-principal User:svc --operation Read --topic orders
- **Verify**: grep -nE 'authorizer.class.name|allow.everyone.if.no.acl.found|super.users' server.properties; kafka-acls.sh --bootstrap-server X --list
- **Source**: Apache Kafka docs: Security (Authorization and ACLs)

### HMW-16 Keep Kafka management, ZooKeeper and controllers internal; require auth on admin UIs · default Should
- **Tags**: `kafka`
- **Do**: ZooKeeper/KRaft controller ports are reachable only from brokers. Kafka UI/AKHQ/Connect REST require authentication and are never exposed publicly (the Kafka Connect REST API can read and write any connector config).
- **Breaks**: Stops attackers from changing the cluster through unauthenticated admin interfaces, or achieving code execution or data exfiltration via Connect.
- **Applies when**: Uses Kafka and related components
- **AWS**: MSK Connect in private subnets
- **Self-hosted**: Enable BasicAuth on Connect via rest.extension.classes, or put it behind an authenticating reverse proxy; enable SASL and TLS on ZooKeeper
- **Verify**: nmap -p 2181,8083,9000,8080 against public IPs; grep -rn 'listeners=' connect-distributed.properties
- **Source**: Apache Kafka docs: Security; Apache Kafka docs: Kafka Connect (REST API)

### HMW-17 RabbitMQ: remove or disable guest; separate users and vhosts per application · default Must
- **Tags**: `rabbitmq`
- **Do**: Delete guest, or keep the loopback_users restriction. Give each application its own user and vhost, with configure/write/read permissions limited by regex to its own exchanges and queues.
- **Breaks**: Blocks default-credential logins and cross-application reading or publishing of messages.
- **Applies when**: Uses RabbitMQ
- **AWS**: Amazon MQ for RabbitMQ private broker with separate users
- **Alibaba Cloud**: ApsaraMQ for RabbitMQ static username/password authorized per vhost
- **Self-hosted**: rabbitmqctl delete_user guest; rabbitmqctl set_permissions -p app_vhost app '^app\.' '^app\.' '^app\.'
- **Verify**: rabbitmqctl list_users; rabbitmqctl list_permissions -p VHOST; grep -n loopback_users rabbitmq.conf
- **Source**: RabbitMQ docs: Access Control (Authentication, Authorisation)

### HMW-18 RabbitMQ: enable TLS, keep the management plugin private, grant admin tags sparingly · default Should
- **Tags**: `rabbitmq`
- **Do**: AMQP listens only on 5671 TLS (listeners.tcp = none). The management UI on 15672 is reachable only from the internal network/VPN, and only operator users get the administrator tag. Erlang distribution ports and epmd are not exposed, and the erlang cookie has permissions 0400.
- **Breaks**: Prevents credential sniffing and node takeover via the management API or Erlang distribution port (a leaked cookie allows RCE).
- **Applies when**: Uses RabbitMQ
- **AWS**: Disable public access on Amazon MQ (PubliclyAccessible=false)
- **Alibaba Cloud**: Use a VPC endpoint for ApsaraMQ for RabbitMQ
- **Self-hosted**: listeners.ssl.default = 5671; listeners.tcp = none; management.ssl.port; firewall blocks 4369/25672
- **Verify**: grep -nE 'listeners\.(tcp|ssl)|management\.' rabbitmq.conf; rabbitmqctl list_users and check the administrator tag; ls -l /var/lib/rabbitmq/.erlang.cookie
- **Source**: RabbitMQ docs: TLS Support; RabbitMQ docs: Networking and RabbitMQ; RabbitMQ docs: Management Plugin

### HMW-19 Elasticsearch/OpenSearch: enable security features (auth, TLS, no public access) · default Must
- **Tags**: `elasticsearch`
- **Do**: On Elasticsearch, keep xpack.security.enabled: true and enable TLS on both HTTP and transport layers. On OpenSearch, enable the Security plugin. Ports 9200/9300 are reachable only from private networks, and Kibana/Dashboards also require authentication.
- **Breaks**: Blocks large-scale data leaks and ransom index deletion from unauthenticated public ES clusters.
- **Applies when**: Uses Elasticsearch/OpenSearch
- **AWS**: OpenSearch Service VPC domain, Fine-grained access control, node-to-node encryption, EnforceHTTPS
- **GCP**: Elastic Cloud on GCP with Private Service Connect + IP filter
- **Alibaba Cloud**: Alibaba Cloud Elasticsearch with private access; public whitelist disabled
- **Self-hosted**: xpack.security.enabled: true; xpack.security.http.ssl.enabled: true; xpack.security.transport.ssl.enabled: true; bind network.host to an internal address
- **Verify**: curl -s http://HOST:9200/_cat/indices (should return 401); grep -nE 'xpack.security|network.host' elasticsearch.yml; aws opensearch describe-domain --domain-name X --query 'DomainStatus.[VPCOptions,AdvancedSecurityOptions.Enabled]'
- **Source**: Elastic docs: Secure the Elastic Stack; AWS OpenSearch Service docs: Fine-grained access control

### HMW-20 ES/OpenSearch apps use least-privilege roles or API keys, not the elastic superuser · default Should
- **Tags**: `elasticsearch`
- **Do**: Create a role per application, or a scoped API key, with read/write/create_index only on the specified index patterns. Use the elastic/admin superuser only for emergency operations.
- **Breaks**: A leaked app credential cannot delete all indices, read other business indices or change cluster settings.
- **Applies when**: Uses Elasticsearch/OpenSearch
- **AWS**: OpenSearch FGAC role mapping to IAM roles
- **Alibaba Cloud**: Enable RBAC on Alibaba Cloud ES and create custom roles
- **Self-hosted**: POST /_security/api_key with role_descriptors restricting indices
- **Verify**: grep -rnE 'elastic:|ELASTIC_PASSWORD|admin:admin' .; GET /_security/role
- **Source**: Elastic docs: User authorization / Defining roles; AWS OpenSearch Service docs: Fine-grained access control

### HMW-21 ES/OpenSearch audit logging and snapshot repository protection · default Nice
- **Tags**: `elasticsearch`
- **Do**: Enable security audit logs (authentication failures, permission denials, index deletions). Store snapshots in a dedicated bucket with versioning/object lock, where the cluster role can write but not delete.
- **Breaks**: Unusual queries are traceable, and data can be restored from snapshots after ransom deletion.
- **Applies when**: Uses Elasticsearch/OpenSearch
- **AWS**: OpenSearch audit logs sent to CloudWatch; automated snapshots
- **Alibaba Cloud**: Alibaba Cloud ES audit logs and automated snapshots
- **Self-hosted**: xpack.security.audit.enabled: true
- **Verify**: grep -n 'audit' elasticsearch.yml; GET _snapshot
- **Source**: Elastic docs: Enable audit logging; AWS OpenSearch Service docs: Monitoring audit logs

### HMW-22 Block public access to object storage at the account level · default Must
- **Tags**: `object-storage`
- **Do**: Turn on Block Public Access / Public Access Prevention at both account and bucket level. Serve static assets that must be public through a CDN (OAC/signing), not a public bucket.
- **Breaks**: Blocks, in one step, data exposure caused by mistaken ACLs or bucket policies.
- **Applies when**: Uses object storage
- **AWS**: aws s3control put-public-access-block --account-id X with all four settings true; CloudFront OAC
- **GCP**: Org policy storage.publicAccessPrevention; bucket --public-access-prevention
- **Alibaba Cloud**: OSS Block Public Access (account level/bucket level); private bucket ACL
- **Self-hosted**: Set no anonymous policy on MinIO: mc anonymous set none
- **Verify**: aws s3control get-public-access-block --account-id X; gcloud storage buckets describe gs://B --format='value(iamConfiguration.publicAccessPrevention)'; ossutil bucket-policy / check in the console
- **Source**: CIS AWS Foundations Benchmark v3.0.0 2.1.4; AWS Security Hub control S3.1; CIS Google Cloud Platform Foundation Benchmark v4.0.0 5.1; CIS Alibaba Cloud Foundation Benchmark v2.0.0; Alibaba Cloud OSS docs: Block public access

### HMW-23 Bucket policies enforce TLS and restrict sources; disable ACLs and use IAM only · default Should
- **Tags**: `object-storage`
- **Do**: Bucket policies deny aws:SecureTransport=false. Sensitive buckets allow access only from specified VPC endpoints/roles. Disable object ACLs (Bucket owner enforced / uniform bucket-level access).
- **Breaks**: Blocks cleartext transfer and accidental grants through legacy ACLs; stolen credentials do not work outside the VPC.
- **Applies when**: Uses object storage
- **AWS**: Deny aws:SecureTransport=false; ObjectOwnership=BucketOwnerEnforced; aws:SourceVpce condition
- **GCP**: uniform bucket-level access; VPC Service Controls
- **Alibaba Cloud**: Bucket Policy restricted by acs:SourceVpc; HTTPS-only OSS access
- **Verify**: aws s3api get-bucket-policy --bucket B | grep SecureTransport; aws s3api get-bucket-ownership-controls --bucket B; gcloud storage buckets describe gs://B --format='value(iamConfiguration.uniformBucketLevelAccess)'
- **Source**: CIS AWS Foundations Benchmark v3.0.0 2.1.1; AWS Security Hub control S3.5; AWS S3 docs: Controlling ownership of objects

### HMW-24 Versioning, object lock and deletion protection on critical buckets; back up cross-account · default Should
- **Tags**: `object-storage`
- **Do**: Enable versioning on business data, tfstate and audit log buckets. Enable Object Lock (compliance mode) or retention policies on compliance/backup buckets. Replicate backups to a separate backup account.
- **Breaks**: An attacker with write access cannot permanently delete data or encrypt it for ransom.
- **Applies when**: Uses object storage for business data or backups
- **AWS**: Versioning + MFA Delete or Object Lock; S3 Replication to the backup account
- **GCP**: Object Versioning、Bucket Lock retention policy、soft delete
- **Alibaba Cloud**: OSS versioning, compliance retention policy (WORM), cross-region replication
- **Self-hosted**: MinIO versioning + object locking
- **Verify**: aws s3api get-bucket-versioning --bucket B; aws s3api get-object-lock-configuration --bucket B; gcloud storage buckets describe gs://B --format='value(versioning,retentionPolicy)'
- **Source**: CIS AWS Foundations Benchmark v3.0.0 2.1.2; AWS S3 docs: Using S3 Object Lock; Google Cloud Storage docs: Bucket Lock

### HMW-25 Default encryption and access logging for object storage · default Nice
- **Tags**: `object-storage`
- **Do**: Buckets use SSE-KMS/CMEK encryption by default. Sensitive buckets enable server access logs or data event logs (object-level read/write auditing).
- **Breaks**: Unusual bulk downloads are traceable, and leaked data at rest has an extra layer of encryption.
- **Applies when**: Uses object storage
- **AWS**: Default SSE-KMS + Bucket Key; CloudTrail S3 data events
- **GCP**: CMEK default key; Data Access audit logs
- **Alibaba Cloud**: OSS server-side encryption with KMS; OSS access logs shipped to SLS
- **Self-hosted**: MinIO SSE-KMS (KES)
- **Verify**: aws s3api get-bucket-encryption --bucket B; aws cloudtrail get-event-selectors --trail-name T
- **Source**: AWS Security Hub control S3.22; AWS Security Hub control S3.23; Alibaba Cloud OSS docs: Server-side encryption

### HMW-26 Keep middleware admin consoles and dashboards off the public internet · default Must
- **Tags**: `postgres`, `mysql`, `redis`, `mongodb`, `kafka`, `rabbitmq`, `elasticsearch`
- **Do**: Never deploy phpMyAdmin, pgAdmin, Adminer, RedisInsight, Mongo Express, Kibana, RabbitMQ Management or Kafka UI on the public internet; put them behind an SSO reverse proxy or VPN.
- **Breaks**: Blocks direct control of the data layer through weak passwords or known vulnerabilities in admin panels.
- **Applies when**: Any middleware admin UI is deployed
- **AWS**: Private subnets only, with SSM port forwarding or ALB + OIDC authentication
- **GCP**: Identity-Aware Proxy (IAP)
- **Alibaba Cloud**: Internal network only, accessed through a bastion host
- **Self-hosted**: oauth2-proxy / Cloudflare Access / Tailscale
- **Verify**: grep -rnE 'phpmyadmin|pgadmin|adminer|mongo-express|redisinsight|kafka-ui|akhq' docker-compose*.yml k8s/ and check whether port mappings bind 0.0.0.0; nmap public IPs
- **Source**: Redis official docs: Redis security (Security model); Elastic docs: Secure the Elastic Stack; RabbitMQ docs: Management Plugin

### HMW-27 Do not map middleware ports to the host's public interface in container setups · default Must
- **Tags**: `docker`, `selfhosted`
- **Do**: In docker-compose, do not write ports: "5432:5432" for databases, caches or MQs (it binds 0.0.0.0 by default); write 127.0.0.1:5432:5432 if needed. Note that ports published by Docker bypass ufw.
- **Breaks**: Avoids the common mistake of "I thought ufw was protecting it, but the Docker port was open to the internet".
- **Applies when**: Self-hosted/VPS deployments of middleware with Docker
- **AWS**: Security groups as a backstop, allowing only necessary ports
- **GCP**: VPC firewall rules as a backstop
- **Alibaba Cloud**: Security groups as a backstop
- **Self-hosted**: Bind ports to 127.0.0.1, or publish no ports and use only internal networks; add rules to the DOCKER-USER chain
- **Verify**: grep -nE '^\s*-\s*"?[0-9]+:(5432|3306|6379|27017|9092|5672|15672|9200)' docker-compose*.yml; ss -lntp | grep -E '0.0.0.0:(5432|3306|6379|27017|9200)'
- **Source**: Docker docs: Packet filtering and firewalls; Redis official docs: Redis security (Network security)

### HMW-28 Patch managed middleware promptly and enable automatic minor version upgrades · default Should
- **Tags**: `postgres`, `mysql`, `redis`, `mongodb`, `kafka`, `rabbitmq`, `elasticsearch`
- **Do**: Enable automatic minor version upgrades and maintenance windows on RDS/Cloud SQL/ApsaraDB. For self-hosted middleware, subscribe to security advisories and update monthly.
- **Breaks**: Shrinks the window for exploiting known CVEs (such as Redis Lua sandbox escapes).
- **Applies when**: Uses any middleware
- **AWS**: RDS AutoMinorVersionUpgrade=true; ElastiCache service updates
- **GCP**: Cloud SQL maintenance window
- **Alibaba Cloud**: Automatic minor version upgrades on RDS/Tair
- **Self-hosted**: Subscribe to Redis/PostgreSQL/Elastic security advisories and run supported versions
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].AutoMinorVersionUpgrade'; redis-cli INFO server | grep redis_version
- **Source**: CIS AWS Foundations Benchmark v3.0.0 2.3.2; AWS Security Hub control RDS.13

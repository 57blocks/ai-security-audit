# Hosts and servers

Items `HHOST-01`…`HHOST-21`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HHOST-01 Give each host class a dedicated least-privilege instance identity; no default service accounts or admin rights · default Must
- **Tags**: `cloud`
- **Do**: Grant an instance role only the specific actions and resources its workload needs. For example, a build host can push only to named ECR repositories, and an app host cannot pull every repository or read every secret. On GCP, do not use the Compute Engine default service account or the full cloud-platform scope. On Alibaba Cloud, do not attach AdministratorAccess to instance RAM roles.
- **Breaks**: If instance credentials are stolen, the attacker is limited to that host's own workload scope and cannot take over the cloud account or image registry.
- **Applies when**: All projects that attach a cloud identity to instances or nodes
- **AWS**: Least-privilege EC2 instance profile role + permissions boundary; IAM Access Analyzer generates policies from CloudTrail
- **GCP**: Bind a custom service account to the instance with minimal scopes; Org Policy iam.automaticIamGrantsForDefaultServiceAccounts stops the default SA from getting Editor automatically
- **Alibaba Cloud**: ECS instance RAM role grants only the required Action/Resource; never AdministratorAccess
- **Self-hosted**: Cloud API keys on the host use single-purpose sub-accounts or tokens
- **Verify**: aws iam list-attached-role-policies --role-name <instance-role> (must not include AdministratorAccess/PowerUserAccess/*FullAccess); gcloud compute instances list --format='table(name,serviceAccounts[].email,serviceAccounts[].scopes)' (must not show -compute@developer.gserviceaccount.com or cloud-platform)
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.1; CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.2; CIS Google Cloud Platform Foundation Benchmark v3.0.0 1.5; AWS Well-Architected Security Pillar SEC03-BP02 Grant least privilege access; NIST SP 800-53 Rev.5 AC-6

### HHOST-02 No SSH by default; use session manager. If sshd must stay, disable root and passwords and limit to named groups · default Must
- **Tags**: `cloud`, `selfhosted`
- **Do**: Prefer removing sshd or not opening 22, and use SSM Session Manager, GCP OS Login + IAP or Alibaba Cloud Assistant session management. If sshd stays, set PermitRootLogin no, PasswordAuthentication no, KbdInteractiveAuthentication no, an AllowGroups limit, MaxAuthTries 4, and disable X11/agent forwarding. On GCP, enable OS Login and block project-level SSH keys.
- **Breaks**: Eliminates SSH brute force, long-lived leaked keys and shared root logins. Every login is tied to a personal identity and can be revoked immediately.
- **Applies when**: All Linux hosts
- **AWS**: AWS Systems Manager Session Manager (session logs to S3/CloudWatch); EC2 Instance Connect
- **GCP**: enable-oslogin=TRUE (project metadata or Org Policy compute.requireOsLogin); block-project-ssh-keys=TRUE
- **Alibaba Cloud**: Cloud Assistant session management; ECS uses key pairs with password login disabled
- **Self-hosted**: Configure /etc/ssh/sshd_config per CIS, with fail2ban or Teleport
- **Verify**: sshd -T | grep -Ei 'permitrootlogin|passwordauthentication|kbdinteractiveauthentication|allowgroups|maxauthtries|x11forwarding'; gcloud compute project-info describe --format='value(commonInstanceMetadata.items)' and check enable-oslogin
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.3; CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.4; CIS Ubuntu Linux 22.04 LTS Benchmark (SSH Server configuration section); AWS Well-Architected Security Pillar SEC06-BP03 Reduce manual management and interactive access; NIST SP 800-53 Rev.5 AC-17

### HHOST-03 Apply OS security patches automatically, scan for vulnerabilities continuously, and set fix deadlines · default Must
- **Tags**: `cloud`, `selfhosted`, `k8s`
- **Do**: Enable automatic security updates (unattended-upgrades / dnf-automatic) or patch in batches through a patch management service during maintenance windows. Turn on host vulnerability scanning and fix Critical within 7 days and High within 30 days. Schedule kernel patches that need a reboot into the window.
- **Breaks**: Closes the window for exploiting known kernel and system component bugs, including kernel container escapes and sudo/glibc privilege escalation.
- **Applies when**: All self-managed hosts (including K8s nodes)
- **AWS**: AWS Systems Manager Patch Manager; Amazon Inspector EC2 scanning
- **GCP**: VM Manager OS patch management; Security Command Center vulnerability findings
- **Alibaba Cloud**: Security Center vulnerability fixing (CIS compliance package rule "ECS vulnerabilities fixed"); CloudOps Orchestration Service (OOS) batch patching
- **Self-hosted**: unattended-upgrades + needrestart; scan with Trivy/Grype/OpenVAS
- **Verify**: apt list --upgradable 2>/dev/null | grep -i security; cat /etc/apt/apt.conf.d/20auto-upgrades; aws ssm describe-instance-patch-states --instance-ids <id>; aws inspector2 list-findings --filter-criteria 'severity=[{comparison=EQUALS,value=CRITICAL}]'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.12; AWS Well-Architected Security Pillar SEC06-BP01 Perform vulnerability management; NIST SP 800-53 Rev.5 SI-2; NIST SP 800-123 Guide to General Server Security

### HHOST-04 Build hosts from hardened golden images and deploy immutably instead of editing hosts by hand · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Use CIS Hardened Images or your own Packer/EC2 Image Builder pipeline with baseline config, agents and patches built in. Ship changes by rebuilding instances, and rebuild images on a schedule (for example monthly).
- **Breaks**: Removes config drift and backdoors or weak settings left by manual changes. Attacker persistence on a host is wiped at the next rebuild.
- **Applies when**: Projects that use virtual machines
- **AWS**: EC2 Image Builder + CIS hardening component; Auto Scaling instance refresh
- **GCP**: Packer / custom images + Shielded VM; managed instance group rolling replacement
- **Alibaba Cloud**: Custom images + Image Builder; CIS hardened images (Alibaba Cloud Marketplace)
- **Self-hosted**: Packer + Ansible CIS roles (such as ansible-lockdown)
- **Verify**: Check that AMI/image sources in IaC come from the image pipeline, not the latest public image; aws ec2 describe-images --image-ids <id> --query 'Images[].CreationDate' to confirm image freshness
- **Source**: AWS Well-Architected Security Pillar SEC06-BP02 Provision compute from hardened images; NIST SP 800-53 Rev.5 CM-2; NIST SP 800-53 Rev.5 CM-6

### HHOST-05 Install minimally: remove unneeded packages, services, compilers and network tools · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Production hosts keep only what they need to run. Disable and uninstall unused services (avahi, cups, rpcbind, telnet, ftp, etc.). Do not install gcc/make, nmap or similar on production hosts. List every listening port and justify each one.
- **Breaks**: Reduces exploitable services and the tools an attacker can reuse directly (living off the land), raising the cost of post-exploitation.
- **Applies when**: All self-managed hosts
- **AWS**: Use Amazon Linux minimal AMI / Bottlerocket (container nodes)
- **GCP**: Container-Optimized OS (container nodes)
- **Alibaba Cloud**: Alibaba Cloud Linux minimal image; ContainerOS (ACK nodes)
- **Self-hosted**: Distribution minimal install + checks from the CIS "Services" section
- **Verify**: ss -tulpn; systemctl list-unit-files --state=enabled; dpkg -l | grep -E 'gcc|make|telnet|nmap' or the same with rpm -qa | grep -E
- **Source**: NIST SP 800-123 Guide to General Server Security; NIST SP 800-53 Rev.5 CM-7; CIS Distribution Independent Linux Benchmark (Services section)

### HHOST-06 Make build hosts and CI runners ephemeral and single-tenant: no docker.sock mounts, no shared hosts · default Must
- **Tags**: `ci`, `untrusted-code`, `build-service`
- **Do**: Each job uses a fresh VM or isolated sandbox that is destroyed afterwards (ephemeral runner). Build container images with rootless BuildKit, Kaniko or Buildah; never give build containers /var/run/docker.sock or privileged mode. Build hosts do not run production services or store long-lived credentials.
- **Breaks**: Even if malicious code in a build escapes to the host, there are no other tenants, persistent state or long-lived credentials to steal, and the host is destroyed when the job ends.
- **Applies when**: Projects with self-hosted CI/CD or image builds
- **AWS**: CodeBuild (separate environment per build); or self-hosted EC2 runners in ephemeral mode + Auto Scaling
- **GCP**: Cloud Build (isolated private pools); one-time GCE runners
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Flow hosted builds; one-time ECS runners + Auto Scaling
- **Self-hosted**: GitHub Actions --ephemeral runner / GitLab Runner autoscaler; Firecracker/gVisor sandbox
- **Verify**: grep -rnE 'docker\.sock|privileged:\s*true|--privileged' .github/ .gitlab-ci.yml Jenkinsfile docker-compose*.yml k8s/; check that runner registration includes --ephemeral
- **Related**: HCTR-01, HUNT-19 (same control seen from another layer; report it once and reference the others)
- **Source**: OWASP CI/CD Security Cheat Sheet; OWASP Docker Security Cheat Sheet (RULE #1 Do not expose the Docker daemon socket); NIST SP 800-53 Rev.5 SC-39

### HHOST-07 Use user namespaces or a rootless runtime on container hosts so container root is not host root · default Should
- **Tags**: `docker`, `k8s`, `untrusted-code`
- **Do**: Configure Docker with userns-remap, or use rootless Docker/Podman. On K8s nodes, evaluate user namespaces (hostUsers: false). Set no-new-privileges by default.
- **Breaks**: After a container escape, the process maps to an unprivileged UID on the host and cannot become host root to read credentials or control other containers.
- **Applies when**: Running containers on hosts
- **AWS**: Self-managed Docker hosts: userns-remap in /etc/docker/daemon.json; EKS nodes enable user namespaces where the version supports it
- **GCP**: GKE Sandbox (gVisor) for untrusted workloads
- **Alibaba Cloud**: ACK Sandboxed-Container
- **Self-hosted**: daemon.json {"userns-remap":"default","no-new-privileges":true} or rootless Podman
- **Verify**: docker info --format '{{.SecurityOptions}}' (must include userns or rootless); cat /etc/docker/daemon.json; inside a container, cat /proc/self/uid_map
- **Source**: OWASP Docker Security Cheat Sheet; OWASP Kubernetes Security Cheat Sheet; NIST SP 800-190 Application Container Security Guide

### HHOST-08 Set kernel and network sysctl parameters per the CIS baseline · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: At minimum set kernel.randomize_va_space=2, kernel.kptr_restrict=2, kernel.dmesg_restrict=1, kernel.yama.ptrace_scope=1, kernel.unprivileged_bpf_disabled=1, fs.suid_dumpable=0, net.ipv4.conf.all.accept_redirects=0, send_redirects=0, accept_source_route=0, rp_filter=1 and tcp_syncookies=1. Persist them in /etc/sysctl.d/.
- **Breaks**: Makes local privilege escalation and kernel exploits harder, and blocks ICMP redirect and source routing attacks.
- **Applies when**: All self-managed Linux hosts
- **AWS**: Bake into the golden AMI, or apply through config management outside user-data
- **GCP**: Same as AWS (custom images / OS Config policies)
- **Alibaba Cloud**: Same as AWS (custom images / CloudOps Orchestration Service OOS)
- **Self-hosted**: Ansible deploys /etc/sysctl.d/99-hardening.conf
- **Verify**: sysctl kernel.randomize_va_space kernel.kptr_restrict kernel.dmesg_restrict kernel.yama.ptrace_scope kernel.unprivileged_bpf_disabled fs.suid_dumpable net.ipv4.conf.all.accept_redirects net.ipv4.conf.all.send_redirects net.ipv4.conf.all.rp_filter
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (Network Configuration and Process Hardening sections); NIST SP 800-53 Rev.5 CM-6

### HHOST-09 Enable auditd for privileged commands, identity files and sudo config changes, and forward in real time · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: auditd rules cover at least writes to /etc/passwd, /etc/shadow, /etc/group, /etc/sudoers* and /etc/ssh/sshd_config, execve by uid 0, module loading (init_module/finit_module) and time changes. Forward logs to a central platform, and do not drop them silently when local logs fill up.
- **Breaks**: Does not block attacks, but makes privilege escalation, persistence and tampering detectable and traceable.
- **Applies when**: All self-managed Linux hosts
- **AWS**: auditd + CloudWatch agent forwarding; GuardDuty Runtime Monitoring as a supplement
- **GCP**: auditd + Ops Agent forwarding to Cloud Logging
- **Alibaba Cloud**: auditd + Logtail forwarding to Log Service SLS; Security Center host audit
- **Self-hosted**: auditd + rsyslog/Vector forwarding; or Falco
- **Verify**: auditctl -l; systemctl is-active auditd; grep -E 'max_log_file_action|space_left_action' /etc/audit/auditd.conf
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (System Auditing / auditd section); NIST SP 800-53 Rev.5 AU-2; NIST SP 800-53 Rev.5 AU-12

### HHOST-10 Deploy host runtime threat detection/EDR covering container escape, reverse shells and cryptomining · default Should
- **Tags**: `all`
- **Do**: Install a runtime detection agent on every production and build host and confirm coverage. Route alerts to on-call, with response playbooks at least for "container process touches sensitive host paths", "IMDS credentials used from another location", "reverse shell" and "cryptomining".
- **Breaks**: Detects intrusion and escape early in the attack chain and shortens attacker dwell time.
- **Applies when**: All production projects
- **AWS**: Amazon GuardDuty Runtime Monitoring (EC2/EKS/ECS) + Malware Protection for EC2
- **GCP**: Security Command Center: VM Threat Detection, Container Threat Detection
- **Alibaba Cloud**: Security Center (install the agent and enable protection; CIS compliance package rule "ECS has the Security Center agent installed")
- **Self-hosted**: Falco / Wazuh / commercial EDR
- **Verify**: aws guardduty get-detector --detector-id <id> (check the RUNTIME_MONITORING feature); gcloud scc settings services describe or confirm in the console; check the Security Center asset center for instances without the agent
- **Related**: HMON-08, HUNT-23 (same control seen from another layer; report it once and reference the others)
- **Source**: AWS Well-Architected Security Pillar SEC06-BP05 Automate compute protection; NIST SP 800-53 Rev.5 SI-4; NIST SP 800-53 Rev.5 SI-3; Alibaba Cloud Cloud Config CIS compliance package (ECS has the Security Center agent installed)

### HHOST-11 Encrypt system and data disks by default; encrypt snapshots and images too and never share them publicly · default Must
- **Tags**: `cloud`, `selfhosted`
- **Do**: Enable default disk encryption at the account/region level. Use customer-managed keys (CMK/CMEK) for sensitive data. Snapshots and custom images must never be public or shared with unknown accounts.
- **Breaks**: Limits the damage when a snapshot or image is made public by mistake or a disk is copied to someone else's account.
- **Applies when**: All projects that use cloud disks
- **AWS**: EBS encryption by default (Security Hub EC2.7); EBS snapshot Block Public Access
- **GCP**: Google-managed encryption by default; CMEK/CSEK for critical VMs
- **Alibaba Cloud**: ECS cloud disk encryption (CIS compliance package rule "In-use ECS data disks are encrypted"); KMS customer keys
- **Self-hosted**: LUKS full-disk encryption
- **Verify**: aws ec2 get-ebs-encryption-by-default; aws ec2 get-snapshot-block-public-access-state; gcloud compute disks list --format='table(name,diskEncryptionKey.kmsKeyName)'
- **Source**: CIS AWS Foundations Benchmark v5.0.0 5.1.1; CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.7; Alibaba Cloud Cloud Config CIS compliance package (ECS data disk encryption); NIST SP 800-53 Rev.5 SC-28

### HHOST-12 Sync all host clocks to the cloud provider or a trusted NTP source · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Use chrony to sync to the in-cloud time source (AWS 169.254.169.123, GCP metadata.google.internal, Alibaba Cloud internal NTP ntp.cloud.aliyuncs.com). Keep only one time sync service and monitor clock offset.
- **Breaks**: Keeps log timelines trustworthy, prevents certificate/token checks from failing due to clock drift, and supports incident investigation.
- **Applies when**: All self-managed hosts
- **AWS**: Amazon Time Sync Service（169.254.169.123 / fd00:ec2::123）
- **GCP**: metadata.google.internal NTP
- **Alibaba Cloud**: Alibaba Cloud NTP servers (internal addresses such as ntp.cloud.aliyuncs.com)
- **Self-hosted**: chrony pointed at pool.ntp.org or internal NTP
- **Verify**: chronyc tracking；chronyc sources -v；timedatectl status
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (Time Synchronization section); NIST SP 800-53 Rev.5 SC-45

### HHOST-13 Run apps as dedicated unprivileged system users, one UID per service, with strict sudo · default Should
- **Tags**: `cloud`, `selfhosted`, `docker`
- **Do**: Each service gets a system user with no login shell, and file permissions are granted only to that user. App users never get sudo or NOPASSWD ALL, and sudo use is logged (Defaults logfile). Container images also set a non-root USER whose UID does not overlap host users.
- **Breaks**: A single compromised service cannot read other services' key files or escalate directly to root.
- **Applies when**: All self-managed hosts
- **Self-hosted**: useradd --system --shell /usr/sbin/nologin <svc>; systemd User=/DynamicUser= with ProtectSystem=strict, NoNewPrivileges=yes
- **Verify**: grep -rn 'NOPASSWD' /etc/sudoers /etc/sudoers.d/; ps -eo user,comm | sort | uniq -c; grep -rn '^USER' Dockerfile* (missing means it runs as root)
- **Source**: NIST SP 800-53 Rev.5 AC-6; NIST SP 800-53 Rev.5 AC-6(9); CIS Ubuntu Linux 22.04 LTS Benchmark (sudo configuration section); OWASP Docker Security Cheat Sheet

### HHOST-14 Run file integrity monitoring on system binaries and key config · default Nice
- **Tags**: `cloud`, `selfhosted`
- **Do**: Use AIDE or the platform's FIM to baseline /bin, /sbin, /usr/bin, /etc and /boot, compare on a schedule, and send alerts to the central platform. With immutable infrastructure, a read-only root filesystem can replace part of FIM.
- **Breaks**: Detects rootkits, replaced system commands and unauthorized config changes.
- **Applies when**: Long-running (not ephemeral) hosts
- **AWS**: AIDE + CloudWatch; or third-party FIM
- **GCP**: AIDE + Ops Agent
- **Alibaba Cloud**: Security Center core file monitoring / web tamper protection
- **Self-hosted**: AIDE (daily aide --check cron) / Wazuh syscheck
- **Verify**: aide --check；systemctl list-timers | grep aide
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (Filesystem Integrity Checking section); NIST SP 800-53 Rev.5 SI-7

### HHOST-15 Enable secure and trusted boot (Shielded VM / UEFI Secure Boot / vTPM) · default Nice
- **Tags**: `cloud`, `selfhosted`
- **Do**: On supported instance types, enable Secure Boot, vTPM and integrity monitoring to block unsigned bootloaders and kernel modules.
- **Breaks**: Makes persistence through bootkits and malicious kernel modules harder.
- **Applies when**: Projects that use virtual machines with UEFI-capable images
- **AWS**: UEFI Secure Boot + NitroTPM (supported AMIs)
- **GCP**: Shielded VM（Org Policy compute.requireShieldedVm）
- **Alibaba Cloud**: Trusted instances / security-enhanced instances (vTPM, trusted boot)
- **Self-hosted**: Enable Secure Boot in BIOS/UEFI
- **Verify**: mokutil --sb-state；gcloud compute instances describe <vm> --format='value(shieldedInstanceConfig)'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.8; NIST SP 800-53 Rev.5 SI-7

### HHOST-16 Disable serial/VNC console access; if needed, restrict and audit it · default Should
- **Tags**: `cloud`
- **Do**: Disable EC2 Serial Console at the account level. On GCP, do not enable serial-port-enable (Org Policy compute.disableSerialPortAccess). On Alibaba Cloud, grant VNC remote connection to only a few operators and log its use.
- **Breaks**: Prevents bypassing network controls and SSH hardening to get a host shell through the cloud console channel.
- **Applies when**: All projects that use cloud virtual machines
- **AWS**: aws ec2 disable-serial-console-access
- **GCP**: serial-port-enable=false；Org Policy compute.disableSerialPortAccess
- **Alibaba Cloud**: Restrict the ecs:DescribeInstanceVncUrl permission
- **Verify**: aws ec2 get-serial-console-access-status；gcloud compute instances list --format='table(name,metadata.items.serial-port-enable)'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.5; NIST SP 800-53 Rev.5 AC-17

### HHOST-17 Keep secrets out of user-data, startup scripts and images · default Should
- **Tags**: `cloud`
- **Do**: Any process on the instance can read user-data/startup-script through the metadata service, and it also shows in the console. Fetch secrets at boot with the instance identity from Secrets Manager, Secret Manager or KMS Secrets Manager instead.
- **Breaks**: SSRF or a low-privilege local process cannot read database passwords or API keys straight from metadata.
- **Applies when**: Projects that use VM startup scripts
- **AWS**: Secrets Manager / SSM Parameter Store SecureString
- **GCP**: Secret Manager
- **Alibaba Cloud**: KMS Secrets Manager
- **Self-hosted**: Vault / SOPS
- **Verify**: aws ec2 describe-instance-attribute --instance-id <id> --attribute userData --query 'UserData.Value' --output text | base64 -d | grep -iE 'password|secret|key|token'; grep -rniE 'password|secret|api_key' in user_data / startup-script templates
- **Source**: AWS EC2 User Guide: Run commands at launch using instance user data (user data is not protected and must not hold sensitive data); OWASP Secrets Management Cheat Sheet; AWS Well-Architected Security Pillar SEC02-BP03 Store and use secrets securely

### HHOST-18 Mount temp and shared directories with noexec, nosuid, nodev · default Nice
- **Tags**: `cloud`, `selfhosted`
- **Do**: Mount /tmp, /var/tmp and /dev/shm separately with noexec,nosuid,nodev. Data directories also disallow suid.
- **Breaks**: Makes it harder for attackers to drop a binary in a writable directory and run it.
- **Applies when**: All self-managed Linux hosts
- **Self-hosted**: Set mount options in /etc/fstab or the systemd tmp.mount unit
- **Verify**: findmnt -no OPTIONS /tmp /dev/shm /var/tmp
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (Filesystem / Configure /tmp section)

### HHOST-19 Default-deny inbound with a host firewall as a second layer behind security groups · default Nice
- **Tags**: `cloud`, `selfhosted`
- **Do**: nftables/ufw/firewalld drop inbound by default and allow only service ports and traffic from the LB or internal network. Keep the rules consistent with cloud security groups and under config management.
- **Breaks**: If a security group is opened by mistake, the host still blocks unexpected access.
- **Applies when**: All self-managed hosts (adjust K8s nodes per CNI requirements)
- **Self-hosted**: ufw default deny incoming; or an nftables policy
- **Verify**: ufw status verbose, nft list ruleset, or firewall-cmd --list-all
- **Source**: CIS Ubuntu Linux 22.04 LTS Benchmark (Host Based Firewall section); NIST SP 800-53 Rev.5 SC-7(12)

### HHOST-20 Centralize host logs and protect them from tampering · default Should
- **Tags**: `all`
- **Do**: Forward system, auth, session manager and agent logs in real time to log storage in a separate account/project, with a retention lock or no-delete policy. Wiping logs on the host then does not affect forensics.
- **Breaks**: Activity stays fully traceable even after an attacker cleans up traces on the host.
- **Applies when**: All production projects
- **AWS**: CloudWatch agent -> CloudWatch Logs / S3 (Object Lock) in the log account
- **GCP**: Ops Agent -> Cloud Logging, log bucket Bucket Lock / retention policy
- **Alibaba Cloud**: Logtail -> Log Service SLS (separate log account)
- **Self-hosted**: rsyslog/Vector -> remote append-only storage
- **Verify**: systemctl is-active amazon-cloudwatch-agent google-cloud-ops-agent ilogtaild; confirm the log destination is in a separate account
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.3; NIST SP 800-53 Rev.5 AU-9; NIST SP 800-53 Rev.5 AU-4(1)

### HHOST-21 Retire EOL operating systems and keep a host asset inventory · default Should
- **Tags**: `cloud`, `selfhosted`
- **Do**: Keep an inventory of all hosts and images (OS version, owner, purpose), and migrate before a distribution reaches EOL. Decommission or bring under management any instance that has gone unmaintained or lacks the management agent.
- **Breaks**: Prevents old systems with no available patches from becoming a permanent entry point.
- **Applies when**: All projects that use virtual machines
- **AWS**: AWS Systems Manager Inventory; AWS Config resource inventory
- **GCP**: Cloud Asset Inventory；VM Manager OS inventory
- **Alibaba Cloud**: Security Center asset center; Cloud Config resource inventory
- **Self-hosted**: CMDB + periodic aggregation of Ansible facts
- **Verify**: aws ssm list-inventory-entries / aws ssm get-inventory to summarize PlatformName and PlatformVersion; gcloud compute os-config inventories list --location=<zone>; cat /etc/os-release
- **Source**: NIST SP 800-53 Rev.5 SA-22; NIST SP 800-53 Rev.5 CM-8; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.13

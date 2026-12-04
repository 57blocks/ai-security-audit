# Containers and orchestration

Items `HCTR-01`…`HCTR-21`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HCTR-01 Never mount docker.sock or containerd.sock into any container · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`, `ci`
- **Do**: No container, including CI runners, monitoring agents and build orchestrators, mounts /var/run/docker.sock or /run/containerd/containerd.sock, and no host exposes an unauthenticated Docker API over TCP. Services that must start containers use a separate build backend (rootless BuildKit, Kaniko, a managed build service) or a remote daemon restricted by an authorization plugin.
- **Breaks**: An attacker with code execution inside a container cannot use the Docker API to start a privileged container, mount the host /, and get root on the host.
- **Applies when**: You use Docker / Compose, or Kubernetes workloads mount the runtime socket through hostPath
- **AWS**: Do not declare a volume with sourcePath=/var/run/docker.sock in ECS task definitions; enable CodeBuild privilegedMode only for projects that need it
- **GCP**: Use Policy Controller / PSA on GKE to reject hostPath; do not mount the host socket inside Cloud Build steps
- **Alibaba Cloud**: Use ACK policy governance (Gatekeeper) to reject hostPath socket mounts; SAE/ECI do not expose the host socket, so do not map one yourself
- **Self-hosted**: dockerd listens only on the unix socket (no -H tcp://0.0.0.0); if remote access is required, use TLS client certificates plus an authorization plugin
- **Verify**: grep -rnE 'docker\.sock|containerd\.sock|DOCKER_HOST' docker-compose*.y*ml k8s/ charts/ .github/ ; docker ps -q | xargs docker inspect --format '{{.Name}} {{range .Mounts}}{{.Source}} {{end}}' | grep sock
- **Related**: HHOST-06, HUNT-19 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS Docker Benchmark v1.6.0 5.32; OWASP Docker Security Cheat Sheet Rule #1; NIST SP 800-190 4.4.3

### HCTR-02 Ban privileged containers and block them at admission · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Do not use --privileged / privileged: true. Kubernetes namespaces enforce at least the Pod Security Standards baseline level, and restricted for untrusted or internet-facing workloads. When a workload needs a device or a specific capability, add only that single capability or device.
- **Breaks**: Even if an attacker can call the container runtime, they cannot start a privileged container to get every capability, every device and the host kernel interfaces.
- **Applies when**: You use Docker or Kubernetes
- **AWS**: Add the pod-security.kubernetes.io/enforce label to EKS namespaces; set privileged=false in ECS task definitions (Fargate does not support privileged)
- **GCP**: GKE Autopilot blocks privileged by default; use PSA or Policy Controller on Standard clusters
- **Alibaba Cloud**: Enable PSA on ACK or a policy-governance rule of the ACKPSPPrivilegedContainer type; ECI does not support privileged containers
- **Self-hosted**: Configure a dockerd authorization plugin (for example OPA docker authz) that rejects create requests with Privileged=true
- **Verify**: grep -rnE 'privileged:\s*true|--privileged' . ; kubectl get ns -L pod-security.kubernetes.io/enforce ; docker inspect --format '{{.Name}} {{.HostConfig.Privileged}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 5.5; CIS Kubernetes Benchmark v1.9.0 5.2.2; CIS Amazon EKS Benchmark v1.5.0 4.2.1; Kubernetes Pod Security Standards

### HCTR-03 Run containers as a fixed non-root UID · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Create a dedicated user in the Dockerfile and set USER 10001 (a numeric UID that does not overlap the common host UID 1000). In Kubernetes set runAsNonRoot: true, runAsUser and runAsGroup. Give each service its own UID.
- **Breaks**: After a container escape or an over-broad mount, the attacker holds only an unprivileged UID that no other process shares, which limits their ability to modify host files and other processes.
- **Applies when**: All containerized services
- **AWS**: Set the user field of the ECS task definition to a numeric UID
- **GCP**: Cloud Run / GKE securityContext.runAsUser
- **Alibaba Cloud**: Set securityContext.runAsUser in the ACK/SAE deployment configuration
- **Self-hosted**: docker run --user 10001:10001
- **Verify**: grep -rnE '^USER ' --include=Dockerfile* . ; docker inspect --format '{{.Config.User}}' <image> ; kubectl get pods -A -o jsonpath='{..securityContext.runAsUser}'
- **Source**: CIS Docker Benchmark v1.6.0 4.1; CIS Kubernetes Benchmark v1.9.0 5.2.7; OWASP Docker Security Cheat Sheet Rule #2; Kubernetes Pod Security Standards

### HCTR-04 Drop ALL capabilities and add back only what is needed · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Use docker run --cap-drop=ALL --cap-add=<required>; in Kubernetes set securityContext.capabilities.drop: ["ALL"]. The restricted level allows adding back only NET_BIND_SERVICE. Avoid SYS_ADMIN, SYS_PTRACE, DAC_READ_SEARCH and NET_RAW in particular.
- **Breaks**: Without capabilities such as SYS_PTRACE and SYS_ADMIN, process injection, mount-based escapes and raw-socket sniffing lose their prerequisites.
- **Applies when**: All containerized services
- **AWS**: ECS linuxParameters.capabilities.drop=["ALL"]
- **GCP**: GKE securityContext.capabilities.drop
- **Alibaba Cloud**: ACK securityContext.capabilities.drop
- **Self-hosted**: cap_drop: [ALL] in compose
- **Verify**: grep -rnE 'cap_add|capabilities:|SYS_ADMIN|SYS_PTRACE' . ; docker inspect --format '{{.HostConfig.CapDrop}} {{.HostConfig.CapAdd}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 5.4; CIS Kubernetes Benchmark v1.9.0 5.2.9; CIS Kubernetes Benchmark v1.9.0 5.2.8; OWASP Docker Security Cheat Sheet Rule #3

### HCTR-05 Enable no-new-privileges / allowPrivilegeEscalation: false · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Set "no-new-privileges": true in the dockerd daemon.json, or pass --security-opt=no-new-privileges to every container. In Kubernetes set allowPrivilegeEscalation: false.
- **Breaks**: Blocks escalation to root inside the container through setuid binaries or file capabilities.
- **Applies when**: All containerized services
- **AWS**: Enforce on EKS through PSA restricted
- **GCP**: Enforce on GKE through PSA restricted
- **Alibaba Cloud**: Enforce on ACK through PSA restricted or policy governance
- **Self-hosted**: Add "no-new-privileges": true to /etc/docker/daemon.json
- **Verify**: grep -n no-new-privileges /etc/docker/daemon.json ; grep -rn allowPrivilegeEscalation k8s/ charts/ ; docker inspect --format '{{.HostConfig.SecurityOpt}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 2.14; CIS Docker Benchmark v1.6.0 5.26; CIS Kubernetes Benchmark v1.9.0 5.2.6; OWASP Docker Security Cheat Sheet Rule #4

### HCTR-06 Make the root filesystem read-only and declare writable paths explicitly · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Use docker run --read-only with --tmpfs /tmp. In Kubernetes set readOnlyRootFilesystem: true and use emptyDir for paths that need writes.
- **Breaks**: An attacker cannot persist a backdoor or tamper with binaries inside the container, and dropping a toolchain becomes harder.
- **Applies when**: Stateless services; for stateful services, mount the data directory as a separate volume
- **AWS**: ECS readonlyRootFilesystem=true
- **GCP**: GKE/Cloud Run securityContext.readOnlyRootFilesystem
- **Alibaba Cloud**: ACK/SAE securityContext.readOnlyRootFilesystem
- **Self-hosted**: compose read_only: true + tmpfs
- **Verify**: grep -rnE 'read_only:|readOnlyRootFilesystem|--read-only' . ; docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 5.13; OWASP Docker Security Cheat Sheet Rule #8

### HCTR-07 Keep the default seccomp profile and enable AppArmor/SELinux · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Do not use seccomp=unconfined or apparmor=unconfined. In Kubernetes set seccompProfile.type: RuntimeDefault. Enable AppArmor (docker-default) or SELinux (--selinux-enabled) on the host.
- **Breaks**: Restricts the available syscalls (such as ptrace, mount, unshare, keyctl) and shrinks the surface for kernel-exploit escapes.
- **Applies when**: All containerized services
- **AWS**: Use an EKS node AMI with AppArmor/SELinux enabled (Bottlerocket runs SELinux enforcing by default); set RuntimeDefault on Pods
- **GCP**: GKE COS nodes use AppArmor by default; set RuntimeDefault on Pods
- **Alibaba Cloud**: Set RuntimeDefault on ACK Pods; choose Alibaba Cloud Linux as the node OS and enable SELinux/AppArmor
- **Self-hosted**: Confirm with docker info that seccomp/apparmor appear under Security Options
- **Verify**: grep -rnE 'unconfined|seccompProfile' . ; docker info --format '{{.SecurityOptions}}'
- **Source**: CIS Docker Benchmark v1.6.0 5.22; CIS Docker Benchmark v1.6.0 5.2; CIS Docker Benchmark v1.6.0 5.3; CIS Kubernetes Benchmark v1.9.0 5.7.2; OWASP Docker Security Cheat Sheet Rule #6

### HCTR-08 Do not mount sensitive host directories; disable hostPath · default Must
- **Tags**: `docker`, `k8s`
- **Do**: Do not mount host paths such as /, /proc, /sys, /etc, /var/lib/docker, /root or /home. In Kubernetes use PSA baseline to block hostPath; where one is unavoidable, allowlist the exact path with Gatekeeper and force readOnly.
- **Breaks**: Removes the container's direct path to read and write the host filesystem, credential files and other containers' data.
- **Applies when**: You use Docker bind mounts or Kubernetes hostPath
- **AWS**: PSA baseline on EKS; avoid host sourcePath in ECS task definitions
- **GCP**: PSA baseline on GKE; Autopilot restricts hostPath by default
- **Alibaba Cloud**: ACK policy-governance rules of the ACKPSPHostFilesystem type
- **Self-hosted**: Audit every -v /host:/ctr usage and prefer named volumes
- **Verify**: grep -rnE 'hostPath:|-v /:|source: /' . ; docker inspect --format '{{.Name}} {{json .Mounts}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 5.6; CIS Kubernetes Benchmark v1.9.0 5.2.12; Kubernetes Pod Security Standards

### HCTR-09 Do not share the host PID, IPC, network, UTS or user namespaces · default Must
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Do not use --pid=host, --ipc=host, --network=host, --uts=host or --userns=host. In Kubernetes block hostPID, hostIPC, hostNetwork and hostPort.
- **Breaks**: Stops the container from seeing host processes and ptracing them or reading /proc/<pid>/mem, and from reaching local host services directly (including IMDS and the Docker API).
- **Applies when**: All containerized services
- **AWS**: Avoid networkMode=host and pidMode=host in ECS
- **GCP**: PSA baseline on GKE
- **Alibaba Cloud**: PSA baseline on ACK
- **Self-hosted**: compose files contain no network_mode: host or pid: host
- **Verify**: grep -rnE 'network_mode:\s*host|pid:\s*host|hostPID|hostIPC|hostNetwork' . ; docker inspect --format '{{.Name}} {{.HostConfig.PidMode}} {{.HostConfig.NetworkMode}}' $(docker ps -q)
- **Source**: CIS Docker Benchmark v1.6.0 5.10; CIS Docker Benchmark v1.6.0 5.16; CIS Docker Benchmark v1.6.0 5.17; CIS Docker Benchmark v1.6.0 5.31; CIS Kubernetes Benchmark v1.9.0 5.2.3

### HCTR-10 Restrict node and host IMDS access · default Must
- **Tags**: `cloud`, `aws`, `gcp`, `aliyun`, `docker`, `k8s`, `managed-containers`
- **Do**: Force token mode on instance metadata and limit the hop count so containers cannot get the node role credentials. Give workloads Pod-level identities instead. Where needed, deny egress to 169.254.169.254 with NetworkPolicy or iptables.
- **Breaks**: A compromised container cannot pull the node instance role credentials from IMDS (and then pull from ECR, access S3 and so on).
- **Applies when**: Containers running on cloud hosts (EC2, ECS on EC2, EKS, GCE, GKE, Alibaba Cloud ECS, ACK)
- **AWS**: EC2 MetadataOptions HttpTokens=required, HttpPutResponseHopLimit=1; set ECS_AWSVPC_BLOCK_IMDS=true for ECS on EC2; use Pod Identity/IRSA on EKS
- **GCP**: Enable the GKE Metadata Server (Workload Identity Federation for GKE) to hide node metadata; use a least-privilege custom SA for nodes
- **Alibaba Cloud**: Set ECS instance metadata to hardened-only mode (HttpTokens=required, ModifyInstanceMetadataOptions); choose hardened-only mode when creating ACK node pools and grant Pod permissions with RRSA
- **Self-hosted**: iptables -I DOCKER-USER -d 169.254.169.254 -j DROP (for the container subnet)
- **Verify**: aws ec2 describe-instances --query 'Reservations[].Instances[].MetadataOptions' ; inside a container, curl -m2 http://169.254.169.254/ should time out ; gcloud container clusters describe <c> --format='value(workloadIdentityConfig)'
- **Related**: HIAM-04, HNET-08, HUNT-14 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.4.1; CIS Amazon EKS Benchmark v1.5.0 5.2.1; Amazon EKS Best Practices Guide (Security - Identity and Access Management); Alibaba Cloud docs: Access instance metadata in hardened-only mode

### HCTR-11 Do not auto-mount ServiceAccount tokens; use dedicated least-privilege SAs · default Should
- **Tags**: `k8s`
- **Do**: Set automountServiceAccountToken: false on ServiceAccounts and Pods. Only workloads that call the API use a dedicated SA bound to a minimal Role. Do not use the default SA.
- **Breaks**: A compromised container cannot use a mounted token to call the Kubernetes API, create Pods for lateral movement or read Secrets.
- **Applies when**: You use Kubernetes
- **AWS**: Same on EKS; grant cloud permissions with Pod Identity/IRSA, not the node role
- **GCP**: Same on GKE; grant cloud permissions with Workload Identity
- **Alibaba Cloud**: Same on ACK; grant cloud permissions with RRSA
- **Verify**: kubectl get sa,pod -A -o jsonpath='{range .items[*]}{.metadata.namespace}/{.metadata.name} {.automountServiceAccountToken}{"\n"}{end}' ; grep -rn automountServiceAccountToken k8s/ charts/
- **Source**: CIS Kubernetes Benchmark v1.9.0 5.1.5; CIS Kubernetes Benchmark v1.9.0 5.1.6; CIS Amazon EKS Benchmark v1.5.0 4.1.6; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 4.1.5

### HCTR-12 Least-privilege RBAC: limit cluster-admin, secrets, pods/create and wildcards · default Should
- **Tags**: `k8s`
- **Do**: Audit ClusterRoleBindings regularly. Never grant application SAs cluster-admin, *, secrets get/list, pods create, or bind/escalate/impersonate. Map human access through IdP groups.
- **Breaks**: Limits how far a stolen token reaches: it cannot create privileged Pods or bulk-read Secrets.
- **Applies when**: You use Kubernetes
- **AWS**: On EKS map IAM groups with Access Entries / aws-auth; do not map IAM users directly to system:masters
- **GCP**: On GKE use Google Groups for RBAC and disable Legacy ABAC
- **Alibaba Cloud**: On ACK use RAM authorization plus cluster RBAC authorization, and assign the predefined roles as needed
- **Verify**: kubectl get clusterrolebindings -o wide | grep cluster-admin ; kubectl auth can-i --list --as=system:serviceaccount:<ns>:<sa>
- **Source**: CIS Kubernetes Benchmark v1.9.0 5.1.1; CIS Kubernetes Benchmark v1.9.0 5.1.2; CIS Kubernetes Benchmark v1.9.0 5.1.3; CIS Kubernetes Benchmark v1.9.0 5.1.4; CIS Kubernetes Benchmark v1.9.0 5.1.8; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.8.3

### HCTR-13 Default-deny NetworkPolicy in every namespace, including egress · default Should
- **Tags**: `k8s`, `docker`
- **Do**: Deploy a default-deny ingress+egress policy in each namespace, then allowlist traffic per service. Confirm the CNI supports NetworkPolicy.
- **Breaks**: Limits lateral movement, outbound callbacks and data exfiltration from a compromised Pod.
- **Applies when**: You use Kubernetes
- **AWS**: Enable VPC CNI network policy or Calico on EKS; combine with security groups for Pods
- **GCP**: Enable Dataplane V2 on GKE (built-in NetworkPolicy)
- **Alibaba Cloud**: Use Terway on ACK with NetworkPolicy support enabled
- **Self-hosted**: Custom Docker networks + --icc=false
- **Verify**: kubectl get networkpolicy -A ; check that every namespace has a default-deny policy with podSelector: {}
- **Source**: CIS Kubernetes Benchmark v1.9.0 5.3.1; CIS Kubernetes Benchmark v1.9.0 5.3.2; CIS Amazon EKS Benchmark v1.5.0 5.4.4; NIST SP 800-190 4.3.3; CIS Docker Benchmark v1.6.0 2.2

### HCTR-14 Encrypt Secrets at rest, prefer external secret management, avoid env vars · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Envelope-encrypt Secrets in etcd with KMS. Mount sensitive values as files or inject them from an external secret manager (CSI driver). Do not bake them into images, compose files or environment variables.
- **Breaks**: Reduces the risk of plaintext secrets leaking through etcd backups, docker inspect or /proc/<pid>/environ.
- **Applies when**: You use Kubernetes, or any containerized service needs secrets
- **AWS**: Enable KMS encryption for EKS Secrets; use Secrets Manager + Secrets Store CSI Driver; in ECS reference Secrets Manager/SSM through the secrets field
- **GCP**: Enable GKE application-layer Secret encryption (Cloud KMS); Secret Manager add-on
- **Alibaba Cloud**: Enable Secret encryption at rest (KMS) on ACK managed clusters; use KMS Secrets Manager + ack-secret-manager
- **Self-hosted**: kube-apiserver --encryption-provider-config; mount Docker secrets as files
- **Verify**: kubectl get pods -A -o yaml | grep -n 'secretKeyRef' ; gcloud container clusters describe <c> --format='value(databaseEncryption)' ; aws eks describe-cluster --name <c> --query cluster.encryptionConfig
- **Source**: CIS Kubernetes Benchmark v1.9.0 1.2.27; CIS Kubernetes Benchmark v1.9.0 5.4.1; CIS Kubernetes Benchmark v1.9.0 5.4.2; CIS Amazon EKS Benchmark v1.5.0 5.3.1; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.3.1; NIST SP 800-190 4.1.4

### HCTR-15 Run only images from trusted registries, referenced by digest · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Reference images by @sha256 digest in deployment manifests. Admission control allows only the company's private registry. Pick official or minimal base images (distroless, alpine, chainguard).
- **Breaks**: Stops tampered or poisoned image tags from reaching production and shrinks the attack surface inside the image.
- **Applies when**: You deploy with containers
- **AWS**: On EKS restrict registries to this account's ECR with Kyverno/Gatekeeper; enable ECR tag immutability
- **GCP**: Restrict image sources with GKE Binary Authorization
- **Alibaba Cloud**: Use ACK policy governance to restrict registries to the ACR Enterprise Edition instance; enable image tag immutability in ACR
- **Self-hosted**: Pull only after Docker Content Trust or cosign verify
- **Verify**: grep -rnE 'image:\s' k8s/ charts/ docker-compose*.y*ml | grep -v '@sha256' ; grep -rn '^FROM' --include=Dockerfile* .
- **Source**: CIS Docker Benchmark v1.6.0 4.2; CIS Amazon EKS Benchmark v1.5.0 5.1.4; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.1.4; NIST SP 800-190 4.1.5

### HCTR-16 Set CPU, memory and PID limits for every container · default Should
- **Tags**: `docker`, `k8s`, `managed-containers`
- **Do**: Use docker run --memory --cpus --pids-limit. In Kubernetes set resources.requests/limits, and set a LimitRange and ResourceQuota per namespace.
- **Breaks**: Stops fork bombs, memory exhaustion and similar denial of service from affecting other workloads on the same node.
- **Applies when**: All containerized services
- **AWS**: ECS task definition cpu/memory; LimitRange on EKS
- **GCP**: Set CPU/memory limits on Cloud Run; LimitRange on GKE
- **Alibaba Cloud**: SAE instance specifications; LimitRange/ResourceQuota on ACK
- **Self-hosted**: compose deploy.resources.limits + pids_limit
- **Verify**: docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' $(docker ps -q) ; kubectl get limitrange,resourcequota -A
- **Source**: CIS Docker Benchmark v1.6.0 5.11; CIS Docker Benchmark v1.6.0 5.29; OWASP Docker Security Cheat Sheet Rule #7

### HCTR-17 Enable cluster audit logging and retain it centrally · default Should
- **Tags**: `k8s`, `docker`
- **Do**: Enable Kubernetes API audit logs covering secrets, pods/exec and rolebinding changes. Ship Docker daemon logs and host auditd rules for Docker-related files to the central log platform.
- **Breaks**: Unusual container creation, exec sessions and Secret reads can be detected and traced.
- **Applies when**: You use Kubernetes or Docker production hosts
- **AWS**: Enable EKS control plane audit/authenticator logs to CloudWatch; GuardDuty EKS Protection / Runtime Monitoring
- **GCP**: GKE Cloud Audit Logs (Admin Activity is on by default; enable Data Access as needed)
- **Alibaba Cloud**: Enable ACK API Server auditing (SLS); Security Center container threat detection
- **Self-hosted**: --audit-policy-file + --audit-log-path; auditd rules watching /usr/bin/dockerd and /var/lib/docker
- **Verify**: aws eks describe-cluster --name <c> --query cluster.logging ; kubectl -n kube-system get pods | grep audit ; auditctl -l | grep docker
- **Source**: CIS Kubernetes Benchmark v1.9.0 1.2.16; CIS Kubernetes Benchmark v1.9.0 3.2.1; CIS Kubernetes Benchmark v1.9.0 3.2.2; CIS Amazon EKS Benchmark v1.5.0 2.1.1; CIS Docker Benchmark v1.6.0 1.1.3

### HCTR-18 Keep the control plane endpoint private; no public IPs on nodes · default Should
- **Tags**: `k8s`
- **Do**: Allow access to the Kubernetes API server only from private networks or authorized CIDRs. Put worker nodes in private subnets with NAT for egress.
- **Breaks**: Reduces the risk of credential spraying or exploits against an exposed API server.
- **Applies when**: You use managed Kubernetes
- **AWS**: EKS endpointPublicAccess=false or restricted publicAccessCidrs; private nodes
- **GCP**: GKE private cluster + Control Plane Authorized Networks
- **Alibaba Cloud**: Do not bind an EIP to the ACK API Server, or use an access-control allowlist
- **Self-hosted**: kube-apiserver listens only on the internal network, behind a VPN or bastion host
- **Verify**: aws eks describe-cluster --name <c> --query cluster.resourcesVpcConfig ; gcloud container clusters describe <c> --format='value(masterAuthorizedNetworksConfig,privateClusterConfig)'
- **Source**: CIS Amazon EKS Benchmark v1.5.0 5.4.1; CIS Amazon EKS Benchmark v1.5.0 5.4.2; CIS Amazon EKS Benchmark v1.5.0 5.4.3; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.6.3

### HCTR-19 Separate node pools or clusters by sensitivity; do not co-locate · default Should
- **Tags**: `k8s`, `docker`, `untrusted-code`
- **Do**: Put internet-facing workloads, workloads running third-party code and workloads handling sensitive data on separate node pools (taint/toleration + nodeSelector), or in separate clusters or accounts.
- **Breaks**: When one workload escapes to its node, the damage does not spread to high-sensitivity workloads and their credentials.
- **Applies when**: Workloads of several trust levels share a cluster
- **AWS**: Separate EKS managed node groups + taints; put high-sensitivity workloads in a separate AWS account
- **GCP**: Separate GKE node pools + taints, or a separate project
- **Alibaba Cloud**: Separate ACK node pools + taints; a separate cluster for sensitive workloads
- **Self-hosted**: Do not run containers of different trust levels on the same host
- **Verify**: kubectl get nodes -o custom-columns=N:.metadata.name,T:.spec.taints ; check nodeSelector/tolerations on untrusted workloads
- **Source**: NIST SP 800-190 4.3.4; CIS Kubernetes Benchmark v1.9.0 5.7.1

### HCTR-20 Use per-task identities for managed containers; no shared broad roles · default Should
- **Tags**: `managed-containers`
- **Do**: Give each ECS/Fargate, Cloud Run or SAE/ECI service its own execution role and task role, granting only the resources it needs. Do not reuse the instance role.
- **Breaks**: When one service is compromised, its credentials reach only that service's resources.
- **Applies when**: You use ECS/Fargate, Cloud Run, or Alibaba Cloud SAE/ECI
- **AWS**: Separate executionRoleArn and taskRoleArn in ECS, both least privilege
- **GCP**: Use a dedicated service account per Cloud Run service, not the Compute Engine default SA
- **Alibaba Cloud**: Grant SAE/ECI permissions per application through RAM roles
- **Verify**: aws ecs describe-task-definition --task-definition <td> --query 'taskDefinition.[taskRoleArn,executionRoleArn]' ; gcloud run services describe <s> --format='value(spec.template.spec.serviceAccountName)'
- **Source**: CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.2.1; CIS Amazon EKS Benchmark v1.5.0 5.2.1; NIST SP 800-190 4.3.1

### HCTR-21 Upgrade the container runtime and node kernel promptly · default Should
- **Tags**: `docker`, `k8s`
- **Do**: Track runc, containerd and Docker Engine security advisories and patch promptly (for example CVE-2024-21626, the runc working-directory escape). Enable automatic node upgrades on managed clusters.
- **Breaks**: Lowers the chance of escaping from a container to the host through a runtime or kernel vulnerability.
- **Applies when**: All containerized services
- **AWS**: Roll EKS managed node groups to new AMIs regularly; Bottlerocket automatic updates
- **GCP**: Enable GKE Node Auto-Upgrade / Release Channel
- **Alibaba Cloud**: Enable automatic upgrades and CVE fixes for ACK node pools
- **Self-hosted**: unattended-upgrades + regular upgrades of docker-ce/containerd.io
- **Verify**: docker version ; runc --version ; kubectl get nodes -o wide (check kernel and runtime versions)
- **Source**: CIS Docker Benchmark v1.6.0 1.2.2; CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.5.3; NIST SP 800-190 4.4.1; CVE-2024-21626

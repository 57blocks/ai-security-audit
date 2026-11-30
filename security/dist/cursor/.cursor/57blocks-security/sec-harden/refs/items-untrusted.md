# Running untrusted code

Items `HUNT-01`…`HUNT-27`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HUNT-01 Run untrusted code in a strong isolation layer, not plain containers · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: When you run user-submitted code, third-party builds or online sandboxes, use a user-space kernel or microVM runtime (runsc, kata, firecracker) or one VM per task. A plain runc container is only the second line of defense.
- **Breaks**: When the container configuration or the kernel has a gap (such as a writable /proc or a kernel bug), the attacker is still trapped in the sandbox kernel or VM and cannot reach host processes or docker.sock.
- **Applies when**: You run user-submitted code or untrusted builds
- **AWS**: Fargate (tasks isolated in Firecracker microVMs), Lambda; or a dedicated EC2 instance per task; CodeBuild managed builds
- **GCP**: GKE Sandbox (--sandbox type=gvisor, RuntimeClass gvisor); Cloud Run; Cloud Build private pools
- **Alibaba Cloud**: ACK sandboxed containers (RuntimeClass runv); ECI (an isolated sandbox per Pod)
- **Self-hosted**: Install gVisor runsc or Kata Containers and use docker run --runtime=runsc; or one Firecracker microVM per task
- **Verify**: docker info --format '{{.Runtimes}} {{.DefaultRuntime}}' ; kubectl get runtimeclass ; grep -rnE 'runtimeClassName|--runtime' .
- **Related**: HAUD-12 (same control seen from another layer; report it once and reference the others)
- **Source**: NIST SP 800-190 4.5.2; NIST SP 800-190 4.3.4; SLSA v1.0 Build L3 (isolated); gVisor official documentation; GKE docs: GKE Sandbox

### HUNT-02 Use ephemeral build hosts or VMs and destroy them after each job · default Must
- **Tags**: `untrusted-code`, `ci`, `build-service`
- **Do**: Run each untrusted job on a fresh host, VM or microVM and destroy it afterwards. Do not reuse cache directories or workspaces. Run self-hosted CI runners in ephemeral/JIT mode.
- **Breaks**: An attacker cannot persist on the runner or read the source, credentials and artifacts of the next job.
- **Applies when**: CI runners, build services, online sandboxes
- **AWS**: CodeBuild uses a fresh environment per build; for self-hosted runners use an ASG with one instance per job, or actions-runner-controller in ephemeral mode
- **GCP**: Cloud Build uses a fresh worker per build; ARC ephemeral runners on GKE
- **Alibaba Cloud**: Alibaba Cloud DevOps (Yunxiao) Flow managed builds; ECI for one-off build Pods
- **Self-hosted**: Configure GitHub Actions self-hosted runners with --ephemeral or JIT; use GitLab Runner docker-autoscaler/fleeting for a new machine per job
- **Verify**: grep -rnE 'ephemeral|--ephemeral|jitconfig' runner/ infra/ ; check runner host uptime against job count
- **Source**: GitHub Docs: Security hardening for GitHub Actions (Hardening for self-hosted runners); SLSA v1.0 Build L3 (ephemeral, isolated); OWASP Top 10 CI/CD Security Risks CICD-SEC-7

### HUNT-03 Run the orchestrator or runner on different machines from untrusted code · default Must
- **Tags**: `untrusted-code`, `ci`, `build-service`
- **Do**: The orchestration process that schedules jobs, fetches source, holds credentials and calls the Docker/Kubernetes API must not share a host or kernel with untrusted build containers. The orchestrator dispatches jobs to separate execution nodes through an API.
- **Breaks**: Even if a build container escapes or injects into a process on the same host, it cannot reach the runner's memory, its credentials or docker.sock.
- **Applies when**: Services that run user-submitted code
- **AWS**: Run the orchestrator as a separate EC2/ECS service; run builds on Fargate or one-off EC2 in a separate account/subnet
- **GCP**: Run the orchestrator on Cloud Run or a regular GKE node pool; run builds on a GKE Sandbox node pool or in a separate project
- **Alibaba Cloud**: Put the orchestrator and builds in different ACK node pools or on ECI
- **Self-hosted**: Orchestrator and build workers on different physical machines or VMs
- **Verify**: Run ps aux on build nodes to confirm no runner/orchestrator process is present; review the orchestrator deployment topology
- **Source**: NIST SP 800-190 4.3.4; NIST SP 800-190 4.3.5; OWASP CI/CD Security Cheat Sheet

### HUNT-04 Use different UIDs per trust level and enable user namespace remapping · default Must
- **Tags**: `untrusted-code`, `build-service`, `multi-tenant`
- **Do**: Untrusted code runs under a UID different from the runner and every other tenant (allocate a subuid range per job). Configure dockerd with userns-remap or use rootless Docker/Podman. In Kubernetes use hostUsers: false.
- **Breaks**: When processes in the build container have a different UID from the runner, they cannot ptrace it, write its /proc/<pid>/mem or modify its files.
- **Applies when**: You run user-submitted code; multi-tenant builds
- **AWS**: Configure userns-remap in the self-built runner AMI; on EKS 1.33+ (user namespaces on by default from Kubernetes 1.33) set hostUsers: false on Pods; requires runtime support
- **GCP**: Set hostUsers: false on GKE Pods (support depends on version)
- **Alibaba Cloud**: Set hostUsers: false on ACK Pods (support depends on version); or use sandboxed containers
- **Self-hosted**: Set "userns-remap": "default" in /etc/docker/daemon.json; or rootless Docker / rootless Podman
- **Verify**: docker info --format '{{.SecurityOptions}}' | grep -E 'userns|rootless' ; ps -o user,pid,cmd -C runner ; compare the build processes' UIDs as seen from the host (ps -eo uid,cmd)
- **Source**: CIS Docker Benchmark v1.7.0 2.9; CIS Docker Benchmark v1.7.0 2.1; OWASP Docker Security Cheat Sheet Rule #11; Docker Docs: Isolate containers with a user namespace; Docker Docs: Rootless mode

### HUNT-05 Restrict ptrace and /proc access on the host · default Should
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Set kernel.yama.ptrace_scope=2 (or 3) on build hosts and mount /proc with hidepid=2. Do not grant containers SYS_PTRACE, and keep the default seccomp profile.
- **Breaks**: Even under the same UID, injecting code into other processes through ptrace or /proc/<pid>/mem becomes hard.
- **Applies when**: Hosts that run user-submitted code
- **AWS**: sysctl.d configuration in the self-built AMI
- **GCP**: sysctl configuration in a custom GCE image; on GKE nodes, settings through a DaemonSet are limited
- **Alibaba Cloud**: sysctl configuration in the ECS image
- **Self-hosted**: echo 'kernel.yama.ptrace_scope=2' > /etc/sysctl.d/10-ptrace.conf ; mount -o remount,hidepid=2 /proc
- **Verify**: sysctl kernel.yama.ptrace_scope ; mount | grep ' /proc '
- **Source**: Linux kernel docs: Yama LSM (ptrace_scope); CIS Docker Benchmark v1.7.0 5.4; CIS Docker Benchmark v1.7.0 5.22

### HUNT-06 Make read-only mounts recursive (bind-recursive=readonly / recursiveReadOnly: Enabled) · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: In Docker use --mount type=bind,src=...,dst=...,readonly,bind-recursive=readonly. This works only with --mount and needs kernel >= 5.12; -v :ro does not guarantee that submounts are read-only. In Kubernetes use readOnly: true + recursiveReadOnly: Enabled.
- **Breaks**: Prevents submounts (such as /proc, /sys or other volumes) inside a directory mounted :ro from staying writable, which would let an attacker modify host process memory under /proc.
- **Applies when**: Any container running untrusted code that mounts a host directory read-only
- **AWS**: Use recursiveReadOnly on EKS 1.31+ nodes (containerd 2.0+)
- **GCP**: Use recursiveReadOnly on recent GKE node versions
- **Alibaba Cloud**: Use recursiveReadOnly on recent ACK node versions
- **Self-hosted**: Use --mount ... bind-recursive=readonly with Docker Engine; upgrade the kernel to 5.12+
- **Verify**: grep -rnE '\-v [^ ]+:ro|:ro"' . (check each hit for submounts) ; grep -rn 'bind-recursive\|recursiveReadOnly' . ; inside the container, cat /proc/self/mountinfo and confirm every submount has ro
- **Source**: Docker Docs: Bind mounts (bind-recursive); Kubernetes Blog: Recursive read-only mounts (KEP-3857)

### HUNT-07 Keep bind sources out of untrusted-writable paths; resolve and check real paths · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Before docker run, the orchestrator checks every -v source path and all its parents with realpath/openat2(RESOLVE_NO_SYMLINKS|RESOLVE_BENEATH): none may be a symlink, and all must sit under an allowed root. A directory that untrusted code has written to (including vendor, target, cache) must never be a later bind source.
- **Breaks**: Cuts the step where untrusted code replaces vendor with a symlink to /, and a later docker -v resolves that symlink on the host and mounts the host root.
- **Applies when**: Multi-stage builds where untrusted output from one stage is bind-mounted into a later stage
- **Self-hosted**: Implement path checks in the orchestrator code; prefer docker cp, named volumes or tar streams over bind-mounting host directories to pass artifacts
- **Verify**: grep -rnE 'docker run.*-v|--mount|Binds' <orchestrator source> ; check for realpath/lstat/O_NOFOLLOW validation ; find <workdir> -type l
- **Source**: CVE-2021-25741 (Kubernetes subPath symlink exchange); CVE-2024-21626; NIST SP 800-190 4.4.3

### HUNT-08 Pass data between stages by copy or volume to avoid TOCTOU · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Between stages such as dependency prefetch, compile and package, transfer data through a newly created volume or a tar archive. The consumer unpacks as non-root and rejects symlinks, hard links and device files. The previous stage's container must not have write access to the parent directory of the next stage's mount point.
- **Breaks**: Removes the race window where a path is a directory at check time and a symlink at mount time.
- **Applies when**: Multi-stage build pipelines
- **Self-hosted**: Unpack with tar --no-same-owner --no-overwrite-dir and filter out symlinks; or use BuildKit multi-stage COPY --from
- **Verify**: Review the stage hand-off logic in the orchestrator; in tests, plant a malicious symlink (ln -s / vendor) and confirm it is rejected
- **Source**: Docker Docs: Bind mounts; CVE-2021-25741 (Kubernetes subPath symlink exchange)

### HUNT-09 Mount only the needed leaf directory, not a writable parent · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Do not mount the workspace parent directory writable into the container (for example mounting /work writable only to write /work/vendor). Mount only the leaf directory and keep every other path invisible to the container.
- **Breaks**: An attacker cannot rename or replace sibling directories with symlinks inside the parent directory.
- **Applies when**: Build containers need to write cache or dependency directories
- **Self-hosted**: -v /work/job123/vendor:/src/vendor instead of -v /work/job123:/src
- **Verify**: grep -rnE '\-v [^ ]+:[^ ]+' <orchestrator source> and check the granularity of each mount
- **Source**: NIST SP 800-190 4.4.3; CIS Docker Benchmark v1.7.0 5.6

### HUNT-10 Treat dependency prefetch as untrusted execution: Cargo config and credential providers · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Cargo merges .cargo/config.toml from the current directory and every parent, and keys such as credential-provider, global-credential-providers, target.<triple>.runner/linker and build.rustc-wrapper all execute commands. Run prefetch in a sandbox with a clean CARGO_HOME, delete or ignore any .cargo/ config inside the user repository, and give it the same isolation as cargo fetch --locked / cargo vendor --locked.
- **Breaks**: Closes the entry point where the prefetch stage reads an attacker-supplied .cargo/config and runs arbitrary commands, or at least confines it to a sandbox at the same level as compilation.
- **Applies when**: You build user-submitted Rust code
- **Self-hosted**: Run rm -rf <src>/.cargo and set CARGO_HOME=/fresh before prefetch; execute in a sandbox with no credentials and no network (except the mirror)
- **Verify**: grep -rnE 'credential-provider|global-credential-providers|rustc-wrapper|runner\s*=|linker\s*=' $(find . -path '*/.cargo/config*') ; check that the orchestrator removes .cargo directories
- **Related**: HXLM-28 (same control seen from another layer; report it once and reference the others)
- **Source**: Cargo Book: Configuration (hierarchical structure); Cargo Book: Registry Authentication (credential providers)

### HUNT-11 Run compile-time code (build.rs, proc macros) only in a sandbox without credentials · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: build.rs and procedural macros run arbitrary code as the build user at compile time. The compile stage must meet the isolation, no-credential and restricted-network requirements of HUNT-01/04/13/16. Do not relax them because it is "only compiling".
- **Breaks**: Even if malicious code in build.rs runs, it cannot reach the host, credentials or the internet.
- **Applies when**: You build Rust code (or other languages that execute code at compile time)
- **Self-hosted**: Compile container with --network=none, --cap-drop=ALL, a dedicated UID and gVisor
- **Verify**: grep -rln 'build.rs' <user repository> ; check that the compile docker run arguments include --network none and a sandbox runtime
- **Source**: Cargo Book: Build Scripts; SLSA v1.0 Build L3 (isolated); OWASP Top 10 CI/CD Security Risks CICD-SEC-4

### HUNT-12 Disable or sandbox package-manager lifecycle scripts (npm/pnpm/yarn, pip, Gradle/Maven) · default Must
- **Tags**: `untrusted-code`, `build-service`, `ci`
- **Do**: For npm/yarn use --ignore-scripts or ignore-scripts=true in .npmrc; for pnpm use an onlyBuiltDependencies allowlist. For pip use --only-binary=:all: so setup.py does not run. Treat Gradle build scripts, the wrapper and plugins, Maven plugins and .mvn/extensions.xml as executable code: run them only in a sandbox and validate gradle-wrapper.jar.
- **Breaks**: Closes the entry points where preinstall/postinstall, setup.py or build plugins run attacker code during dependency installation.
- **Applies when**: You build user-submitted JS/Python/Java projects, or install third-party dependencies
- **AWS**: CodeArtifact as a controlled mirror
- **GCP**: Artifact Registry remote repositories as a controlled mirror
- **Alibaba Cloud**: Alibaba Cloud DevOps artifact repository / Alibaba Cloud mirrors
- **Self-hosted**: npm ci --ignore-scripts in CI; pip install --only-binary=:all: --require-hashes
- **Verify**: grep -rnE 'ignore-scripts|onlyBuiltDependencies|only-binary|require-hashes' .npmrc package.json pnpm-workspace.yaml .github/ ; grep -rn 'wrapper-validation' .github/
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-3; npm Docs: npm-install (--ignore-scripts); pip Docs: Secure installs (--require-hashes); Gradle Docs: Gradle Wrapper verification

### HUNT-13 Give untrusted code no network by default; allowlist only dependency mirrors · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Use --network=none for the compile and run stages. The dependency prefetch stage may reach only the internal proxy or mirrors (crates.io mirror, npm mirror), through an egress proxy that enforces a domain allowlist and logs requests.
- **Breaks**: An attacker cannot call back to C2, exfiltrate credentials or source, or reach internal cloud services.
- **Applies when**: You run user-submitted code
- **AWS**: Separate VPC/subnet + security groups that allow only the proxy; Route 53 Resolver DNS Firewall; domain allowlist in AWS Network Firewall
- **GCP**: VPC firewall rules + Secure Web Proxy / Cloud NAT restrictions; VPC Service Controls
- **Alibaba Cloud**: Security groups + Cloud Firewall NAT-boundary domain allowlist; restrict resolution with PrivateZone
- **Self-hosted**: docker network create --internal; Squid/Envoy egress proxy allowlist; nftables default deny
- **Verify**: docker inspect --format '{{.HostConfig.NetworkMode}}' <build-ctr> ; curl -m3 https://example.com inside the container should fail ; review security group egress rules
- **Source**: NIST SP 800-190 4.4.2; OWASP CI/CD Security Cheat Sheet; SLSA v1.0 Build L3 (isolated)

### HUNT-14 Block IMDS and internal cloud management endpoints from build and run nodes · default Must
- **Tags**: `untrusted-code`, `build-service`, `cloud`
- **Do**: Hosts that run untrusted code enforce IMDSv2 with hop limit=1, or have no instance role attached at all. Drop traffic from the container subnet to 169.254.169.254 and metadata.google.internal.
- **Breaks**: Even with host root, the attacker gets only an instance identity with no permissions, not ECR/S3 credentials.
- **Applies when**: Cloud hosts that run user-submitted code
- **AWS**: Attach no instance profile (or an empty-permission role) to build EC2 instances; HttpTokens=required, HopLimit=1; the orchestrator issues any needed permissions as short-lived credentials
- **GCP**: Build VMs use a dedicated SA with no roles, or --no-service-account; enable the GKE Metadata Server on GKE nodes
- **Alibaba Cloud**: Bind no RAM role to build ECS instances; metadata in hardened-only mode
- **Self-hosted**: Drop access to 169.254.169.254 with iptables
- **Verify**: aws ec2 describe-instances --instance-ids <id> --query 'Reservations[].Instances[].[IamInstanceProfile,MetadataOptions]' ; curl -m2 169.254.169.254 inside a build container should fail
- **Related**: HCTR-10, HIAM-04, HNET-08 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS Google Kubernetes Engine (GKE) Benchmark v1.6.0 5.4.1; Amazon EKS Best Practices Guide (Security - Identity and Access Management); Alibaba Cloud docs: Access instance metadata in hardened-only mode

### HUNT-15 Keep no long-lived credentials on build hosts; a separate component holds push credentials · default Must
- **Tags**: `untrusted-code`, `build-service`, `ci`
- **Do**: Build hosts store no ~/.docker/config.json, cloud AK/SK or git tokens. A separate release service outside the sandbox pushes images and artifacts with short-lived credentials. The build sandbox only outputs a tarball.
- **Breaks**: After a sandbox breakout the attacker still has no registry push credentials and cannot poison ECR/AR/ACR.
- **Applies when**: Build services, CI runners
- **AWS**: The release service uses temporary IAM role credentials for ecr:GetAuthorizationToken; build hosts lack this permission
- **GCP**: The release service pushes to Artifact Registry with short-lived Workload Identity tokens
- **Alibaba Cloud**: The release service pushes to ACR with STS temporary credentials from a RAM role
- **Self-hosted**: Keep credentials on a separate release machine or in a secret service that issues short-lived tokens per job
- **Verify**: On build hosts: ls -la ~/.docker ~/.aws ~/.config/gcloud ~/.aliyun ; env | grep -iE 'key|token|secret'
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-6; NIST SP 800-190 4.2.3; CIS Amazon EKS Benchmark v1.5.0 5.1.2

### HUNT-16 Build container environments explicitly; never let docker --env NAME inherit outer values · default Must
- **Tags**: `untrusted-code`, `build-service`, `ci`, `docker`
- **Do**: docker run -e NAME (without =value), or a bare variable name in --env-file, inherits the value from the caller's environment. The orchestrator should start from an empty environment (env -i) and pass allowlisted variables explicitly as NAME=value.
- **Breaks**: Prevents cloud credentials, GITHUB_TOKEN or registry passwords in the runner process from leaking implicitly into the untrusted build container.
- **Applies when**: The orchestrator starts builds with docker run / docker compose
- **Self-hosted**: Clear the environment before the orchestrator starts the docker CLI; review compose files for value-less entries like environment: - NAME
- **Verify**: grep -rnE '(-e|--env) [A-Z_]+( |$)' <orchestrator source> ; grep -rnE '^\s*-\s*[A-Z_]+\s*$' docker-compose*.y*ml ; docker inspect --format '{{.Config.Env}}' <build-ctr>
- **Related**: HW3S-28 (same control seen from another layer; report it once and reference the others)
- **Source**: Docker Docs: docker container run (--env); OWASP Top 10 CI/CD Security Risks CICD-SEC-6

### HUNT-17 Treat build logs as an exfiltration channel: cap length, redact, do not echo raw output · default Should
- **Tags**: `untrusted-code`, `build-service`, `ci`
- **Do**: build.rs/cargo output, compiler warnings and test stdout end up in build logs. Cap the length of logs shown to users, redact secret patterns, and alert on high-entropy strings or credential formats in logs. High-sensitivity services return only structured results.
- **Breaks**: Even if code in the sandbox obtains sensitive data, carrying it out through build logs is hard, and attempts trigger alerts.
- **Applies when**: Build services, online sandboxes and public CI that show build logs externally
- **AWS**: CloudWatch Logs data protection policies (sensitive data identification/masking)
- **GCP**: Cloud Logging + Sensitive Data Protection scanning
- **Alibaba Cloud**: SLS log redaction + alerts
- **Self-hosted**: Add gitleaks/trufflehog rule scanning to the log pipeline
- **Verify**: Check that the log display interface truncates and redacts; emit AKIA... as a test and confirm it is masked
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-10; OWASP Top 10 CI/CD Security Risks CICD-SEC-6

### HUNT-18 Set CPU, memory, disk, PID and time quotas for untrusted jobs · default Should
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Set --cpus, --memory, --pids-limit, --storage-opt size, ulimits and a hard timeout for each job. On timeout, force-destroy the whole microVM or container.
- **Breaks**: Stops crypto mining, fork bombs and disk filling from causing denial of service on the build service.
- **Applies when**: You run user-submitted code
- **AWS**: Fargate task size + timeout; CodeBuild timeoutInMinutes
- **GCP**: Cloud Build timeout; LimitRange on GKE
- **Alibaba Cloud**: ECI specifications + ACK ResourceQuota
- **Self-hosted**: docker run --pids-limit 256 --memory 2g --cpus 2 ; systemd-run limits
- **Verify**: docker inspect --format '{{.HostConfig.PidsLimit}} {{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}' <ctr>
- **Source**: CIS Docker Benchmark v1.7.0 5.11; CIS Docker Benchmark v1.7.0 5.29; OWASP Docker Security Cheat Sheet Rule #7

### HUNT-19 Build orchestrators avoid docker.sock; use daemonless or restricted build backends · default Must
- **Tags**: `ci`, `untrusted-code`, `build-service`, `docker`
- **Do**: To build images in CI, use rootless BuildKit, Kaniko, rootless Buildah or a managed build service. Do not use privileged Docker-in-Docker or mount the host socket.
- **Breaks**: Even if the runner process is compromised, no API is available to start privileged containers.
- **Applies when**: CI builds container images
- **AWS**: CodeBuild (avoid privilegedMode where possible) or Kaniko on Fargate/EKS
- **GCP**: Cloud Build; Kaniko on GKE
- **Alibaba Cloud**: ACR Enterprise Edition build service; Kaniko on ACK
- **Self-hosted**: buildkitd rootless / buildah --isolation chroot
- **Verify**: grep -rnE 'docker:dind|docker\.sock|privileged' .gitlab-ci.yml .github/ Jenkinsfile
- **Related**: HCTR-01, HHOST-06 (same control seen from another layer; report it once and reference the others)
- **Source**: CIS Docker Benchmark v1.7.0 5.32; OWASP Docker Security Cheat Sheet Rule #1; OWASP Docker Security Cheat Sheet Rule #11

### HUNT-20 Do not run public repositories or external PRs on self-hosted runners · default Must
- **Tags**: `ci`
- **Do**: Run fork PRs, public repositories and external contributions only on hosted ephemeral runners. Split self-hosted runners into runner groups by trust level, limited to private repositories and trusted branches.
- **Breaks**: Outsiders cannot run code on a runner inside the company network by opening a PR.
- **Applies when**: You use self-hosted runners for GitHub Actions / GitLab CI
- **Self-hosted**: Limit GitHub runner groups to specific repositories and workflows; GitLab protected runners
- **Verify**: gh api orgs/<org>/actions/runner-groups ; grep -rn 'runs-on: self-hosted' .github/workflows
- **Source**: GitHub Docs: Security hardening for GitHub Actions (Hardening for self-hosted runners); OWASP Top 10 CI/CD Security Risks CICD-SEC-4; OWASP Top 10 CI/CD Security Risks CICD-SEC-5

### HUNT-21 Layer the full container baseline on sandbox containers · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: On top of the sandbox runtime, apply every setting from HCTR-03/04/05/06/07 to untrusted containers (non-root, drop ALL, no-new-privileges, read-only root). Keep maskedPaths such as /proc/kcore and /proc/sys masked (do not use --security-opt systempaths=unconfined).
- **Breaks**: Defense in depth: the failure of any single layer (such as a writable /proc) does not lead straight to an escape.
- **Applies when**: You run user-submitted code
- **AWS**: user, readonlyRootFilesystem and linuxParameters in Fargate/ECS task definitions
- **GCP**: Apply restricted PSS to GKE Sandbox Pods as well
- **Alibaba Cloud**: Apply restricted PSS to ACK sandboxed-container Pods as well
- **Self-hosted**: docker run --user 20000 --cap-drop ALL --security-opt no-new-privileges --read-only
- **Verify**: grep -rn 'systempaths=unconfined' . ; docker inspect <build-ctr> and check User/CapDrop/SecurityOpt/ReadonlyRootfs
- **Source**: Kubernetes Pod Security Standards; CIS Docker Benchmark v1.7.0 5.4; CIS Docker Benchmark v1.7.0 5.26

### HUNT-22 Separate build and release identities; sign outside the sandbox · default Should
- **Tags**: `build-service`, `ci`, `untrusted-code`
- **Do**: The sandbox only produces artifacts and digests. A trusted component outside the sandbox computes the digest, generates provenance and signs, so code inside the sandbox cannot forge provenance.
- **Breaks**: A compromised build cannot forge signatures or provenance, and downstream verification detects tampering.
- **Applies when**: You distribute build artifacts externally (including source verification results)
- **AWS**: The release service calls AWS Signer / KMS asymmetric keys
- **GCP**: Cloud KMS + Binary Authorization attestor
- **Alibaba Cloud**: KMS + ACR Enterprise Edition image signing
- **Self-hosted**: Run cosign sign on a separate signing machine with the private key in an HSM/KMS
- **Verify**: Check that the signing step runs in a different job from the build and which principals can use the signing key
- **Source**: SLSA v1.0 Build L3 (provenance unforgeable); OWASP Top 10 CI/CD Security Risks CICD-SEC-9

### HUNT-23 Monitor build hosts at runtime and alert on escapes · default Should
- **Tags**: `untrusted-code`, `build-service`
- **Do**: Deploy runtime detection (such as Falco) on build hosts. Alert when a container writes /proc/*/mem, accesses docker.sock, mounts the host root, reaches IMDS or creates a privileged container.
- **Breaks**: Shortens the time from escape to detection, so credentials can be revoked quickly.
- **Applies when**: Hosts that run user-submitted code
- **AWS**: GuardDuty Runtime Monitoring (EC2/ECS/EKS)
- **GCP**: GKE Threat Detection (Security Command Center)
- **Alibaba Cloud**: Security Center container runtime threat detection
- **Self-hosted**: Falco rules: Write below root / Launch Privileged Container / Contact EC2 Instance Metadata Service From Container
- **Verify**: Check that Falco/GuardDuty covers the build nodes; trigger a test event and confirm the alert arrives
- **Related**: HHOST-10, HMON-08 (same control seen from another layer; report it once and reference the others)
- **Source**: NIST SP 800-190 4.4.5; OWASP Top 10 CI/CD Security Risks CICD-SEC-10

### HUNT-24 Isolate source and work directories per job and clean up after builds · default Should
- **Tags**: `untrusted-code`, `build-service`, `multi-tenant`
- **Do**: Each job uses its own random directory (mktemp -d, 0700, owned by the job's UID). Jobs do not share caches such as target/ or ~/.cargo/registry. Shared caches are mounted read-only and filled only by a trusted process.
- **Breaks**: Prevents one job from poisoning a shared cache used by later jobs, or reading other users' source code.
- **Applies when**: Multi-tenant build services
- **Self-hosted**: Mount the shared dependency cache read-only, with writes only from a trusted warm-up job
- **Verify**: ls -ld <workdir>/* to check permissions and owners; grep the orchestrator to confirm cache directories are mounted read-only
- **Source**: OWASP Top 10 CI/CD Security Risks CICD-SEC-3; SLSA v1.0 Build L3 (isolated)

### HUNT-25 Run plugins and extensions in separate processes with a capability allowlist · default Should
- **Tags**: `untrusted-code`
- **Do**: Run third-party plugins and user scripts in a separate process or sandbox (WASM, gVisor, a separate container). Expose capabilities only through a restricted RPC, and share no process memory, filesystem or credentials with the main service.
- **Breaks**: When a plugin is abused, the impact stays inside the plugin sandbox.
- **Applies when**: The product supports user plugins, custom scripts or webhook code
- **AWS**: A separate Lambda function and role per plugin
- **GCP**: Cloud Run / Cloud Functions with separate service accounts
- **Alibaba Cloud**: Function Compute (FC) with separate roles
- **Self-hosted**: Run plugins in wasmtime/wasmer with limited WASI capabilities
- **Verify**: Review the plugin loading code for eval/require of user code inside the main process
- **Source**: NIST SP 800-190 4.3.4; OWASP CI/CD Security Cheat Sheet

### HUNT-26 Enable an authorization plugin and auditing on the host Docker daemon · default Nice
- **Tags**: `docker`, `untrusted-code`, `build-service`
- **Do**: If the Docker daemon must stay, configure authorization-plugins to reject requests with Privileged, Binds to sensitive host paths, or PidMode=host. Log access to docker.sock with auditd.
- **Breaks**: Even if docker.sock is exposed by accident, requests to start privileged containers or mount the root directory are rejected and leave a trail.
- **Applies when**: Build hosts still run dockerd
- **Self-hosted**: authorization-plugins in daemon.json + OPA policy; auditctl -w /var/run/docker.sock -k docker
- **Verify**: grep -n authorization-plugins /etc/docker/daemon.json ; auditctl -l | grep docker.sock
- **Source**: CIS Docker Benchmark v1.7.0 2.12; CIS Docker Benchmark v1.7.0 1.1.3

### HUNT-27 Put build hosts in a separate account/project and network to limit blast radius · default Should
- **Tags**: `untrusted-code`, `build-service`, `cloud`
- **Do**: Put the infrastructure that builds untrusted code in a separate AWS account, GCP project or Alibaba Cloud Resource Directory account, with no peering to production VPCs. IAM trust allows only the release service to pull artifacts, one way.
- **Breaks**: After host root is taken, the attacker cannot move laterally to the production network or production credentials.
- **Applies when**: You run user-submitted code
- **AWS**: Separate account in AWS Organizations + SCPs that forbid creating IAM users/access keys
- **GCP**: Separate GCP project + organization policies
- **Alibaba Cloud**: Separate Resource Directory member account + control policies
- **Self-hosted**: Separate VPS / separate physical network segment
- **Verify**: Check the build VPC's peering connections, route tables and cross-account role trust policies
- **Source**: NIST SP 800-190 4.3.4; OWASP Top 10 CI/CD Security Risks CICD-SEC-5

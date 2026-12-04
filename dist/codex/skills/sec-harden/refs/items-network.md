# Network and internal traffic

Items `HNET-01`…`HNET-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HNET-01 Tier the VPC: public subnets hold only load balancers and NAT; apps and data go in private subnets with no public IPs · default Must
- **Tags**: `cloud`
- **Do**: Split subnets into public, app and data tiers. Only ALB/NLB and NAT gateways sit in public subnets that route to an Internet Gateway. EC2/VM/ECS nodes, databases and caches all go in private subnets, and subnet or org policy blocks automatic public IP assignment.
- **Breaks**: Removes the entry point where attackers scan, brute-force and exploit hosts or databases directly from the internet. They must first break through the edge tier.
- **Applies when**: All projects that use a cloud VPC
- **AWS**: Subnet MapPublicIpOnLaunch=false; private subnet route tables have no 0.0.0.0/0 -> igw; egress goes through NAT Gateway
- **GCP**: Org Policy constraints/compute.vmExternalIpAccess restricts external IPs; private subnets use Cloud NAT
- **Alibaba Cloud**: Tier the vSwitches; ECS instances get no public IP/EIP; egress goes through a NAT gateway
- **Self-hosted**: On a VPS, carry service-to-service traffic on the internal NIC or private network; the public NIC exposes only the reverse proxy ports
- **Verify**: grep -rn 'map_public_ip_on_launch\s*=\s*true\|associate_public_ip_address\s*=\s*true\|access_config' in IaC; ops: aws ec2 describe-instances --query 'Reservations[].Instances[?PublicIpAddress!=null].[InstanceId,PublicIpAddress]'; gcloud compute instances list --format='table(name,networkInterfaces[].accessConfigs[].natIP)'
- **Source**: AWS Well-Architected Security Pillar SEC05-BP01 Create network layers; CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.9; NIST SP 800-53 Rev.5 SC-7

### HNET-02 Never open 22, 3389 or any database/admin port to 0.0.0.0/0 or ::/0 · default Must
- **Tags**: `all`
- **Do**: Inbound rules for 0.0.0.0/0 and ::/0 allow only 80/443, ideally only on the load balancer. SSH/RDP, databases (3306/5432/6379/27017/9200 etc.), the Docker API (2375/2376), the K8s API and kubelet (10250) accept traffic only from internal security groups or a bastion. NACLs also must not allow 0.0.0.0/0 to 22/3389.
- **Breaks**: Cuts off the whole attack chain of brute-forcing admin ports and unauthenticated access to data services (such as an exposed Redis or Docker API) from the internet.
- **Applies when**: All projects
- **AWS**: Security Groups and Network ACLs; Security Hub controls EC2.53/EC2.54/EC2.21
- **GCP**: VPC firewall rules / Cloud NGFW firewall policies; sourceRanges must not include 0.0.0.0/0 for tcp:22/3389
- **Alibaba Cloud**: ECS security group inbound rules must not authorize 0.0.0.0/0; Cloud Config rule for high-risk security group ports
- **Self-hosted**: ufw/nftables deny inbound by default and allow only 80/443; mirror the same rules in the provider's console firewall
- **Verify**: grep -rnE 'cidr_blocks.*0\.0\.0\.0/0|ipv6_cidr_blocks.*::/0|source_ranges.*0\.0\.0\.0/0' and check the ports; aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0; gcloud compute firewall-rules list --filter='sourceRanges:0.0.0.0/0'
- **Source**: CIS AWS Foundations Benchmark v5.0.0 5.2; CIS AWS Foundations Benchmark v5.0.0 5.3; CIS AWS Foundations Benchmark v5.0.0 5.4; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.6; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.7; CIS Alibaba Cloud Foundation Benchmark v2.0.0; Alibaba Cloud ECS security best practices (restrict source addresses for admin ports)

### HNET-03 Disable default security groups and networks; use explicitly defined ones · default Should
- **Tags**: `cloud`
- **Do**: On AWS, strip all inbound and outbound rules from the default security group and attach it to nothing. On GCP, delete the default network (it ships with permissive default-allow-ssh/rdp/internal rules) and block its creation. On Alibaba Cloud, do not rely on the permissive rules of the default security group.
- **Breaks**: Stops new resources from landing in a default network or security group and gaining loose internal or internet reachability by accident.
- **Applies when**: All projects that use a cloud VPC
- **AWS**: The default security group in every VPC has no rules (Security Hub EC2.2)
- **GCP**: Delete the default network; Org Policy constraints/compute.skipDefaultNetworkCreation; no legacy networks exist
- **Alibaba Cloud**: Remove 0.0.0.0/0 inbound rules from the default security group; bind resources to custom security groups
- **Verify**: aws ec2 describe-security-groups --filters Name=group-name,Values=default --query 'SecurityGroups[].[GroupId,IpPermissions,IpPermissionsEgress]'; gcloud compute networks list (default must not appear)
- **Source**: CIS AWS Foundations Benchmark v5.0.0 5.5; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.1; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.2

### HNET-04 Allow east-west traffic per role: reference security groups, not the whole VPC CIDR · default Must
- **Tags**: `cloud`, `selfhosted`
- **Do**: Give each service role its own security group and write rules such as "app-sg allows 8080 from lb-sg" and "db-sg allows 5432 from app-sg". Do not allow all ports across 10.0.0.0/8 or the whole VPC CIDR. New access paths go through IaC review.
- **Breaks**: A compromised host or container cannot scan laterally or reach every database, management plane and service in the same VPC.
- **Applies when**: All multi-service projects
- **AWS**: Security group rules use an SG ID as the source (referenced security group)
- **GCP**: Firewall rules use target/source service accounts or secure tags instead of CIDRs
- **Alibaba Cloud**: Security group rules authorize a security group ID; change the default intra-group connectivity to intra-group isolation
- **Self-hosted**: nftables allowlists by source IP and port, or split networks with WireGuard
- **Verify**: grep -rnE 'cidr_blocks.*(10\.0\.0\.0/8|172\.16\.0\.0/12|192\.168\.0\.0/16)' and check whether all ports are open (from_port=0,to_port=65535 or protocol=-1); aws ec2 describe-security-groups --query 'SecurityGroups[].IpPermissions[?IpProtocol==`-1`]'
- **Source**: AWS Well-Architected Security Pillar SEC05-BP02 Control traffic flow within your network layers; NIST SP 800-53 Rev.5 SC-7(5); NIST SP 800-53 Rev.5 AC-4; OWASP Network Segmentation Cheat Sheet

### HNET-05 Deny egress by default; allow only required domains and endpoints · default Must
- **Tags**: `cloud`, `selfhosted`, `ci`, `pii`
- **Do**: Route all private subnet egress through an egress firewall or proxy that allows an FQDN allowlist (package registries, third-party APIs, cloud service endpoints) and denies and logs everything else. Build and production environments use separate allowlists.
- **Breaks**: A compromised host cannot call back to C2, download attack tools, or send stolen credentials and data to arbitrary addresses.
- **Applies when**: All projects that handle sensitive data or run build/CI nodes
- **AWS**: AWS Network Firewall stateful domain lists or Route 53 Resolver DNS Firewall; tighten security group egress rules
- **GCP**: Cloud NGFW firewall policy FQDN objects / Secure Web Proxy; default egress deny rule
- **Alibaba Cloud**: Cloud Firewall outbound access control / NAT border firewall domain allowlist
- **Self-hosted**: iptables OUTPUT default DROP plus a Squid/Envoy forward proxy with a domain allowlist
- **Verify**: grep -rn 'egress' in IaC for allow-all 0.0.0.0/0 rules; ops: on an instance, curl -m5 https://example.com must fail and allowlisted domains must succeed
- **Source**: NIST SP 800-53 Rev.5 SC-7(5); AWS Well-Architected Security Pillar SEC05-BP03 Implement inspection-based protection; OWASP Server Side Request Forgery Prevention Cheat Sheet

### HNET-06 Reach cloud service APIs (object storage, registries, STS, KMS) through private endpoints with endpoint policies · default Should
- **Tags**: `cloud`
- **Do**: Create VPC endpoints for S3/ECR/STS/KMS/Secrets Manager and attach endpoint policies that allow only this account's resources. On GCP, enable Private Google Access and set a service perimeter with VPC Service Controls. On Alibaba Cloud, use PrivateLink and OSS internal endpoints.
- **Breaks**: Cloud API traffic stays off the internet, and leaked credentials can reach only the named account's resources, which lowers the risk of cross-account data exfiltration.
- **Applies when**: Projects that use managed cloud services
- **AWS**: Gateway/Interface VPC Endpoints + endpoint policy (aws:ResourceAccount / aws:PrincipalOrgID)
- **GCP**: Private Google Access、Private Service Connect、VPC Service Controls service perimeter
- **Alibaba Cloud**: PrivateLink; OSS/ACR use internal VPC endpoints
- **Verify**: aws ec2 describe-vpc-endpoints --query 'VpcEndpoints[].[ServiceName,PolicyDocument]'; gcloud access-context-manager perimeters list; grep -rn 'aws_vpc_endpoint\|google_access_context_manager_service_perimeter' in IaC
- **Source**: AWS Well-Architected Security Pillar SEC05-BP02 Control traffic flow within your network layers; AWS whitepaper: Building a Data Perimeter on AWS; Google Cloud: VPC Service Controls overview

### HNET-07 Data perimeter: instance credentials and key resources work only from your VPC or org network · default Should
- **Tags**: `cloud`
- **Do**: Add network conditions (aws:SourceVpc, aws:SourceVpce, aws:ec2InstanceSourceVPC) to S3/ECR resource policies or SCPs so EC2 role credentials copied to an outside machine stop working. On GCP, use VPC Service Controls to block calls from outside the perimeter. On Alibaba Cloud, use acs:SourceVpc / acs:SourceIp conditions in RAM policies.
- **Breaks**: Even if an attacker takes instance credentials from IMDS or an ECR token, they cannot call the API from their own machine.
- **Applies when**: Projects that call cloud APIs with instance roles or service accounts
- **AWS**: SCP/resource policy conditions aws:ec2InstanceSourceVPC, aws:ec2InstanceSourcePrivateIPv4, aws:SourceVpce; GuardDuty finding UnauthorizedAccess:IAMUser/InstanceCredentialExfiltration.OutsideAWS
- **GCP**: VPC Service Controls (including access levels)
- **Alibaba Cloud**: RAM policy Condition: acs:SourceVpc, acs:SourceIp
- **Verify**: grep -rn 'aws:SourceVpc\|aws:ec2InstanceSourceVPC\|aws:SourceVpce\|acs:SourceVpc' in IaC and policy JSON; aws organizations list-policies --filter SERVICE_CONTROL_POLICY
- **Source**: AWS whitepaper: Building a Data Perimeter on AWS; AWS IAM User Guide: AWS global condition context keys; Google Cloud: VPC Service Controls overview

### HNET-08 Block container and pod access to the metadata address 169.254.169.254 · default Must
- **Tags**: `cloud`, `docker`, `k8s`, `untrusted-code`, `ci`
- **Do**: For containers that do not need instance credentials, deny egress to 169.254.169.254/32 (and fd00:ec2::254) in host iptables (DOCKER-USER chain) or in K8s NetworkPolicy/CiliumNetworkPolicy. Pods call cloud APIs through IRSA/EKS Pod Identity, GKE Workload Identity Federation or ACK RRSA instead.
- **Breaks**: SSRF or code execution inside a container cannot read the node's cloud credentials directly, which cuts the "container -> IMDS -> cloud account" step.
- **Applies when**: Running containers, K8s or build jobs on virtual machines
- **AWS**: EKS: IRSA / EKS Pod Identity + IMDSv2 hop limit 1; self-managed Docker hosts: iptables -I DOCKER-USER -d 169.254.169.254 -j DROP
- **GCP**: GKE Workload Identity Federation (enable the GKE metadata server, which hides the node service account)
- **Alibaba Cloud**: ACK RRSA; restrict pod access to metadata as described in the ACK doc "Securely access ECS instance metadata"
- **Self-hosted**: Block containers from reaching the provider's metadata address; on a VPS with no metadata service, still block access to internal management addresses
- **Verify**: Inside a container, curl -m3 http://169.254.169.254/ must time out; kubectl get networkpolicy -A; grep -rn '169.254.169.254' in deployment manifests and host init scripts
- **Related**: HCTR-10, HIAM-04, HUNT-14 (same control seen from another layer; report it once and reference the others)
- **Source**: OWASP Server Side Request Forgery Prevention Cheat Sheet; AWS whitepaper: Security practices for multi-tenant SaaS applications using Amazon EKS (Restrict the use of host networking and block access to instance metadata service); Alibaba Cloud ACK docs: Securely access ECS instance metadata

### HNET-09 Enable flow logs on every VPC and store them centrally to detect lateral movement and exfiltration · default Should
- **Tags**: `cloud`
- **Do**: Turn on Flow Logs for all VPCs/subnets (REJECT at minimum, ALL recommended) and deliver them to a separate log account/project with at least 90 days retention. Alert on unusual egress, such as heavy traffic to unknown IPs or to metadata ports other than 169.254.169.254.
- **Breaks**: Does not block attacks directly, but makes lateral movement, port scanning and data exfiltration detectable and investigable.
- **Applies when**: All projects that use a cloud VPC
- **AWS**: VPC Flow Logs -> S3/CloudWatch Logs (Security Hub EC2.6)
- **GCP**: enable-flow-logs on every subnet
- **Alibaba Cloud**: VPC flow logs -> SLS Log Service (Cloud Config rule "VPC flow logs enabled")
- **Self-hosted**: Collect conntrack/nftables logs or Zeek output into central logging
- **Verify**: aws ec2 describe-flow-logs; gcloud compute networks subnets list --format='table(name,enableFlowLogs)'; grep -rn 'aws_flow_log\|log_config' in IaC
- **Source**: CIS AWS Foundations Benchmark v5.0.0 3.7; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.8; Alibaba Cloud Cloud Config CIS compliance package (VPC flow log rule)

### HNET-10 Do not trust network location: authenticate service-to-service calls with mTLS or signed tokens · default Should
- **Tags**: `api`, `k8s`
- **Do**: Internal APIs, admin interfaces and metrics endpoints must not skip authentication because a call "comes from the internal network". Services use mTLS (certificates issued automatically by a service mesh) or short-lived service tokens, and authorization is based on service identity.
- **Breaks**: After one internal node is compromised, the attacker cannot call other services' internal or admin APIs just because they are reachable.
- **Applies when**: Microservice or multi-service projects, or projects with internal admin APIs
- **AWS**: Amazon VPC Lattice auth policies (IAM SigV4) or Istio on EKS; ACM Private CA issues internal certificates
- **GCP**: Cloud Service Mesh (mTLS STRICT); Cloud Run service-to-service calls use ID tokens
- **Alibaba Cloud**: Service Mesh ASM with mTLS enabled (PeerAuthentication STRICT)
- **Self-hosted**: Istio/Linkerd or Nginx/Envoy mutual TLS, with an internal CA such as step-ca
- **Verify**: kubectl get peerauthentication -A (must be STRICT); grep -rn 'verify_client\|ssl_verify_client\|mtls' in config; curl to an internal service from an unauthorized pod must return 401/403 or fail TLS
- **Source**: NIST SP 800-207 Zero Trust Architecture, Section 2.1 Tenets of Zero Trust; OWASP Microservices Security Cheat Sheet; AWS Well-Architected Security Pillar: Protecting networks (Zero Trust)

### HNET-11 Default-deny all ingress and egress per Kubernetes namespace; allow as needed · default Should
- **Tags**: `k8s`
- **Do**: Deploy a default-deny-all NetworkPolicy in every namespace, then declare the allowed ingress/egress per service. Confirm the CNI actually enforces NetworkPolicy, otherwise the policies have no effect.
- **Breaks**: A single compromised pod cannot freely reach other pods, kube-system components or external networks.
- **Applies when**: Projects that use Kubernetes
- **AWS**: Enable network policy support in the EKS VPC CNI, or use Calico/Cilium
- **GCP**: GKE Dataplane V2 (built-in NetworkPolicy enforcement)
- **Alibaba Cloud**: ACK Terway network plugin (supports NetworkPolicy; CIS compliance package rule "ACK cluster uses Terway")
- **Self-hosted**: Calico/Cilium
- **Verify**: kubectl get networkpolicy -A; check that every app namespace has a policy with podSelector: {} and policyTypes containing both Ingress and Egress
- **Source**: OWASP Kubernetes Security Cheat Sheet; NIST SP 800-53 Rev.5 SC-7(5); Alibaba Cloud Cloud Config CIS compliance package (ACK uses the Terway network plugin)

### HNET-12 Keep databases, caches, queues and search engines off the internet; accept only the app security group · default Must
- **Tags**: `postgres`, `mysql`, `redis`, `mongodb`, `kafka`, `rabbitmq`, `elasticsearch`
- **Do**: Disable public access and public addresses on RDS/Cloud SQL/Alibaba Cloud RDS, and keep 0.0.0.0/0 out of allowlists. Apply the same to Redis, Elasticsearch and MQ. Ops connections go through session manager port forwarding or a bastion.
- **Breaks**: Cuts off the whole class of attacks where data stores are brute-forced, accessed without auth or dumped directly from the internet.
- **Applies when**: All projects that use databases or middleware
- **AWS**: RDS PubliclyAccessible=false (Security Hub RDS.2); ElastiCache/OpenSearch inside the VPC
- **GCP**: Cloud SQL with Private IP only; authorizedNetworks excludes 0.0.0.0/0
- **Alibaba Cloud**: Disable the RDS public address; allowlist excludes 0.0.0.0/0 (CIS compliance package rule "RDS instances do not allow public access")
- **Self-hosted**: Bind databases to an internal address; the firewall allows only app hosts
- **Verify**: aws rds describe-db-instances --query 'DBInstances[].[DBInstanceIdentifier,PubliclyAccessible]'; gcloud sql instances list --format='table(name,settings.ipConfiguration.ipv4Enabled,settings.ipConfiguration.authorizedNetworks)'; grep -rn 'publicly_accessible\s*=\s*true\|bind 0.0.0.0'
- **Source**: CIS AWS Foundations Benchmark v5.0.0 2.2.3; CIS Google Cloud Platform Foundation Benchmark v3.0.0 6.5; CIS Google Cloud Platform Foundation Benchmark v3.0.0 6.6; Alibaba Cloud Cloud Config CIS compliance package (RDS instances do not allow public access)

### HNET-13 No public SSH for ops: use session manager, IAP tunnels or a bastion, and close inbound port 22 · default Must
- **Tags**: `cloud`, `selfhosted`
- **Do**: Remove public jump hosts. Use SSM Session Manager or EC2 Instance Connect Endpoint, GCP IAP TCP forwarding, or Alibaba Cloud Assistant session management or Bastionhost. With IAP, the firewall allows only 35.235.240.0/20 to port 22.
- **Breaks**: Removes the SSH attack surface; every ops session is authenticated, uses MFA and leaves an audit record.
- **Applies when**: Projects that need to log in to hosts
- **AWS**: AWS Systems Manager Session Manager; EC2 Instance Connect Endpoint
- **GCP**: Identity-Aware Proxy TCP forwarding (firewall source 35.235.240.0/20)
- **Alibaba Cloud**: Cloud Assistant session management; Bastionhost
- **Self-hosted**: Teleport/WireGuard, with SSH reachable only from the VPN range
- **Verify**: aws ec2 describe-security-groups --filters Name=ip-permission.from-port,Values=22 ; gcloud compute firewall-rules list --filter='allowed[].ports:22'; aws ssm describe-instance-information to confirm all instances are online
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.10; AWS Well-Architected Security Pillar SEC06-BP03 Reduce manual management and interactive access; NIST SP 800-53 Rev.5 AC-17(3)

### HNET-14 Put internal tools (Grafana, Kibana, admin panels, CI consoles) behind an identity-aware proxy or VPN, not IP allowlists · default Should
- **Tags**: `all`
- **Do**: Place internal web tools on the private network behind AWS Verified Access, GCP IAP or a VPN. Access requires SSO + MFA and can add device posture conditions.
- **Breaks**: Prevents default passwords and unpatched bugs in internal tools from being exploited from the internet, and stops IP allowlists from being bypassed through a shared egress IP.
- **Applies when**: Projects with internal web admin tools
- **AWS**: AWS Verified Access; AWS Client VPN (SAML authentication)
- **GCP**: Identity-Aware Proxy for HTTPS resources; BeyondCorp Enterprise / Chrome Enterprise Premium context-aware access
- **Alibaba Cloud**: SASE (Secure Access Service Edge) or VPN Gateway SSL-VPN (two-factor authentication)
- **Self-hosted**: oauth2-proxy / Pomerium in front, plus WireGuard
- **Verify**: From outside, an unauthenticated curl -I https://grafana.<domain> must redirect to the IdP login or be unreachable; check LB/Ingress annotations for IAP/auth config
- **Source**: NIST SP 800-207 Zero Trust Architecture; Google Cloud: Identity-Aware Proxy overview; NIST SP 800-53 Rev.5 AC-17

### HNET-15 DNS: enable query logging and DNS firewall; enable DNSSEC on public zones · default Should
- **Tags**: `all`
- **Do**: Log DNS queries inside the VPC centrally and block known malicious domains. DNS egress goes only through the cloud resolver; direct port 53 to the internet is blocked to stop DNS tunneling. Public authoritative zones use DNSSEC and do not use RSASHA1.
- **Breaks**: Detects and blocks DNS-based C2 and exfiltration, and prevents DNS hijacking that spoofs your domains.
- **Applies when**: All projects
- **AWS**: Route 53 Resolver query logging + Route 53 Resolver DNS Firewall; Route 53 DNSSEC signing
- **GCP**: Cloud DNS logging (per VPC); Cloud DNS DNSSEC
- **Alibaba Cloud**: Alibaba Cloud DNS PrivateZone + Cloud Firewall DNS protection; Alibaba Cloud DNS DNSSEC (support depends on edition)
- **Self-hosted**: Unbound/CoreDNS with logging + RPZ blocklist; firewall blocks direct connections to external port 53
- **Verify**: aws route53resolver list-resolver-query-log-configs; gcloud dns policies list; on an instance, dig @8.8.8.8 example.com must fail
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.12; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.3; CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.4; NIST SP 800-53 Rev.5 SC-20; NIST SP 800-53 Rev.5 SC-21

### HNET-16 Separate production, staging, development and CI into their own accounts/projects and VPCs, with no connectivity by default · default Must
- **Tags**: `all`
- **Do**: Each environment gets its own cloud account (AWS Organizations member account / GCP project / Alibaba Cloud Resource Directory member). VPC peering or Transit Gateway allows only the routes that are clearly needed, and development cannot route to the production data tier.
- **Breaks**: If a development or build environment is compromised, the attacker does not get direct reachability to the production network or production account permissions.
- **Applies when**: All projects with multiple environments
- **AWS**: AWS Organizations multi-account; Transit Gateway route table isolation
- **GCP**: Separate Resource Manager folders/projects; Shared VPC with one host project per environment
- **Alibaba Cloud**: Resource Directory with multiple member accounts; Cloud Enterprise Network (CEN) route isolation
- **Self-hosted**: Use different VPSs/private networks per environment; never share an internal network
- **Verify**: aws organizations list-accounts; aws ec2 describe-route-tables and check destination ranges of pcx-/tgw- routes; grep -rn 'vpc_peering\|transit_gateway' in IaC
- **Source**: AWS Well-Architected Security Pillar SEC01-BP01 Separate workloads using accounts; NIST SP 800-53 Rev.5 SC-7(21)

### HNET-17 Put CI/build nodes in an isolated subnet with no access to production databases, internal management planes or other hosts' admin ports · default Must
- **Tags**: `ci`, `untrusted-code`, `build-service`
- **Do**: The build runner subnet's security group allows egress only to the code repository, package mirrors and the image registry push endpoint. All inbound traffic is denied, and the subnet cannot route to the production VPC.
- **Breaks**: Malicious dependencies or a poisoned pipeline running in a build job cannot move laterally from the build host into production.
- **Applies when**: Projects with self-hosted CI/CD runners
- **AWS**: Separate VPC/subnet + security groups + Network Firewall allowlist
- **GCP**: Separate VPC + firewall egress allowlist (Cloud NGFW FQDN)
- **Alibaba Cloud**: Separate VPC/vSwitch + Cloud Firewall outbound allowlist
- **Self-hosted**: Dedicated build host or network segment; the firewall allows only the repository and image registries
- **Verify**: On the runner, nc -zv <production DB address> 5432 must fail; review the runner security group rules
- **Source**: OWASP CI/CD Security Cheat Sheet; AWS Well-Architected Security Pillar SEC05-BP02 Control traffic flow within your network layers

### HNET-18 Enable the platform's baseline DDoS protection and keep the origin IP hidden · default Should
- **Tags**: `public-web`, `api`
- **Do**: Use the platform defaults for L3/L4 volumetric protection (AWS Shield Standard, GCP default network protection, Alibaba Cloud Anti-DDoS Origin Basic). For critical services, evaluate Shield Advanced, Cloud Armor Enterprise or Anti-DDoS Pro. Keep the origin IP out of public DNS records, email headers and historical DNS data.
- **Breaks**: Reduces outages from volumetric attacks and stops attackers from bypassing protection to hit the origin directly.
- **Applies when**: Projects that serve external users
- **AWS**: AWS Shield Standard (default) / Shield Advanced
- **GCP**: Google Cloud Armor（Standard / Enterprise）
- **Alibaba Cloud**: Anti-DDoS Origin; Anti-DDoS Pro
- **Self-hosted**: Put Cloudflare or similar in front; the origin firewall allows only the front provider's IPs
- **Verify**: dig every record for the service domain and confirm none points at the origin's public IP; aws shield describe-subscription (if Advanced is purchased)
- **Source**: AWS whitepaper: AWS Best Practices for DDoS Resiliency; NIST SP 800-53 Rev.5 SC-5; OWASP Denial of Service Cheat Sheet

### HNET-19 Manage all network config in IaC and alert on security group, firewall, route and gateway changes in real time · default Should
- **Tags**: `cloud`
- **Do**: Change security groups, firewall rules, route tables and gateways only through reviewed IaC such as Terraform. Alert on manual console changes (CloudTrail/audit log events) and run regular drift detection.
- **Breaks**: Detects attackers or mistakes that temporarily open ports or add routes for exfiltration or persistence.
- **Applies when**: All projects that use a cloud
- **AWS**: EventBridge/CloudWatch metric filters on AuthorizeSecurityGroupIngress, CreateRoute and similar; AWS Config
- **GCP**: Log-based metrics and alerts for firewall rule, route and network changes
- **Alibaba Cloud**: ActionTrail + CloudMonitor event alerts; Cloud Config
- **Self-hosted**: Keep firewall config in Git and have Ansible re-converge it on a schedule
- **Verify**: Check aws cloudwatch describe-alarms for alarms on security group/NACL/route changes; gcloud logging metrics list; terraform plan must show no drift
- **Source**: CIS AWS Foundations Benchmark v1.4.0 4.10; CIS AWS Foundations Benchmark v1.4.0 4.11; CIS AWS Foundations Benchmark v1.4.0 4.13; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.7; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.8; CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.9

### HNET-20 Disable IP forwarding and keep source/destination checks on instances (except NAT/router instances) · default Nice
- **Tags**: `cloud`, `selfhosted`
- **Do**: Regular instances do not enable IP forwarding. On AWS, keep SourceDestCheck=true. On GCP, do not set canIpForward when creating instances.
- **Breaks**: Prevents a compromised host from being used as an internal router or pivot that forwards traffic around network tiers.
- **Applies when**: All projects that use virtual machines (K8s nodes are exempt where the CNI requires it)
- **AWS**: EC2 SourceDestCheck=true
- **GCP**: canIpForward=false (Org Policy constraints/compute.vmCanIpForward)
- **Alibaba Cloud**: ECS does not forward by default; inside the host net.ipv4.ip_forward=0
- **Self-hosted**: sysctl net.ipv4.ip_forward=0
- **Verify**: gcloud compute instances list --format='table(name,canIpForward)'; aws ec2 describe-instances --query 'Reservations[].Instances[].[InstanceId,SourceDestCheck]'; sysctl net.ipv4.ip_forward
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.6; NIST SP 800-53 Rev.5 SC-7

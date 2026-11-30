# WAF and edge

Items `HEDGE-01`…`HEDGE-20`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HEDGE-01 Put a WAF with managed core rule sets in front of every public HTTP(S) entry point · default Must
- **Tags**: `public-web`, `api`
- **Do**: Attach a WAF to the CDN, load balancer or API gateway. Enable at least the core rules (OWASP class), known bad inputs, SQLi, and managed rule groups for your stack such as Linux/PHP. Move the default action and exceptions from count to block after testing.
- **Breaks**: Blocks many known exploits, scanners and injection payloads at the edge, which buys time to fix application bugs.
- **Applies when**: Projects that serve a public web app or API
- **AWS**: AWS WAF on CloudFront/ALB/API Gateway: AWSManagedRulesCommonRuleSet, AWSManagedRulesKnownBadInputsRuleSet, AWSManagedRulesSQLiRuleSet
- **GCP**: Cloud Armor security policy + preconfigured WAF rules (based on OWASP ModSecurity CRS)
- **Alibaba Cloud**: WAF 3.0 protection rules (core web protection)
- **Self-hosted**: Nginx/Envoy + ModSecurity/Coraza + OWASP CRS, or Cloudflare in front
- **Verify**: aws wafv2 list-web-acls --scope REGIONAL / --scope CLOUDFRONT --region us-east-1 and check associated resources; gcloud compute security-policies list; curl 'https://<host>/?q=<script>alert(1)</script>' must be blocked
- **Source**: AWS Well-Architected Security Pillar SEC05-BP03 Implement inspection-based protection; OWASP Core Rule Set (CRS) project; Alibaba Cloud Well-Architected Framework security pillar best practices

### HEDGE-02 Origins accept traffic only from the CDN, WAF or load balancer; block direct access · default Must
- **Tags**: `public-web`, `api`
- **Do**: The origin (ALB, instances, object storage) security group allows only the CDN/LB origin-facing ranges and checks a secret header injected by the CDN. Prefer CloudFront VPC origins or OAC so the origin is fully private.
- **Breaks**: Once attackers find the origin IP, they still cannot bypass the WAF, rate limits and DDoS protection to hit it directly.
- **Applies when**: Projects that use a CDN or WAF
- **AWS**: Origin SG references the managed prefix list com.amazonaws.global.cloudfront.origin-facing + custom header check; or CloudFront VPC origins; S3 uses Origin Access Control
- **GCP**: Backend firewall allows only Google Front End ranges 130.211.0.0/22 and 35.191.0.0/16; Cloud Run ingress=internal-and-cloud-load-balancing
- **Alibaba Cloud**: Origin security group allows only WAF back-to-origin IP ranges; WAF 3.0 cloud product integration (ALB/ECS)
- **Self-hosted**: Origin firewall allows only Cloudflare's published IP ranges, or use Cloudflare Tunnel / Authenticated Origin Pulls
- **Verify**: A direct curl -k https://<origin IP>/ -H 'Host: <domain>' must time out or return 403; aws ec2 describe-managed-prefix-lists --filters Name=prefix-list-name,Values=com.amazonaws.global.cloudfront.origin-facing
- **Source**: AWS CloudFront Developer Guide: Restrict access to Application Load Balancers; AWS whitepaper: AWS Best Practices for DDoS Resiliency; Google Cloud Load Balancing docs: firewall rules for Google Front End ranges

### HEDGE-03 Rate-limit at the edge by IP, session or API key, with tighter limits on login, signup, OTP and password reset · default Should
- **Tags**: `public-web`, `api`
- **Do**: Set a site-wide rate-based rule (for example a per-IP cap per 5 minutes) and lower thresholds for auth and expensive endpoints. Requests over the limit get 429 or a challenge.
- **Breaks**: Weakens credential stuffing, brute force, SMS bombing and resource exhaustion attacks.
- **Applies when**: Projects that serve a public web app or API
- **AWS**: AWS WAF rate-based rules (can aggregate by header/URI); API Gateway usage plans / throttling
- **GCP**: Cloud Armor rate limiting (throttle / rate_based_ban)
- **Alibaba Cloud**: WAF 3.0 CC protection / custom rule rate control; API Gateway throttling
- **Self-hosted**: Nginx limit_req / Envoy local rate limit
- **Verify**: for i in $(seq 1 300); do curl -s -o /dev/null -w '%{http_code}\n' https://<host>/login; done | sort | uniq -c must show 429/403; check the WAF rules for a RateBasedStatement
- **Source**: OWASP Denial of Service Cheat Sheet; OWASP API Security Top 10 2023 API4:2023 Unrestricted Resource Consumption; OWASP Authentication Cheat Sheet

### HEDGE-04 Enable bot management and credential stuffing protection on login and key business flows · default Should
- **Tags**: `public-web`, `api`
- **Do**: Turn on managed bot detection and account takeover protection (leaked credential checks) on login, signup and checkout endpoints. Challenge suspicious requests instead of letting them through.
- **Breaks**: Reduces automated credential stuffing, mass signups, scraping and order fraud.
- **Applies when**: Projects with user accounts or high-value business flows
- **AWS**: AWS WAF Bot Control、Account Takeover Prevention (ATP)、Account Creation Fraud Prevention (ACFP)
- **GCP**: reCAPTCHA Enterprise integrated with Cloud Armor; Cloud Armor bot management
- **Alibaba Cloud**: WAF 3.0 bot management
- **Self-hosted**: Cloudflare Bot Management / Turnstile, or hCaptcha
- **Verify**: Check that the Web ACL includes AWSManagedRulesBotControlRuleSet / AWSManagedRulesATPRuleSet; log in repeatedly with a headless browser script and confirm it gets challenged
- **Source**: OWASP Automated Threats to Web Applications; OWASP Credential Stuffing Prevention Cheat Sheet

### HEDGE-05 Edge TLS allows only TLS 1.2+ with forward-secret AEAD cipher suites · default Must
- **Tags**: `public-web`, `api`
- **Do**: Choose security policies on the CDN, load balancer and API gateway that disable TLS 1.0/1.1 and weak suites. Apply the same to internal load balancers.
- **Breaks**: Prevents downgrade attacks and decryption or tampering of traffic through weak crypto.
- **Applies when**: All public HTTPS services
- **AWS**: CloudFront security policy TLSv1.2_2021 or newer; ALB ELBSecurityPolicy-TLS13-1-2-2021-06; API Gateway TLS_1_2
- **GCP**: SSL policy profile MODERN or RESTRICTED, min-tls-version 1.2
- **Alibaba Cloud**: ALB/CLB TLS security policy tls_cipher_policy_1_2 or stricter; set the TLS version on the CDN
- **Self-hosted**: Nginx ssl_protocols TLSv1.2 TLSv1.3; follow the Mozilla SSL Configuration Generator intermediate profile
- **Verify**: nmap --script ssl-enum-ciphers -p 443 <host> or testssl.sh <host> must show no TLSv1.0/1.1; gcloud compute ssl-policies list; aws elbv2 describe-listeners --query 'Listeners[].SslPolicy'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 3.9; OWASP Transport Layer Security Cheat Sheet; NIST SP 800-52 Rev.2; NIST SP 800-53 Rev.5 SC-8(1)

### HEDGE-06 Redirect all HTTP to HTTPS with a 301 and send HSTS · default Must
- **Tags**: `public-web`
- **Do**: The edge redirects every HTTP request to HTTPS. Send Strict-Transport-Security: max-age>=31536000; includeSubDomains, and consider preload only after confirming every subdomain works over HTTPS.
- **Breaks**: Prevents SSL stripping on first visit or downgrade, and theft of cookies sent in cleartext.
- **Applies when**: All public web services
- **AWS**: CloudFront ViewerProtocolPolicy=redirect-to-https; ALB HTTP listener redirect; response headers policy sets HSTS
- **GCP**: External Application Load Balancer HTTP-to-HTTPS redirect; add HSTS via backend service customResponseHeaders
- **Alibaba Cloud**: Force HTTPS redirect on CDN/ALB; CDN HSTS setting
- **Self-hosted**: Nginx return 301 https://$host$request_uri; add_header Strict-Transport-Security ... always;
- **Verify**: curl -sI http://<host> must 301 to https; curl -sI https://<host> | grep -i strict-transport-security
- **Source**: OWASP HTTP Strict Transport Security Cheat Sheet; OWASP Transport Layer Security Cheat Sheet; CIS Google Cloud Platform Foundation Benchmark v3.0.0 4.10

### HEDGE-07 Inject security response headers at the edge and strip version-revealing headers · default Should
- **Tags**: `public-web`, `api`
- **Do**: Send X-Content-Type-Options: nosniff, Referrer-Policy, frame-ancestors/X-Frame-Options and Content-Security-Policy (content defined by the app) everywhere. Remove version headers such as Server and X-Powered-By.
- **Breaks**: Reduces clickjacking, MIME sniffing and targeted exploits based on version fingerprints.
- **Applies when**: Public web frontends and APIs
- **AWS**: CloudFront response headers policy (such as the managed SecurityHeadersPolicy, or a custom one)
- **GCP**: customResponseHeaders on backend services / backend buckets
- **Alibaba Cloud**: CDN custom HTTP response headers; rewrite on WAF/ALB
- **Self-hosted**: Nginx add_header ... always; server_tokens off; proxy_hide_header X-Powered-By;
- **Verify**: curl -sI https://<host> | grep -iE 'x-content-type-options|referrer-policy|content-security-policy|x-frame-options|server|x-powered-by'; or scan with securityheaders.com
- **Source**: OWASP HTTP Headers Cheat Sheet; OWASP Clickjacking Defense Cheat Sheet; OWASP Content Security Policy Cheat Sheet

### HEDGE-08 Issue and renew certificates through a managed service, keep private keys out of repos and images, and monitor expiry · default Should
- **Tags**: `public-web`, `api`
- **Do**: Manage public certificates in ACM, Google Certificate Manager or Alibaba Cloud Certificate Management Service and bind them to the LB/CDN. For self-signed or imported certificates, alert 30 days before expiry and delete expired certificates promptly. Store private keys only in the certificate service or a key management system.
- **Breaks**: Avoids outages from expired certificates and man-in-the-middle impersonation after a private key leaks.
- **Applies when**: All HTTPS services
- **AWS**: AWS Certificate Manager (auto-renewal); delete expired server certificates in IAM (Security Hub IAM.26)
- **GCP**: Certificate Manager / Google-managed SSL certificates
- **Alibaba Cloud**: Certificate Management Service (formerly SSL Certificates) hosting and automatic deployment
- **Self-hosted**: certbot / acme.sh auto-renewal + expiry monitoring (such as blackbox_exporter probe_ssl_earliest_cert_expiry)
- **Verify**: grep -rnE 'BEGIN (RSA |EC )?PRIVATE KEY' in the repo; aws acm list-certificates --certificate-statuses EXPIRED; aws iam list-server-certificates; echo | openssl s_client -connect <host>:443 2>/dev/null | openssl x509 -noout -enddate
- **Source**: CIS AWS Foundations Benchmark v5.0.0 1.18; AWS Well-Architected Security Pillar SEC09-BP01 Implement secure key and certificate management; NIST SP 800-53 Rev.5 SC-17

### HEDGE-09 Verify identity (JWT/OAuth2/IAM) at the API gateway and reject unauthenticated requests before the backend · default Should
- **Tags**: `api`
- **Do**: Configure an authorizer on the gateway for public APIs (JWT signature and iss/aud/exp checks, or IAM signing). Mark only truly public endpoints as anonymous, explicitly. The backend still enforces fine-grained authorization.
- **Breaks**: Unauthenticated traffic is stopped at the edge, which shrinks the backend attack surface and the risk of endpoints that forgot auth.
- **Applies when**: Projects that use an API gateway or expose a public API
- **AWS**: API Gateway JWT authorizer / Cognito authorizer / Lambda authorizer / IAM auth
- **GCP**: API Gateway / Apigee JWT validation; Cloud Endpoints
- **Alibaba Cloud**: API Gateway authentication methods (Alibaba Cloud APP / JWT plugin)
- **Self-hosted**: Kong/Envoy jwt_authn filter
- **Verify**: curl every non-public route without a token and expect 401; aws apigatewayv2 get-routes --api-id <id> --query 'Items[].[RouteKey,AuthorizationType]' must show no unexpected NONE
- **Source**: OWASP REST Security Cheat Sheet; OWASP API Security Top 10 2023 API2:2023 Broken Authentication; OWASP JSON Web Token Cheat Sheet

### HEDGE-10 Close default entry points that bypass edge protection (default domains, direct endpoints) · default Should
- **Tags**: `api`, `public-web`, `cloud`
- **Do**: For services behind a WAF/CDN, disable or restrict the platform's built-in default addresses. This covers the API Gateway default execute-api endpoint, the Cloud Run default run.app URL (allow only LB traffic), and public Function Compute/Cloud Functions triggers.
- **Breaks**: Stops attackers from using the platform default domain to bypass the WAF, rate limits and auth set on the custom domain.
- **Applies when**: Projects that use API Gateway, serverless or PaaS
- **AWS**: API Gateway disableExecuteApiEndpoint=true (when using a custom domain); Lambda Function URL AuthType=AWS_IAM, or do not create one
- **GCP**: Cloud Run ingress=internal-and-cloud-load-balancing；Cloud Functions ingress settings
- **Alibaba Cloud**: Function Compute HTTP triggers require auth or are internal-only; API Gateway binds only a dedicated domain
- **Self-hosted**: The reverse proxy rejects unknown Host headers (default_server return 444)
- **Verify**: curl https://<api-id>.execute-api.<region>.amazonaws.com/ must return 403; gcloud run services describe <svc> --format='value(metadata.annotations.run.googleapis.com/ingress)'
- **Source**: AWS API Gateway Developer Guide: Disabling the default endpoint for REST APIs; Google Cloud Run docs: Restrict network ingress

### HEDGE-11 Enable WAF and CDN access logs and wire them to alerts · default Should
- **Tags**: `public-web`, `api`
- **Do**: Deliver full or sampled WAF logs to central logging. Alert on spikes in blocks, many 4xx responses from one source, and hits on admin paths. Turn on LB access logs as well.
- **Breaks**: Surfaces ongoing scans, exploit attempts and rules that let traffic through by mistake, and supports incident investigation.
- **Applies when**: Projects that use a WAF, CDN or LB
- **AWS**: AWS WAF logging -> CloudWatch Logs/S3/Firehose; ALB access logs; CloudFront standard logs
- **GCP**: Cloud Armor request logs (enabled with LB logging)
- **Alibaba Cloud**: WAF Log Service (CIS compliance package rule "WAF instance has logging enabled"); SLB/ALB access logs
- **Self-hosted**: Ship Nginx/ModSecurity audit logs to ELK/Loki
- **Verify**: aws wafv2 get-logging-configuration --resource-arn <acl-arn>; gcloud compute backend-services describe <bs> --global --format='value(logConfig.enable)'
- **Source**: CIS Google Cloud Platform Foundation Benchmark v3.0.0 2.16; Alibaba Cloud Cloud Config CIS compliance package (WAF instance has logging enabled); NIST SP 800-53 Rev.5 AU-12

### HEDGE-12 Restrict admin panels and internal API paths at the edge by source or identity; keep them off the public internet · default Should
- **Tags**: `public-web`, `api`
- **Do**: At the WAF/LB, allow paths such as /admin, /actuator, /metrics, /swagger and GraphQL introspection only from VPN/IAP/office sources, or move them to a separate internal domain.
- **Breaks**: Prevents direct internet exploitation of admin interfaces and debug endpoints (such as Spring Actuator leaks or unauthenticated admin panels).
- **Applies when**: Apps with an admin panel or debug endpoints
- **AWS**: AWS WAF rule with URI match + IP set allowlist; ALB listener rule forwards by path to an internal target
- **GCP**: Cloud Armor rule request.path.matches('/admin') && !inIpRange(...); or IAP
- **Alibaba Cloud**: WAF 3.0 custom rules/access control by path + IP
- **Self-hosted**: Nginx location /admin { allow <vpn-cidr>; deny all; }
- **Verify**: From outside, curl -s -o /dev/null -w '%{http_code}' https://<host>/actuator/env , /admin , /swagger-ui.html must return 403/404
- **Source**: OWASP REST Security Cheat Sheet; OWASP Web Security Testing Guide WSTG-CONF-05 (Enumerate Infrastructure and Application Admin Interfaces)

### HEDGE-13 Remove dangling DNS records to prevent subdomain takeover; enable registrar lock and MFA · default Should
- **Tags**: `public-web`
- **Do**: List all CNAME/ALIAS records regularly and delete those pointing at released S3 buckets, CloudFront distributions, cloud storage or PaaS apps. Enable the registrar lock (clientTransferProhibited) on domains and MFA on the registrar account.
- **Breaks**: Stops attackers from claiming dangling resources to take over subdomains for phishing, cookie theft or certificate issuance.
- **Applies when**: Projects that own a domain
- **AWS**: Audit Route 53 hosted zones; Route 53 Domains transfer lock
- **GCP**: Audit Cloud DNS records
- **Alibaba Cloud**: Audit Alibaba Cloud DNS records; domain registration "transfer prohibited" and "update prohibited" locks
- **Self-hosted**: Scan with tools such as dnsReaper/subjack
- **Verify**: Export all DNS records; for each CNAME run dig +short and curl, and look for NoSuchBucket or platform default 404 pages; whois <domain> | grep -i status
- **Source**: OWASP Web Security Testing Guide WSTG-CONF-10 (Test for Subdomain Takeover)

### HEDGE-14 Enable adaptive L7 DDoS protection for critical services · default Should
- **Tags**: `public-web`, `api`
- **Do**: Turn on application-layer DDoS detection and mitigation on the CDN/LB (rules generated automatically from a baseline). Set up response contacts and a runbook.
- **Breaks**: Reduces outages from application-layer DDoS such as HTTP floods.
- **Applies when**: Public services where availability matters
- **AWS**: AWS Shield Advanced automatic application layer DDoS mitigation (with WAF)
- **GCP**: Cloud Armor Adaptive Protection
- **Alibaba Cloud**: WAF 3.0 CC protection / Anti-DDoS Pro layer 7 protection
- **Self-hosted**: Put a CDN with L7 DDoS protection, such as Cloudflare, in front
- **Verify**: aws shield describe-protection --resource-arn <arn>; gcloud compute security-policies describe <p> --format='value(adaptiveProtectionConfig)'
- **Source**: AWS whitepaper: AWS Best Practices for DDoS Resiliency; OWASP Denial of Service Cheat Sheet; NIST SP 800-53 Rev.5 SC-5

### HEDGE-15 Do not expose object storage directly; serve static assets through a CDN with origin access control · default Should
- **Tags**: `object-storage`
- **Do**: Enable account-level public access blocking on buckets. Static sites read from the bucket through the CDN's origin identity (OAC / signed origin requests). Private files that need temporary download use short-lived signed URLs.
- **Breaks**: Prevents bucket listing, whole-bucket exposure and bandwidth abuse, and lets WAF and rate limits apply to static assets too.
- **Applies when**: Projects that host static assets or file downloads in object storage
- **AWS**: S3 Block Public Access (account level) + CloudFront Origin Access Control
- **GCP**: Public access prevention + Uniform bucket-level access; signed URLs on Cloud CDN backend buckets
- **Alibaba Cloud**: OSS Block Public Access; CDN pulls from a private bucket (origin authentication)
- **Verify**: aws s3control get-public-access-block --account-id <id>; gcloud storage buckets describe gs://<b> --format='value(iam_configuration.public_access_prevention)'; an anonymous curl to the bucket URL must return 403
- **Source**: CIS AWS Foundations Benchmark v5.0.0 2.1.4; CIS Google Cloud Platform Foundation Benchmark v3.0.0 5.1; CIS Google Cloud Platform Foundation Benchmark v3.0.0 5.2; Alibaba Cloud Cloud Config CIS compliance package (OSS disallows public read)

### HEDGE-16 Manage WAF rules and edge config in IaC; run changes in count mode before block · default Nice
- **Tags**: `public-web`, `api`
- **Do**: Manage Web ACLs, Cloud Armor policies and CDN behaviors in Terraform. Run new rules in count/preview mode and watch the logs, then switch to block once false positives are resolved.
- **Breaks**: Prevents manual rule edits from switching protection off by accident or leaving it in log-only mode for good.
- **Applies when**: Projects that use a WAF
- **AWS**: override_action / action count in aws_wafv2_web_acl
- **GCP**: Cloud Armor rule preview=true
- **Alibaba Cloud**: WAF 3.0 rule observation mode
- **Self-hosted**: ModSecurity SecRuleEngine DetectionOnly -> On
- **Verify**: grep -rn 'count {}\|preview\s*=\s*true\|DetectionOnly' in IaC and confirm no key rule is stuck in observation mode
- **Source**: AWS Well-Architected Security Pillar SEC05-BP04 Automate network protection

### HEDGE-17 Limit request body size (after decompression), header size and connection timeouts · default Nice
- **Tags**: `public-web`, `api`
- **Do**: Set sensible limits at the edge for maximum body size (for example 1MB for non-upload endpoints), header size and idle/read timeouts. Relax limits only for file upload endpoints, and rate-limit those. When the app accepts `Content-Encoding: gzip/deflate/br` request bodies, enforce the limit on the **decompressed** size while streaming (a few KB of gzip can expand to gigabytes), or reject compressed request bodies on endpoints that do not need them. An edge limit on the compressed size does not stop this.
- **Breaks**: Mitigates slow attacks (Slowloris), resource exhaustion from oversized requests, and some parser exploits.
- **Applies when**: Public web apps and APIs
- **AWS**: AWS WAF SizeConstraintStatement / body inspection limit; ALB idle timeout
- **GCP**: Cloud Armor rules based on request size; backend service timeoutSec
- **Alibaba Cloud**: WAF 3.0 custom rule length limits; ALB connection timeout
- **Self-hosted**: Nginx client_max_body_size、client_header_timeout、client_body_timeout
- **Verify**: curl -X POST --data-binary @10MB.bin https://<host>/api/x must return 413/403; send a small gzip body that expands past the limit with `Content-Encoding: gzip` and expect 413, not a crash or a long stall; grep -rn 'client_max_body_size\|inflate\|decompress\|bodyLimit' in config and server code
- **Source**: OWASP Denial of Service Cheat Sheet; OWASP API Security Top 10 2023 API4:2023 Unrestricted Resource Consumption

### HEDGE-18 Enable IP reputation and anonymous proxy managed rules; geo-block where the business allows · default Nice
- **Tags**: `public-web`, `api`
- **Do**: Enable managed malicious IP reputation lists. For services that serve only certain regions, restrict by country/region or challenge high-risk regions. Admin entry points can block anonymous proxies and Tor.
- **Breaks**: Reduces scanning and attack traffic from known malicious sources, botnets and anonymous proxies.
- **Applies when**: Public web apps and APIs
- **AWS**: AWSManagedRulesAmazonIpReputationList、AWSManagedRulesAnonymousIpList；GeoMatchStatement
- **GCP**: Cloud Armor threat intelligence (Enterprise); origin.region_code rules
- **Alibaba Cloud**: WAF 3.0 IP blocklist / region blocking
- **Self-hosted**: Nginx geoip2 module + blocklist
- **Verify**: aws wafv2 get-web-acl and review the rule groups; gcloud compute security-policies rules list --security-policy <p>
- **Source**: OWASP Automated Threats to Web Applications

### HEDGE-19 Set CAA records on public DNS and monitor Certificate Transparency logs · default Nice
- **Tags**: `public-web`
- **Do**: Set CAA on your domains to allow only the CAs you actually use. Subscribe to CT log monitoring and act quickly on unexpected certificate issuance.
- **Breaks**: Reduces the chance of another CA mis-issuing a certificate, or an attacker getting one through a domain validation flaw for man-in-the-middle use.
- **Applies when**: Projects that own a domain
- **AWS**: Route 53 CAA records (include amazon.com so ACM can issue)
- **GCP**: Cloud DNS CAA records (include pki.goog)
- **Alibaba Cloud**: Alibaba Cloud DNS CAA records
- **Self-hosted**: Configure CAA at your DNS provider; use crt.sh or a CT monitoring service
- **Verify**: dig CAA <domain> +short; query %.<domain> on crt.sh and check the certificate list
- **Source**: RFC 8659 DNS Certification Authority Authorization (CAA) Resource Record; OWASP Transport Layer Security Cheat Sheet

### HEDGE-20 Require mTLS client certificates at the edge for partner and machine-to-machine APIs · default Nice
- **Tags**: `api`
- **Do**: For APIs called by fixed clients (B2B, IoT, callbacks), enable mutual TLS on the API gateway or load balancer. Accept only client certificates issued by your internal CA, and support revocation.
- **Breaks**: Even if an API key leaks, an attacker without a client certificate cannot connect.
- **Applies when**: APIs called by fixed partners or devices
- **AWS**: API Gateway mutual TLS (truststore in S3); ALB mTLS verify mode
- **GCP**: External Application Load Balancer mTLS (Certificate Manager TrustConfig + ServerTlsPolicy)
- **Alibaba Cloud**: ALB mutual authentication / API Gateway mutual TLS
- **Self-hosted**: Nginx ssl_verify_client on; ssl_client_certificate ca.pem;
- **Verify**: curl https://<api>/ without a client certificate must fail the TLS handshake or return 403; aws apigateway get-domain-name --domain-name <d> --query mutualTlsAuthentication
- **Source**: OWASP Transport Layer Security Cheat Sheet; NIST SP 800-53 Rev.5 IA-3

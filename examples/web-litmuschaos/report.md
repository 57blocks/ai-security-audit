# Security Audit Report — LitmusChaos ChaosCenter (scoped: authentication, graphql-server auth/gitops/grpc/utils, manifests)

**Prepared by** 57Blocks · **For**  · **Date**  · **Commit** `c82f7ac9e015`

## 1. Summary

Scan level: full. The whole scope was read line by line.

We audited the ChaosCenter authentication service and the graphql-server's authentication, GitOps, gRPC and utility code, plus the three shipped Kubernetes manifests. 4 Critical and 5 High findings are published here, most of them proven with runnable tests against the real service code. The risk concentrates in two places: the shipped deployment manifests (a publicly known JWT signing secret and default admin credentials let anyone become admin on a default install) and broken per-request authorization on the auth REST API (any logged-in user can mint or read admin credentials and lock project owners out). Three of the published High findings (Dex account linking, the unauthenticated gRPC exposure and the over-broad cluster RBAC) are traced in code and rated 'likely' pending the environment facts listed under verification. Further findings from this run are withheld from this published copy while they are coordinated with the maintainers: 5 High and 7 Medium.

| Severity | Found | Fixed | Acknowledged | Open | Of which unverified |
|---|---|---|---|---|---|
| Critical (P0) | 4 | 0 | 0 | 4 | 0 |
| High (P1) | 5 | 0 | 0 | 5 | 0 |
| Medium (P2) | 12 | 0 | 0 | 12 | 0 |
| Low (P3) | 18 | 0 | 0 | 18 | 0 |

Fix first:

- **SEC-001** Static JWT signing secret shipped in all deployment manifests lets anyone forge an admin session (Critical · Verified by test)
- **SEC-002** Default admin username/password shipped in manifests; later password changes are silently ignored (Critical · Verified by test)
- **SEC-003** Any authenticated user can mint an API token (incl. admin) for any account via create_token (Critical · Verified by test)
- **SEC-004** Any authenticated user can read any user's plaintext API tokens via GET /token/:uid (Critical · Verified by test)
- **SEC-006** Project members can evict or lock out the Owner and other members (accept/decline/leave act on a body-supplied userID) (High · Verified by test)
- **SEC-010** Dex OAuth login maps the IdP email to an existing local username, ignoring email_verified (account takeover) (High · Traced in code)
- **SEC-011** A JWT without a uid claim crashes the auth gRPC server (token type confusion → DoS) (High · Verified by test)
- **SEC-012** Unauthenticated auth gRPC service is network-exposed (NodePort, no NetworkPolicy) (High · Traced in code)
- **SEC-013** Over-privileged cluster RBAC with an automounted token on the internet-facing graphql server (High · Traced in code)

## 2. Scope and limitations

- Paths in scope: `chaoscenter/authentication`, `chaoscenter/graphql/server/server.go`, `chaoscenter/graphql/server/go.mod`, `chaoscenter/graphql/server/pkg/gitops`, `chaoscenter/graphql/server/pkg/authorization`, `chaoscenter/graphql/server/pkg/grpc`, `chaoscenter/graphql/server/utils`, `chaoscenter/manifests/litmus-cluster-scope.yaml`, `chaoscenter/manifests/litmus-namespaced-scope.yaml`, `chaoscenter/manifests/litmus-without-resources.yaml`
- Commit: `c82f7ac9e0154a92b74b5aabd6e5867ba87feada`
- Out of scope: everything else in the repository (chaoscenter/web, graphql/server/graph, other graphql/server/pkg packages, subscriber, event-tracker, dex-server, upgrade-agents, mkdocs, other manifests)
- Audited: chaoscenter/authentication (all), graphql/server/{server.go, go.mod, pkg/gitops, pkg/authorization, pkg/grpc, utils}, and manifests/litmus-{cluster-scope,namespaced-scope,without-resources}.yaml.
- Not audited (used only to follow calls): the graphql resolvers (graph/), other graphql/server/pkg packages, the web frontend, subscriber, event-tracker, dex-server and upgrade-agents.
- Scan level: full. The whole scope was read line by line.
- Coverage: 63 of 63 files read in full (100.0% of in-scope lines); 49 of 49 entry points reviewed; one review shard; 0 files not read in full.
- Methodology: automated analysis (gitleaks, osv-scanner, govulncheck, semgrep, deps_manifest, suppressions, trivy) + AI-assisted multi-perspective manual review + adversarial verification of every Critical/High finding.
- The audit's working records (coverage, review tables, dismissed candidates) are not published with this example.

### Limitations

- Tools that did not run successfully: trivy.
- One safety-system stop occurred in the main agent while authoring the PoC test file; the write had already completed, the tests were run and passed, so no finding or verification was lost. At least 1 stop seen; the model may have changed after this stop (the session continued on a different model build). No sub-agent reported a safety stop.
- Several findings depend on facts outside the repository that the operator must confirm: whether the runtime image contains a git binary (affects the go-git argument-injection path in the dependency finding), the actual network exposure of the auth gRPC port and MongoDB (NodePort/NetworkPolicy), whether a service mesh/mTLS fronts the plaintext hops, and whether the external MongoDB release uses the shipped default credentials.
- The most serious GitOps and gRPC impacts partly land in out-of-scope packages (pkg/chaos_infrastructure install bundle, the graphql resolvers, pkg/chaoshub icon/file handlers). The in-scope root causes are reported; the full cross-package impact and the unauthenticated-resolver exposure should be confirmed when those packages are in scope.
- Two review sub-agents noted that a grep over a manifest printed secret values into their own working transcript (not into any report); the raw secret values are not reproduced in findings.json or the reports.

## 3. System overview and trust model

ChaosCenter is the LitmusChaos control plane. The authentication service (gin REST on :3000, gRPC on :3030, MongoDB 'auth' db) issues HS512 JWTs and long-lived API tokens and seeds an admin from environment variables. The graphql-server shares the same JWT signing secret, authorizes project-scoped operations by calling the auth gRPC ValidateRequest, and runs a GitOps feature that clones user-supplied git repositories and writes experiment YAML into them. Roles are a global admin/user plus per-project Owner/Editor/Viewer. External dependencies: MongoDB, Dex (optional OIDC), user-supplied git remotes, and the Kubernetes API (via a broad ServiceAccount). Any logged-in user is the Owner of an auto-created personal project.

## 4. Critical and High findings

### SEC-001 — Static JWT signing secret shipped in all deployment manifests lets anyone forge an admin session

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Deployment configuration / secrets | `chaoscenter/manifests/litmus-cluster-scope.yaml:433` |

#### Description

The `litmus-portal-admin-secret` Secret in every manifest variant sets JWT_SECRET to a fixed, publicly known value (masked form `…[redacted 17 chars, sha256 c2fbb07b]`). The same key signs user session JWTs, API tokens and the infra JWTs the graphql server trusts (pkg/authorization/user_jwt.go:19, pkg/services/session_service.go:61).

The Config struct in api/main.go:31 marks JwtSecret `required:"true"` but never checks length or that it differs from the shipped default, so a default deployment runs on the public key. The invariant 'only an admin can obtain an admin-role credential' is broken.

#### Other locations

- `chaoscenter/manifests/litmus-namespaced-scope.yaml:409`
- `chaoscenter/manifests/litmus-without-resources.yaml:433`
- `chaoscenter/authentication/api/main.go:31`

#### Impact

Complete authentication bypass and admin takeover of the control plane on any default install, and the ability to run chaos experiments against every registered cluster.

#### Exploit scenario

precondition: deployment applied with the shipped Secret (default). The attacker signs an HS512 token {uid: any, role: "admin", username: any, exp: future} with the public JWT_SECRET → sends it as `Bearer` to auth REST admin routes (POST /create_user, /reset/password, /update/state) and to graphql /query (ValidateRole passes as any project Owner) → full admin and cross-project control. No account needed.

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_ForgedAdminJWTWithShippedSecret — a token forged with the manifest secret is accepted on admin-only /users and /create_user (200). Ran against a local MongoDB; PASS.

#### Recommendation

Do not ship a usable JWT_SECRET. Generate it per install (Helm `randAlphaNum`, a Kubernetes Secret created at install time, or fail fast). At startup reject a secret that is empty, shorter than ~32 bytes, or equal to the known default. Rotate the key on every existing deployment.

```diff
// api/main.go init(), after envconfig.Process
if len(c.JwtSecret) < 32 || c.JwtSecret == "litmus-portal@123" /*known default*/ {
    log.Fatal("JWT_SECRET missing, too short, or set to the shipped default; refusing to start")
}
// manifests: replace the hardcoded JWT_SECRET value with a per-install generated secret
- JWT_SECRET: "<shipped default>"
+ JWT_SECRET: "{{ required \"set a unique JWT secret\" .Values.jwtSecret }}"
```

#### Why this severity

P0 per the severity.md P0 definition (authentication bypass / leaked production secret): all three shipped manifests embed the same well-known JWT_SECRET, and api/main.go only checks the var is set, never its value, so any anonymous client forges an admin-role HS512 JWT accepted by the auth service and the graphql server (same secret). Confirmed by PoC.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H`

**Resolution** — Open.

### SEC-002 — Default admin username/password shipped in manifests; later password changes are silently ignored

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Default credentials | `chaoscenter/manifests/litmus-cluster-scope.yaml:767` |

#### Description

ADMIN_USERNAME and ADMIN_PASSWORD are plaintext literals in the auth Deployment env, set to the upstream defaults. validatedAdminSetup (api/main.go:121-149) seeds the admin only if it does not already exist; CreateUser returns ErrUserExists and the code logs 'Admin already exists... not creating a new admin'.

So if an operator later edits ADMIN_PASSWORD to rotate it, the stored bcrypt hash is never updated and the original default password keeps working.

#### Other locations

- `chaoscenter/manifests/litmus-namespaced-scope.yaml:729`
- `chaoscenter/manifests/litmus-without-resources.yaml:749`
- `chaoscenter/authentication/api/main.go:121`

#### Impact

Anonymous admin takeover on default installs; password rotation via the documented env var does not actually change the credential.

#### Exploit scenario

precondition: default deployment. Attacker (anonymous) → POST /login {username: default-admin, password: default-password} → admin-role JWT. Even after an operator changes the env var, the old password still logs in because seeding never updates an existing admin.

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_DefaultAdminCredentials — manifest ADMIN_USERNAME/ADMIN_PASSWORD log in and return an admin-role JWT. PASS.

#### Recommendation

Remove default credentials from the manifests. Require the operator to supply them, force a password change on first login, and make seeding update the stored hash when the configured admin password differs (or document that rotation must go through /reset/password, not the env var).

```diff
// api/main.go validatedAdminSetup: when the admin exists, reconcile the password
if err == utils.ErrUserExists {
    _ = service.UpdateAdminPasswordIfChanged(utils.AdminName, utils.AdminPassword) // compare bcrypt, update if different
}
```

#### Why this severity

P0 per severity.md (default credentials / seeded admin reachable anonymously). All three manifests set ADMIN_USERNAME/ADMIN_PASSWORD to well-known defaults inline in the Deployment, and nothing forces a change; a default install accepts admin login from anyone who knows the public value. Confirmed by PoC.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H`

**Resolution** — Open.

### SEC-003 — Any authenticated user can mint an API token (incl. admin) for any account via create_token

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Access control | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:552` |

#### Description

CreateApiToken reads the target `user_id` from the request body (ApiTokenInput.UserID) and mints a JWT whose `role` claim is copied from that user (session_service.go:88-91). There is no check that the body user_id equals the caller. Any logged-in user can therefore mint a long-lived bearer token for the admin or any other user.

The invariants 'every API token belongs to the user it authenticates' and 'only an admin can obtain an admin credential' are broken.

#### Other locations

- `chaoscenter/authentication/api/handlers/rest/user_handlers.go:563`
- `chaoscenter/authentication/pkg/services/session_service.go:84`

#### Impact

Privilege escalation to admin for any ordinary user; permanent admin credential.

#### Exploit scenario

precondition: any logged-in user (self-provisioned via Dex, or any account). Attacker learns the admin uid (SEC-015/SEC-017/SEC-018 all leak it to any user) → POST /create_token {user_id: &lt;admin uid&gt;, name: x, days_until_expiration: 36500} → receives an admin-role API token → uses it on admin-only routes (/users, /create_user, /reset/password).

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_CreateTokenForOtherUser — a regular user minted an admin-role token (uid=admin, exp 36500d) and used it on admin-only /users (200). PASS.

#### Recommendation

Ignore any user_id in the body; mint the token only for the authenticated caller (uid from the JWT). If admins must mint tokens for others, gate that on an explicit admin check.

```diff
-		user, err := service.GetUser(apiTokenRequest.UserID)
+		callerUID := c.MustGet("uid").(string)
+		user, err := service.GetUser(callerUID)
```

#### Why this severity

P0 per the IDOR/severity.md P0 clause: any newly registered user with no granted permissions can obtain this application's session credentials for another account — here a signed admin-role API token — i.e. privilege escalation to admin reachable by any ordinary user. Confirmed by PoC.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H`

**Resolution** — Open.

### SEC-004 — Any authenticated user can read any user's plaintext API tokens via GET /token/:uid

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| Critical (P0) | Verified by test | Open | Data exposure | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:594` |

#### Description

GetApiTokens takes the uid from the path and calls GetApiTokensByUserID with no check that it is the caller or that the caller is admin. API tokens are stored verbatim (plaintext JWT) in the api-token collection and returned in the response. Any logged-in user can read every other user's live API tokens, including the admin's.

#### Other locations

- `chaoscenter/authentication/pkg/session/api_token_repository.go:25`

#### Impact

Any user can harvest other users' (incl. admin) live session credentials; full account/admin takeover.

#### Exploit scenario

precondition: any logged-in user. Attacker enumerates uids (SEC-015/SEC-017/SEC-018) → GET /token/&lt;admin uid&gt; → receives the admin's valid bearer tokens → acts as admin.

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_ListOtherUsersTokens — a regular user read the admin's plaintext API token via GET /token/&lt;adminUid&gt; (200). PASS.

#### Recommendation

Restrict GET /token/:uid to the owner (uid from the JWT) or an admin. Consider storing only a hash/prefix of API tokens so the raw value cannot be re-read.

```diff
+		if c.MustGet("uid").(string) != uid && entities.Role(c.MustGet("role").(string)) != entities.RoleAdmin {
+			c.AbortWithStatusJSON(utils.ErrorStatusCodes[utils.ErrUnauthorized], presenter.CreateErrorResponse(utils.ErrUnauthorized)); return
+		}
```

#### Why this severity

P0 per the IDOR P0 clause: any ordinary user can bulk-obtain this application's session credentials (the admin's live bearer API tokens) for any uid, with no ownership check, and the tokens are stored and returned in plaintext. Confirmed by PoC.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:H/VI:H/VA:N/SC:H/SI:H/SA:N`

**Resolution** — Open.

### SEC-006 — Project members can evict or lock out the Owner and other members (accept/decline/leave act on a body-supplied userID)

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Access control | `chaoscenter/authentication/api/handlers/rest/project_handler.go:487` |

#### Description

AcceptInvitation, DeclineInvitation and LeaveProject run RbacValidator on the caller (that the caller is a pending/accepted member) and then call UpdateInvite(member.ProjectID, member.UserID,...) where member.UserID comes from the request body, with no check that it equals the caller. UpdateInvite (repository.go:222) has no current-state or target condition in its filter.

So a Viewer can set the Owner to Exited, a pending invitee can set the Owner to Declined, and a pending invitee can force any user to Accepted. RbacValidator requires an Accepted invitation, so an evicted Owner loses all access and, because invite/remove are Owner-gated, nobody can restore them — the project is orphaned. the relevant invariantare broken.

#### Other locations

- `chaoscenter/authentication/api/handlers/rest/project_handler.go:535`
- `chaoscenter/authentication/api/handlers/rest/project_handler.go:583`
- `chaoscenter/authentication/pkg/project/repository.go:222`

#### Impact

Any project member can lock the Owner (and other members) out of a project permanently and orphan it; force unwanted membership changes.

#### Exploit scenario

precondition: any user who is a Viewer/Editor of, or has a pending invite to, a target project. POST /leave_project {projectID, userID: &lt;Owner uid&gt;} (as a Viewer) → Owner set to Exited and denied on get_project and all management; or POST /decline_invitation {userID: &lt;Owner uid&gt;} (as a pending invitee) → Owner Declined; or POST /accept_invitation {userID: &lt;other user&gt;} → force membership.

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_ViewerEvictsOwner, TestPoC_InviteeDeclinesForOwner, TestPoC_InviteeAcceptsForOther — all PASS.

#### Recommendation

Accept/decline/leave must act on the caller's own membership only: use the uid from the JWT as the target, not member.UserID. UpdateInvite should also filter on the member's current state (e.g. only Pending → Accepted/Declined, only Accepted → Exited) and confirm the member exists.

```diff
-		err = service.UpdateInvite(member.ProjectID, member.UserID, entities.ExitedProject, nil)
+		err = service.UpdateInvite(member.ProjectID, c.MustGet("uid").(string), entities.ExitedProject, nil)
// and similarly in AcceptInvitation / DeclineInvitation; add a current-state filter to UpdateInvite
```

#### Why this severity

default P1 (who may modify membership).

**Kept at P1:** a destructive cross-user state change that any Viewer/Editor/pending-invitee can perform against the Owner and other members, orphaning the project. Confirmed by PoC.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:N/VI:H/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-010 — Dex OAuth login maps the IdP email to an existing local username, ignoring email_verified (account takeover)

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Traced in code | Open | Authentication | `chaoscenter/authentication/api/handlers/rest/dex_auth_handler.go:124` |

#### Description

DexCallback sets the username to the raw `email` claim and calls CreateSocialUser; on a duplicate-key error LoginUser returns the existing local account with that username, whatever its role. The `email_verified` claim is parsed but never checked, and (iss, sub) are ignored, so no identity is bound.

An IdP (or connector) that lets the attacker assert an unverified email equal to an existing local username yields a session for that account, including admin if ADMIN_USERNAME is an email.

#### Other locations

- `chaoscenter/authentication/pkg/user/repository.go:47`

#### Impact

Account takeover of existing local accounts (incl. admin) when Dex is enabled.

#### Exploit scenario

precondition: DEX_ENABLED, and an IdP/connector where the attacker controls an unverified email. Attacker sets their IdP email to a victim's local username (e.g. an admin-created `bob@corp.com`, or the admin if its username is an email) → /dex/callback → JWT for the victim's account.

#### Proof

code-trace: dex_auth_handler.go:124-135 + user/repository.go:47-56; email_verified never read. Not run (needs a Dex IdP).

#### Recommendation

Reject logins where email_verified is false. Bind the external identity by (issuer, subject), not by email-as-username; link to a local account only through an explicit, verified flow. Never silently merge an SSO identity into an existing password account.

#### Why this severity

default P1 (account takeover via SSO linking); 'P0 when accounts can be taken over' is tempered to P1 here because it requires DEX_ENABLED (an optional feature) and an IdP connector that releases an attacker-controlled, unverified email. Enabling SSO is normal product usage, not a config downgrade, so P1 stands. Not PoC'd (needs a Dex IdP); confidence likely from code trace.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:N/UI:N/VC:H/VI:H/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-011 — A JWT without a uid claim crashes the auth gRPC server (token type confusion → DoS)

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Verified by test | Open | Denial of service | `chaoscenter/authentication/api/handlers/grpc/grpc_handler.go:23` |

#### Description

ValidateRequest validates the token then does `uid := claims["uid"].(string)` with no comma-ok. Any valid HMAC token lacking a string uid panics. The graphql InfraCreateJWT (HS256, claim chaos_infra_id, no uid, same JWT_SECRET) is such a token. grpc.NewServer in main.go is created with no recovery interceptor, so the panic terminates the auth process.

Separately, GetProjectById dereferences \*authUsers before checking the error (grpc_handler.go:50), panicking on any FindUsersByUID error or an empty-member project — the same crash.

#### Other locations

- `chaoscenter/authentication/api/handlers/grpc/grpc_handler.go:50`
- `chaoscenter/authentication/api/main.go:190`

#### Impact

Repeatable crash/DoS of the authentication service for the whole control plane.

#### Exploit scenario

precondition: an actor with any JWT_SECRET-signed token lacking a uid — e.g. an Editor who reads the infra manifest token (graphql GetManifest), or any in-cluster client of the unauthenticated gRPC port (SEC-012). Send it as the Jwt in a ValidateRequest (reached by every graphql op that calls ValidateRole) → panic → auth process exits → all logins/authorization down until restart; repeatable.

#### Proof

security-audit/poc/auth_sec_poc_test.go.txt :: TestPoC_GrpcValidateRequestPanicsOnTokenWithoutUID — ValidateRequest panics on a valid JWT without uid. PASS (panic recovered in the test; production gRPC has no recovery).

#### Recommendation

Use comma-ok assertions on all claims and return an error on missing/invalid claims; bind token type/audience so an infra JWT is not accepted as a user token. Register the gRPC server with a recovery interceptor (e.g. grpc_recovery) so a handler panic does not kill the process.

```diff
-	uid := claims["uid"].(string)
+	uid, ok := claims["uid"].(string)
+	if !ok { return &protos.ValidationResponse{Error: "invalid token", IsValid: false}, errors.New("invalid token") }
// main.go: grpc.NewServer(grpc.ChainUnaryInterceptor(grpc_recovery.UnaryServerInterceptor()))
```

#### Why this severity

'P1 when one request takes down the whole service'. The auth service accepts any HMAC token signed with JWT_SECRET; ValidateRequest does an unchecked `claims["uid"].(string)` type assertion, and api/main.go registers the gRPC server with no recovery interceptor, so one request panics the process and logins fail for everyone, repeatably.

The infra-registration JWT (same secret, no uid) is such a token and is obtainable by an Editor. Confirmed by PoC. (The GetProjectById nil-deref, grpc_handler.go:50, is a second trigger of the same crash and the same fix.)

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:N/PR:L/UI:N/VC:N/VI:N/VA:H/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-012 — Unauthenticated auth gRPC service is network-exposed (NodePort, no NetworkPolicy)

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Traced in code | Open | Access control | `chaoscenter/authentication/api/main.go:184` |

#### Description

runGrpcServer registers the auth gRPC service with no authentication interceptor. GetProjectById returns all members' emails/usernames and GetUserById returns a user's name/role/state for any ID; ValidateRequest is a token/role oracle. The auth Service is `type: NodePort` and includes port 3030, and no manifest defines a NetworkPolicy, so any in-cluster pod (or node-reachable client) can call these RPCs.

This is a weaker parallel path to data the REST side protects.

#### Other locations

- `chaoscenter/authentication/api/handlers/grpc/grpc_handler.go:32`
- `chaoscenter/authentication/api/handlers/grpc/grpc_handler.go:82`
- `chaoscenter/manifests/litmus-cluster-scope.yaml:793`

#### Impact

Unauthenticated cross-project PII disclosure and a token/role oracle to any in-cluster workload; reachable by node-level clients.

#### Exploit scenario

precondition: a co-tenant/compromised pod in the cluster, or a client that can reach a node IP:3030. Call GetProjectById(&lt;id&gt;) / GetUserById(&lt;uid&gt;) → cross-project member emails and user roles with no authentication; ValidateRequest → token/role oracle; also the crash path SEC-011.

#### Proof

code-trace: grpc_handler.go has no auth; manifests expose 3030 via NodePort with no NetworkPolicy. Not run as a live check.

#### Recommendation

Do not expose the auth gRPC port via NodePort (use ClusterIP). Add a NetworkPolicy restricting 3030 to the graphql-server pod. Authenticate the gRPC channel (mTLS or a shared service credential) and authorize GetUserById/GetProjectById.

#### Why this severity

'P0 when the alternate transport is reachable anonymously' tempered to P1: the auth gRPC server has no transport auth or interceptor and GetUserById/GetProjectById return user/project PII to any caller, but reaching it needs in-cluster network position or node access (NodePort) rather than the public internet. Needs-verification on the actual network exposure of a given install, so confidence likely.

**CVSS** — `CVSS:4.0/AV:N/AC:L/AT:P/PR:N/UI:N/VC:H/VI:N/VA:N/SC:N/SI:N/SA:N`

**Resolution** — Open.

### SEC-013 — Over-privileged cluster RBAC with an automounted token on the internet-facing graphql server

| Severity | Verification | Status | Category | Location |
|---|---|---|---|---|
| High (P1) | Traced in code | Open | Deployment configuration | `chaoscenter/manifests/litmus-cluster-scope.yaml:63` |

#### Description

The cluster-scope deployment grants litmus-server-account ClusterRoles for pods (create/exec/delete), secrets (get/list and create/update/patch) across all namespaces, nodes (patch), and create on clusterroles/clusterrolebindings/CRDs. The graphql-server code only reads services/nodes/ingresses and one TLS secret.

The ServiceAccount token is automounted into the graphql pod, which is reachable from the internet via nginx. The namespaced variant is narrower but still grants pods/exec and role/rolebinding create.

#### Other locations

- `chaoscenter/manifests/litmus-cluster-scope.yaml:131`
- `chaoscenter/manifests/litmus-cluster-scope.yaml:252`
- `chaoscenter/manifests/litmus-cluster-scope.yaml:623`

#### Impact

A single server-side flaw escalates to full cluster compromise because of the broad, automounted RBAC.

#### Exploit scenario

precondition: any read/write or code-exec primitive in graphql-server (for example a future RCE in a dependency, SEC-026). Use the automounted SA token → create a pod with any ServiceAccount or read all namespaces' Secrets → cluster-admin.

#### Proof

code-trace: RBAC objects vs the server's actual API usage. Not run.

#### Recommendation

Scope the ServiceAccount to only the verbs/resources/namespaces the server uses (drop cluster-wide secrets list, pods/exec, nodes patch, CRD/CRB create unless required).

**Set automountServiceAccountToken:** false on the graphql pod and mount a narrowly scoped token only where needed.

#### Why this severity

default P1. The cluster-scope manifest binds litmus-server-account cluster-wide to pods create/exec/delete, secrets get/list across all namespaces, nodes patch, and clusterrole/clusterrolebinding/CRD create, far beyond what the server code uses, and the token is automounted into the internet-facing graphql pod — so any code-exec or file-read primitive there becomes cluster-admin. SC:H beyond the app.

Needs-verification against the operator's chosen variant, so likely.

**CVSS** — `CVSS:4.0/AV:N/AC:H/AT:P/PR:L/UI:N/VC:L/VI:L/VA:L/SC:H/SI:H/SA:H`

**Resolution** — Open.

## 5. Medium findings

Each Medium finding in brief: where it is, what goes wrong, and the fix.

### SEC-015 — Any user reads every project's id, name and owner via get_projects_stats (missing return)

`chaoscenter/authentication/api/handlers/rest/project_handler.go:154` · Access control · Open

GetProjectStats writes a 'Permission denied' body for non-admins but has no `return`, so execution continues and the handler still returns every project's ID, name and owner {user_id, username}. This is the main uid/project source that feeds SEC-003/SEC-004.

**Fix** — Add `return` after the permission-denied response.

### SEC-016 — Any user reads any project's member list (no membership check) via get_project_members

`chaoscenter/authentication/api/handlers/rest/project_handler.go:185` · Access control · Open

GetActiveProjectMembers takes project_id from the path and returns the members (uid, username, email, role, invitation state) with no check that the caller belongs to the project.

**Fix** — Require the caller to be an accepted member of the project (RbacValidator) before returning members.

### SEC-017 — invite_users exposes the full user directory to any user (function-level authz bypass of admin-only /users)

`chaoscenter/authentication/api/handlers/rest/user_handlers.go:203` · Access control · Open

InviteUsers has no Owner/membership check and, for any project id the caller supplies, returns every active user (id, username, email, role, admin included) — the same data the admin-only /users (FetchUsers) protects. The GetProjectMembers error is also ignored.

**Fix** — Require the caller to be the project Owner (RbacValidator) and only return users eligible for that project.

### SEC-018 — Any user reads any user's profile via get_user/:uid

`chaoscenter/authentication/api/handlers/rest/user_handlers.go:152` · Access control · Open

GetUser returns the full user record (email, role, deactivatedAt) for any uid with no self/admin check.

**Fix** — Restrict to self or admin.

### SEC-019 — update/details changes the password with no current-password check and no policy

`chaoscenter/authentication/api/handlers/rest/user_handlers.go:111` · Authentication · Open

The UserDetails DTO bound by /update/details includes `password`; it is hashed and $set with no old-password check and without StrictPasswordPolicy (unlike /update/password). The handler also lacks a `return` on the service error.

**Fix** — Remove `password` from the update/details DTO; require the current password (and enforce the policy) for any password change, as /update/password does.

### SEC-021 — CORS allows any origin with credentials on both servers

`chaoscenter/authentication/api/main.go:156` · CORS misconfiguration · Open

Both gin servers set AllowOrigins ['\*'], AllowHeaders ['\*'] and AllowCredentials true. gin-contrib/cors v1.3.1 turns '\*' into a literal `Access-Control-Allow-Origin: *`, so browsers drop credentialed reads; the practical exposure is that any website can read the anonymous GraphQL responses from a victim's browser (relevant on intranet/NodePort installs). Aut

**Fix** — Reflect only a configured allowlist of origins; do not combine '\*' with AllowCredentials; restrict AllowHeaders to what is needed.

### SEC-024 — Server-side request forgery via the unrestricted GitOps repository URL

`chaoscenter/graphql/server/pkg/gitops/gitops.go:165` · SSRF · Open

The GitOps repository URL (and SSH host) is cloned/pulled with no scheme/host/IP restriction, when GitOps is enabled or updated and again every ~2 minutes by the background sync. go-git errors are returned to the caller, giving an error/timing oracle against internal hosts.

**Fix** — Restrict allowed schemes/hosts for the repo URL (allowlist, block private/link-local/metadata ranges and non-git schemes), and resolve+re-check on each fetch.

### SEC-025 — Infrastructure access key generated with time-seeded math/rand

`chaoscenter/graphql/server/utils/misc.go:41` · Cryptography · Open

utils.RandomString uses math/rand seeded with time.Now.UnixNano (the module and builder are Go 1.20, where Seed still takes effect). It is used to generate the chaos-infrastructure AccessKey (pkg/chaos_infrastructure/service.go:156, out of this scope). The creation time is stored, so the seed space is small and the key is predictable.

**Fix** — Use crypto/rand for all security tokens (as GenerateAccessKey already does); remove the math/rand RandomString from credential paths.

### SEC-026 — Outdated Go dependencies with reachable advisories (go-git, golang-jwt, gqlparser, gRPC, x/crypto, x/net)

`chaoscenter/graphql/server/go.mod:12` · Dependencies · Open

govulncheck confirms reachable advisories in pinned dependencies: go-git v5.11.0 (GHSA-v725-9546-7q7m argument injection via URL on the file transport; GHSA-hc8v worktree follows symlinks; GHSA-crhj/-qgq7 writes outside the clone) reached from the user-controlled GitOps repo URL; golang-jwt v3.2.2 (GHSA-mh63 header-parse DoS, and the base64 malleability in S

**Fix** — Upgrade go-git to &gt;=5.13, golang-jwt to v5, gqlparser, google.golang.org/grpc, golang.org/x/crypto and golang.org/x/net to current patched versions; add govulncheck to CI.

### SEC-027 — Plaintext transport between all components (nginx↔backends, gRPC, MongoDB, agents)

`chaoscenter/graphql/server/pkg/grpc/auth_grpc_client.go:16` · Transport security · Open

The graphql↔auth gRPC clients dial with grpc.WithInsecure, nginx proxies to the backends over http, MongoDB is connected without TLS, and the default agent/TLS settings are empty. JWTs, DB credentials and infra access keys cross these hops in cleartext.

**Fix** — Enable TLS (or a service mesh/mTLS) for gRPC, MongoDB and nginx↔backend traffic; require TLS for agent connections.

### SEC-028 — Weak default database credentials and MongoDB without TLS/auth source

`chaoscenter/manifests/litmus-cluster-scope.yaml:434` · Deployment configuration · Open

DB_USER/DB_PASSWORD are static 4-character defaults shipped in the manifests, the app connects as a root-named superuser, and DB_SERVER is a plain mongodb:// URI with no TLS. With no NetworkPolicy (SEC-012), any in-cluster pod can reach MongoDB with these defaults and read the auth DB (plaintext API tokens, password hashes).

**Fix** — Require strong, per-install DB credentials; use a least-privilege DB user; enable TLS; restrict network access to MongoDB.

### SEC-030 — GraphQL introspection and playground enabled in production with no query-cost limits

`chaoscenter/graphql/server/server.go:120` · Information disclosure / DoS · Open

Introspection is enabled unconditionally (code comment: 'to be removed in production'), the playground is served at GET / (reachable as /api/ through nginx), and handler.New is created with no query complexity/depth/alias limit. The /query middleware does no authentication, so introspection and deep/aliased queries are reachable anonymously.

**Fix** — Disable introspection and the playground in production builds; add query complexity/depth/alias limits (gqlgen extension.FixedComplexityLimit, apq, etc.).

## 6. Low findings

| ID | Title | Location | Recommendation | Status |
|---|---|---|---|---|
| SEC-034 | Session JWT delivered in a redirect URL query (cacheable, logged) | `chaoscenter/authentication/api/handlers/rest/dex_auth_handler.go:195` | Deliver the token in a POST body or a Secure/HttpOnly cookie, not a URL; set no-store.. | Open |
| SEC-035 | Password change/reset does not revoke existing sessions or API tokens | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:385` | Revoke or epoch-bump the user's tokens on password change/reset.. | Open |
| SEC-036 | API-token lifetime is unbounded (days_until_expiration) | `chaoscenter/authentication/pkg/services/session_service.go:86` | Cap the maximum token lifetime and reject non-positive values.. | Open |
| SEC-037 | GitOps repository credentials stored and returned in plaintext; logged by the (dormant) sync | `chaoscenter/graphql/server/pkg/gitops/service.go:231` | Encrypt stored GitOps secrets at rest; never log the config; redact credentials in URLs.. | Open |
| SEC-038 | Ignored bcrypt error on passwords over 72 bytes stores an empty hash (account lockout) | `chaoscenter/authentication/pkg/user/repository.go:186` | Check and propagate the bcrypt error; reject over-long passwords with a clear message.. | Open |
| SEC-039 | StrictPasswordPolicy not enforced on create_user or admin seeding | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:56` | Apply the policy on every password-setting path.. | Open |
| SEC-040 | Cross-tenant project-name existence oracle; update_project_name accepts empty names | `chaoscenter/authentication/api/handlers/rest/project_handler.go:290` | Scope uniqueness checks per owner; validate name length/non-empty; avoid leaking cross-tenant existence.. | Open |
| SEC-041 | No security audit trail for authentication and account events | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:239` | Emit structured audit logs for all authentication and account-management events.. | Open |
| SEC-042 | Mutable :ci image tags, unpinned/EOL base images | `chaoscenter/manifests/litmus-cluster-scope.yaml:567` | Pin images by digest; use a supported Go builder; set a non-root USER.. | Open |
| SEC-043 | without-resources manifest sets no CPU/memory/storage limits | `chaoscenter/manifests/litmus-without-resources.yaml:574` | Set resource requests/limits; cap clone/sync sizes.. | Open |
| SEC-044 | Panics on malformed input in gRPC/middleware/transaction paths | `chaoscenter/authentication/api/middleware/jwt_middlware.go:21` | Validate the Bearer prefix/length, map all error codes, and abort/end the Mongo session on every error path.. | Open |
| SEC-045 | Admin accounts cannot be deactivated or demoted (no offboarding path) | `chaoscenter/authentication/pkg/services/transaction_service.go:35` | Allow deactivating/demoting an admin (with another admin's authorization) and revoke their tokens.. | Open |
| SEC-046 | API tokens can mint successor tokens with no re-authentication | `chaoscenter/authentication/api/handlers/rest/user_handlers.go:552` | Require interactive (password/session) auth to mint API tokens, or forbid token-auth from calling create_token; cap lifetime (SEC-036).. | Open |
| SEC-047 | Anonymous /status loads the entire users collection on every call | `chaoscenter/authentication/api/handlers/rest/misc_handlers.go:42` | Make /status a cheap liveness check that does not scan a collection.. | Open |
| SEC-048 | Dex-provisioned users get an empty bcrypt hash, making the old-password check vacuous | `chaoscenter/authentication/pkg/user/repository.go:41` | Give social users no usable password; reject /update/password for accounts without a real password unless the current one is proven.. | Open |
| SEC-049 | GitOps lock key collides across tenants and holds during unbounded git operations | `chaoscenter/graphql/server/pkg/gitops/git-lock.go:53` | Include the full host in the lock key; add timeouts to git operations and to the gRPC dial/calls.. | Open |
| SEC-050 | Background ProjectEvents consumer dereferences a user after a failed gRPC lookup | `chaoscenter/graphql/server/server.go:139` | Check the gRPC error before dereferencing; recover in the goroutine.. | Open |
| SEC-051 | Non-atomic membership/project writes allow duplicate members and duplicate projects | `chaoscenter/authentication/api/handlers/rest/project_handler.go:364` | Use atomic updates (filtered $push / unique indexes) for membership and project creation.. | Open |

### Centralization risks

| Role | Power | If compromised or malicious | Mitigation |
|---|---|---|---|
| Global admin (seeded from env) | Create users, reset any password, deactivate/reactivate non-admin users | A compromised admin controls all accounts and projects; there is no way to deactivate or demote an admin through the product (see the Low findings) | Per-install credentials, forced rotation, an admin-offboarding path, and token revocation on password reset |

## 7. Severity classification

| Severity | Meaning |
|---|---|
| Critical (P0) | Direct, irreversible loss of funds, full privilege takeover or large-scale data exposure with no special preconditions. |
| High (P1) | Loss of funds, privilege escalation or sensitive data exposure that needs some precondition (a configuration, timing or routine operation). |
| Medium (P2) | Limited impact, or needs high privileges or several preconditions. |
| Low (P3) | Defense in depth and hardening. |

## 8. Disclaimer

This assessment was performed with AI-assisted tooling and reflects the code at the commit listed above. It is not a guarantee that the code is free of vulnerabilities and does not replace an independent professional audit.

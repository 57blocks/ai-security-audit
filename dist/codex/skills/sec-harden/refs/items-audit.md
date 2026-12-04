# External-audit readiness

Items `HAUD-01`…`HAUD-26`. Format: [index.md](index.md). Default levels follow [prioritization.md](prioritization.md).

### HAUD-01 Include off-chain components and infrastructure in the audit scope document · default Must
- **Tags**: `external-audit`
- **Do**: Besides contracts, the scope document lists backends that build, sign, or submit transactions, relayers, keepers, build or compile services, admin panels, deploy scripts and CI config, and infrastructure (IaC). Mark which are in scope, which are not, and why. External auditors often look at ops/infra repositories.
- **Breaks**: Prevents an unreviewed off-chain component from being found as a Critical for the first time by the external audit.
- **Applies when**: All projects going through an external audit
- **Self-hosted**: scope.md template; list of repositories and files (with commits)
- **Verify**: Check that audit/scope.md lists every repository and service; compare with the actual deployment inventory for gaps
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review; SEAL Frameworks: External Security Reviews

### HAUD-02 Deliver a threat model, data flow diagram, and trust boundaries · default Must
- **Tags**: `external-audit`
- **Do**: Analyze threats against the data flow diagram with a method such as STRIDE. Mark trust boundaries (user-frontend-backend-signing service-chain, CI-build environment-artifact registry) and data entities on the diagram. List the threats and mitigations at each boundary. Check every security claim in the threat model and design docs ("isolated", "cannot reach", "verified", "least privilege") against the code and IaC that enforce it, and remove or qualify the claims that do not hold. Auditors report overstated guarantees as findings.
- **Breaks**: Helps auditors focus quickly on high-risk boundaries and forces the team to find design-level gaps early.
- **Applies when**: All projects; required for the Stellar Audit Bank
- **Self-hosted**: OWASP Threat Dragon, Microsoft Threat Modeling Tool, Mermaid/draw.io data flow diagrams
- **Verify**: Check that docs/threat-model.md and the data flow diagram exist and cover off-chain components. Pick the strongest security claims in the docs and find the file:line that enforces each; a claim with no enforcing code is a gap
- **Source**: Stellar Audit Bank: Audit Readiness Checklist; Stellar SCF Handbook: Audit Bank FAQ (STRIDE)

### HAUD-03 Document roles, permissions, and trust assumptions · default Must
- **Tags**: `external-audit`, `onchain-admin`
- **Do**: List every party (users, admins, guardians, keepers, oracles, bridges) with their permissions, level of trust, and worst-case impact if compromised. State on-chain and off-chain assumptions (data validation, oracles, bridges). Reuse the permission map directly.
- **Breaks**: Lets auditors judge centralization risk and privilege escalation, and reduces high-severity findings caused by unclear assumptions.
- **Applies when**: All projects
- **Self-hosted**: docs/permissions.md + docs/trust-assumptions.md
- **Verify**: Check that the docs cover every require_auth/onlyRole function in the contracts
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review (actors and privileges)

### HAUD-04 Compile a list of known issues and design trade-offs · default Must
- **Tags**: `external-audit`
- **Do**: List the issues the team knows about and accepts, design trade-offs, known centralization risks, and out-of-scope risks, with reasons. Provide the list before the audit or contest starts.
- **Breaks**: Reduces wasted audit time and duplicate reports, and keeps audit effort on unknown issues.
- **Applies when**: All audits and contests
- **Self-hosted**: Contest READMEs on Code4rena and Sherlock both have known issues / project Q&A sections
- **Verify**: Check that audit/known-issues.md exists and was submitted before the audit started
- **Source**: Code4rena docs: Sponsors / audit setup; Sherlock docs: Audit contest README

### HAUD-05 Deliver deployment and operations documentation · default Should
- **Tags**: `external-audit`
- **Do**: Provide operations notes covering deployment steps, deployment parameters, the upgrade process, the emergency pause process, permission handover, and TTL renewal, so auditors can assess deployment and operations risks.
- **Breaks**: Brings initialization, upgrade, and permission configuration issues into the audit's view.
- **Applies when**: All projects
- **Self-hosted**: docs/deployment.md, runbooks/
- **Verify**: Have a colleague who did not work on development follow the docs to complete a testnet deployment in a fresh environment
- **Source**: Stellar Audit Bank: Audit Readiness Checklist (deployment instructions via Certora roadmap); Trail of Bits: Building Secure Contracts - Preparing for a Security Review

### HAUD-06 Pass all unit and integration tests and provide a coverage report · default Must
- **Tags**: `external-audit`
- **Do**: Update all tests and make them pass, and provide a coverage report with explicit line/branch coverage targets for critical contracts. Include integration tests across contracts and off-chain components, with their run results.
- **Breaks**: Lowers the chance that basic logic errors are reported as high severity by the auditors.
- **Applies when**: All projects; the Stellar Audit Bank requires integration tests to have been run
- **Self-hosted**: forge coverage, cargo llvm-cov, cargo tarpaulin
- **Verify**: cargo test / forge test all pass in CI; generate a coverage report and include it in the audit package
- **Source**: Stellar Audit Bank: Audit Readiness Checklist; Trail of Bits: Building Secure Contracts - Preparing for a Security Review

### HAUD-07 Write fuzz and invariant tests · default Should
- **Tags**: `external-audit`, `web3`
- **Do**: Write property/invariant tests for core invariants (total supply conservation, solvency, no privilege escalation), and list the invariants in the audit package.
- **Breaks**: Finds edge-case and state-combination bugs before the audit.
- **Applies when**: Contracts with complex state or fund logic
- **Self-hosted**: Foundry invariant, Echidna, Medusa; Soroban: cargo-fuzz + soroban-sdk testutils, proptest
- **Verify**: grep -rn 'invariant_\|fuzz_target!\|proptest!' and count matches; CI has a fuzz job
- **Source**: Trail of Bits: Building Secure Contracts; Stellar docs: Smart contracts - testing (fuzzing)

### HAUD-08 Run static analysis and record triage results · default Must
- **Tags**: `external-audit`
- **Do**: Run static analysis that fits the stack (Slither/Aderyn, Scout for Soroban, cargo clippy, Semgrep/CodeQL for off-chain code). Triage each finding and record it as fixed, false positive, or accepted. Submit the triage results with the audit package.
- **Breaks**: Clears out issues that tools can find, so the audit report is not full of low-hanging fruit.
- **Applies when**: All projects; a bonus item for the Stellar Audit Bank
- **Self-hosted**: Slither, Aderyn, CoinFabrik Scout (Soroban), Semgrep, CodeQL
- **Verify**: Check that audit/static-analysis/ has the latest scan results and a triage table
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review; Stellar Audit Bank: Audit Readiness Checklist (Tooling Scan)

### HAUD-09 Freeze the audit commit and clean up the code · default Must
- **Tags**: `external-audit`
- **Do**: Freeze a commit/tag before the audit starts and list the in-scope files. Remove dead code and deprecated features. Mark boilerplate, dependencies, and changes relative to any forked source.
- **Breaks**: Ties audit conclusions to a definite version and keeps audit time on original logic.
- **Applies when**: All audits
- **Self-hosted**: git tag audit-<firm>-<date>
- **Verify**: Check that scope.md states the commit hash and that the tag exists
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review

### HAUD-10 Run an internal pre-audit covering off-chain services, build pipelines, and sandbox design · default Must
- **Tags**: `external-audit`
- **Do**: Before the external audit, have people outside the development team run an internal pre-audit. Beyond contracts (covered by another skill), focus on backend transaction building, signing service interfaces, admin panel authentication, CI/CD permissions, and the isolation design of build/compile services. Fix pre-audit findings by severity before submitting to the external audit.
- **Breaks**: Catches high-severity off-chain issues (such as a build service container escape) before the external audit so they do not appear in the public report.
- **Applies when**: All projects going through an external audit
- **Self-hosted**: sec-audit-style tools, Semgrep, Trivy, Checkov, etc.
- **Verify**: Check that an internal pre-audit report and fix records exist, dated before the external audit started
- **Source**: SEAL Frameworks: Security Testing; SEAL Frameworks: DevSecOps

### HAUD-11 Review the sandbox design of services that run user code or build jobs · default Must
- **Tags**: `untrusted-code`, `build-service`
- **Do**: For any service that compiles, runs, or analyzes user-submitted code or contracts (online compilers, simulators, build services), review: strong isolation (gVisor, Firecracker, Kata, or disposable VMs), non-root, read-only filesystem, no docker.sock mount and no --privileged, seccomp/AppArmor, egress restrictions, resource quotas, and isolation from production credentials and the internal network.
- **Breaks**: Stops the attack chain of container escape, then host, then credentials/internal network, then signing or deployment systems.
- **Applies when**: Off-chain services that build, compile, simulate, or run user-supplied code
- **AWS**: Run on Lambda/Fargate (Firecracker) or disposable EC2, with a task role that has no permissions and a security group that blocks egress
- **GCP**: Run on Cloud Run (gVisor sandbox) or GKE Sandbox, with a service account that has no permissions and VPC egress blocked
- **Alibaba Cloud**: Run on Function Compute or ECI secure sandbox containers, with a minimal RAM role and a security group that blocks egress
- **Self-hosted**: gVisor runsc, Firecracker, Kata Containers; seccomp profiles
- **Verify**: grep -rn 'docker.sock\|privileged: true\|--privileged\|hostPath\|CAP_SYS_ADMIN' in deployment and compose/k8s files; check the runtime runtimeClassName; access to cloud metadata at 169.254.169.254 from inside the sandbox must fail
- **Source**: SEAL Frameworks: Infrastructure; SEAL Frameworks: Security Testing

### HAUD-12 Build an inventory of the off-chain attack surface · default Should
- **Tags**: `external-audit`, `api`, `relayer`
- **Do**: List every external endpoint, internal service-to-service interface, admin panel, path that can write contract parameters or transaction content, and third-party webhook. Mark the authentication method and whether each is in audit scope.
- **Breaks**: Prevents missing off-chain entry points that can indirectly control on-chain actions.
- **Applies when**: Projects with a backend, relayer, or admin panel
- **AWS**: List of API Gateway/ALB + Security Hub
- **GCP**: Inventory of API Gateway/load balancers + Security Command Center
- **Alibaba Cloud**: Inventory of API Gateway/SLB + Security Center
- **Self-hosted**: OpenAPI docs, nmap/port scanning
- **Verify**: Compare the inventory with the endpoints actually exposed in the cloud
- **Related**: HUNT-01 (same control seen from another layer; report it once and reference the others)
- **Source**: SEAL Frameworks: Infrastructure; SEAL Frameworks: Intro - Attack Surface Overview

### HAUD-13 Choose auditors by stack and ecosystem experience · default Should
- **Tags**: `external-audit`
- **Do**: Choose auditors with experience in the relevant languages and chains (Rust/Soroban, Solidity, off-chain Go/TS) and similar protocols, and confirm they will cover the in-scope off-chain components. Stellar projects can give priority to Audit Bank partner auditors.
- **Breaks**: Reduces the risk that auditors unfamiliar with the stack miss key issues that only surface after launch.
- **Applies when**: When selecting an external auditor
- **Self-hosted**: Stellar Audit Bank partners (Certora, Halborn, Oak Security, OtterSec, Runtime Verification, Spearbit + Cantina, Veridise, Zellic)
- **Verify**: The audit contract or SOW states the stack, scope, headcount, and duration
- **Source**: Stellar Soroban Audit Bank page; SEAL Frameworks: External Security Reviews

### HAUD-14 Combine several audits and contest audits for high-TVL projects · default Should
- **Tags**: `external-audit`
- **Do**: Do a private audit and fix its findings first, then run a contest audit (Code4rena, Sherlock, Cantina) to widen coverage. Have different auditors cover different focus areas (for example, one on contracts and one on off-chain and infrastructure).
- **Breaks**: Reduces findings missed because of a single audit team's blind spots.
- **Applies when**: Protocols expecting high TVL or with high complexity
- **Self-hosted**: Code4rena, Sherlock, Cantina contest platforms
- **Verify**: The audit plan lists the scope and commit for each round
- **Source**: Code4rena docs; Sherlock docs; Cantina docs

### HAUD-15 Reserve a fix window and re-review time in the schedule · default Should
- **Tags**: `external-audit`
- **Do**: Leave time for fixes and re-review in the audit schedule; the audit end date is not the launch date. The Stellar Audit Bank requires Critical/High/Medium findings to be fixed within 20 business days of the initial report to refund the 5% co-payment.
- **Breaks**: Prevents launching with unfixed or unreviewed high-severity issues to meet a deadline.
- **Applies when**: All audits; Stellar Audit Bank projects
- **Self-hosted**: Project schedule
- **Verify**: Check that the project plan has separate fix and re-review milestones after the audit
- **Source**: Stellar Soroban Audit Bank page; Stellar SCF Handbook: Audit Bank Official Rules

### HAUD-16 Commit each fix separately and have the auditor re-review it · default Must
- **Tags**: `external-audit`
- **Do**: Map each finding to one PR/commit whose title references the finding ID, with tests. After all fixes, have the original auditor do a fix review, and record the re-reviewed commit in the report.
- **Breaks**: Prevents incomplete fixes or fixes that introduce new bugs.
- **Applies when**: All audits
- **Self-hosted**: Git commit conventions (such as fix(AUD-H01): ...)
- **Verify**: git log --grep '<auditor prefix>' to confirm every finding has a matching commit; the re-review report lists the final commit
- **Source**: Trail of Bits: Building Secure Contracts; Code4rena docs: mitigation review

### HAUD-17 Do not push security fixes publicly before deployment · default Should
- **Tags**: `web3`
- **Do**: Fix vulnerabilities on a private branch, deploy or upgrade on mainnet first, then merge into the public repository and disclose. Use commit messages for fixes that do not reveal vulnerability details.
- **Breaks**: Stops the attack chain where an attacker reverse-engineers the bug from a fix patch in a public repository and exploits it before deployment.
- **Applies when**: Projects with open-source repositories
- **Self-hosted**: GitHub private fork / private security advisory branch
- **Verify**: Check that the release process document requires deploying before publishing
- **Incident**: Wormhole 2022: the relevant fix was reportedly pushed to the public GitHub repository before deployment, and the attacker exploited the bug before the deployment took effect, with about $320M lost.
- **Source**: Wormhole bridge hack 2022

### HAUD-18 Publish audit reports mapped exactly to deployed versions · default Must
- **Tags**: `external-audit`
- **Do**: Publish audit reports in the repository's audits/ directory and on the docs site, stating the audit commit, the re-review commit, and the corresponding on-chain addresses and code hashes.
- **Breaks**: Lets users, partners, and future auditors independently verify that the deployed code was audited.
- **Applies when**: All projects launched after an audit
- **Self-hosted**: audits/README.md mapping table: report -> commit -> contract address -> code/Wasm hash
- **Verify**: For each address in the mapping table, compare the on-chain code hash with the artifact built from the re-review commit
- **Source**: Stellar Audit Bank: Security Audited Projects list; Trail of Bits: Building Secure Contracts

### HAUD-19 Freeze code after the audit and manage changes · default Must
- **Tags**: `external-audit`
- **Do**: After the re-review commit, any change to contracts or critical off-chain components goes through change management: state the reason, assess whether an additional audit is needed, and get approval from the security lead. Enforce this with branch protection and CODEOWNERS.
- **Breaks**: Prevents "small changes" after the audit from shipping unaudited bugs.
- **Applies when**: From audit completion through launch and after
- **Self-hosted**: GitHub branch protection, CODEOWNERS, signed release tags
- **Verify**: git diff <re-review commit>..<release commit> -- contracts/ must be empty or have matching change review records
- **Source**: Trail of Bits: Building Secure Contracts; SEAL Frameworks: DevSecOps

### HAUD-20 Diff the audited version against deployment artifacts before launch · default Must
- **Tags**: `external-audit`, `web3`
- **Do**: Before launch, compare the hash of the artifact built from the audit commit with the artifact about to be deployed, changes to deploy scripts and parameters since the audit, and dependency version changes. Any difference needs sign-off from the security lead.
- **Breaks**: Closes the path of deploying code or config that differs from the audited version.
- **Applies when**: Every launch and upgrade
- **Self-hosted**: Compare Wasm/bytecode with sha256sum; git diff deploy scripts and parameter files
- **Verify**: Keep a screenshot or log of the hash comparison in the release checklist
- **Source**: Trail of Bits: Building Secure Contracts; Ronin Network hack August 2024 (Rekt: Ronin Network - Rekt II)

### HAUD-21 Include deploy and upgrade scripts in the audit scope · default Should
- **Tags**: `external-audit`, `onchain-admin`
- **Do**: Give deploy, initialization, upgrade, and migration scripts and parameter files to the auditors for review, especially initialization order, reinitializer calls, and permission handover steps.
- **Breaks**: Prevents incidents where the contract code is fine but a deployment or upgrade action goes wrong.
- **Applies when**: Upgradeable contracts or complex deployments
- **Self-hosted**: script/ and deploy/ directories
- **Verify**: scope.md includes the script/ and deploy/ paths
- **Incident**: Ronin 2024 and Nomad 2022 were both caused by mistakes in upgrade or initialization actions, not by the core contract logic itself.
- **Source**: Ronin Network hack August 2024 (Rekt: Ronin Network - Rekt II); Nomad Bridge hack 2022

### HAUD-22 Define re-audit triggers and audit continuously · default Should
- **Tags**: `external-audit`
- **Do**: State the conditions that trigger a re-audit: core contract upgrades, new privileged functions, deployment on a new chain, TVL milestones, and major changes to off-chain signing or transaction-building logic. The Stellar Audit Bank offers follow-up audit support at TVL milestones.
- **Breaks**: Prevents the protocol from running unaudited code for long periods as it evolves.
- **Applies when**: Projects under continuous development
- **Self-hosted**: Audit record table + a "re-audit needed?" check in the release process
- **Verify**: Check that the latest core contract change has a matching audit or written waiver
- **Source**: Stellar Soroban Audit Bank page; SEAL Frameworks: External Security Reviews

### HAUD-23 Submit complete materials per the Audit Bank readiness checklist for Stellar projects · default Must
- **Tags**: `stellar`, `external-audit`
- **Do**: The Audit Bank serves SCF-funded projects. Required items: a clean, understandable repository, integration tests that have been run, a threat model, and a data flow diagram (with trust boundaries and data entities); bonus items: ecosystem scanning tool reports and a fix plan. Reviewers see only what is submitted, so include all context. The Readiness Review usually takes about two weeks.
- **Breaks**: Prevents delayed auditor matching because of incomplete materials, and more high-severity findings from auditors lacking context.
- **Applies when**: SCF-funded Stellar projects preparing for mainnet launch
- **Self-hosted**: Stellar Audit Readiness Checklist, Stellar security tooling list
- **Verify**: Tick off each item in the Audit Readiness Checklist and save evidence links
- **Source**: Stellar SCF Handbook: Audit Readiness Checklist; Stellar Soroban Audit Bank page

### HAUD-24 Run an audit kickoff and set up communication · default Nice
- **Tags**: `external-audit`
- **Do**: At audit start, do a code walkthrough (you can record walkthrough videos of complex flows), name a single technical contact, agree on question response times, and share the scope, docs, and test environment.
- **Breaks**: Reduces false positives from auditors misreading design intent and raises the rate of real findings.
- **Applies when**: All audits
- **Self-hosted**: Shared channel, recorded walkthroughs
- **Verify**: Check the question response records during the audit
- **Source**: Trail of Bits: Building Secure Contracts - Preparing for a Security Review (video walkthroughs)

### HAUD-25 Self-assess against CCSS when there are off-chain custody or key management systems · default Nice
- **Tags**: `external-audit`, `custody`, `signer`, `hot-wallet`
- **Do**: If the project includes off-chain key systems such as custody, hot wallets, or signing services, run a gap assessment against each aspect of the CryptoCurrency Security Standard (CCSS) before the audit, and give the results to the auditors.
- **Breaks**: Closes gaps in the key lifecycle and operational processes before the audit.
- **Applies when**: Projects with off-chain custody or signing services
- **Self-hosted**: CCSS (CryptoCurrency Certification Consortium)
- **Verify**: Keep the CCSS self-assessment and gap remediation records
- **Source**: CryptoCurrency Security Standard (CCSS)

### HAUD-26 Self-check against public vulnerability databases and ecosystem security checklists · default Should
- **Tags**: `external-audit`
- **Do**: Before the audit, check against public finding databases such as Solodit, the official Stellar Security Best Practices, and the relevant SEAL Frameworks sections to see whether historical high-severity issues from similar protocols exist in this project.
- **Breaks**: Prevents the audit report from containing issues already known in the industry.
- **Applies when**: All projects
- **Self-hosted**: Solodit, Stellar docs Security Best Practices, SEAL Frameworks
- **Verify**: Keep the self-check list and conclusions
- **Source**: Stellar Soroban Audit Bank page (Security Best Practices); SEAL Frameworks: Security Testing

# Java / Spring Boot (with Quarkus notes) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### JAVA-01 Overly broad `permitAll` and rule order (WEB-05 · P0)
- **Pitfall**: `.requestMatchers("/api/**").permitAll()` placed before specific rules (first match wins); no trailing `.anyRequest().authenticated()`; before Spring Security 6, path-matching differences between `antMatchers` and MVC (`/admin` vs `/admin/`). The gaps did not end with 6: Spring Security 7.0.0–7.0.4 `securityMatcher`s/XML rules ignored a non-root servlet path (GHSA-4wrg-8wpc-h923, GHSA-4vrc-j85c-598c); Spring Boot 4.0's default filter chain went inert with Actuator but no health endpoint (GHSA-8v8j-3hxp-93wr); `EndpointRequest.to()` matched `null/**` (GHSA-rc42-6c7j-7h5r). App-side role/path comparisons using `toLowerCase()` without `Locale.ROOT` (GHSA-q3v6-hm2v-pw99, WEB-99).
- **Fix**: Never rely on Boot's default security: an explicit `SecurityFilterChain`, specific rules first, `anyRequest().authenticated()` last; test rules against the full path (servlet path included) with `;`, trailing `/`, `HEAD` (WEB-102); repeat authorization in the service (`@PreAuthorize` + ownership); `EndpointRequest.to(x)` only for exposed endpoints.

### JAVA-02 `@PreAuthorize` checks role but not ownership (WEB-02 · P0)
- **Pitfall**: `@PreAuthorize("hasRole('USER')") getOrder(@PathVariable Long id)` lets any user read others' orders.
- **Fix**: `repo.findByIdAndOwnerId(id, currentUserId)`, or `@PostAuthorize("returnObject.ownerId == authentication.principal.id")`.

### JAVA-03 Concatenation in JPA native queries and `@Query` (WEB-20 · P0)
- **Pitfall**: `em.createNativeQuery("... WHERE name = '" + name + "'")`; `JdbcTemplate.query("..." + x)`; `Sort.by(userInput)` used in a native query; MyBatis `${}`.
- **Fix**: Named parameters `:name` / `?1`; MyBatis `#{}`; allowlist sort fields.

### JAVA-04 Binding entities directly (WEB-04 · P1)
- **Pitfall**: `@RequestBody User user` followed by `repo.save(user)`; the client can set `role`, `id` (overwriting another record). Jackson `@JsonIgnore`/`@JsonIgnoreProperties`/`@JsonView` on the entity are not a defense: several 2026 jackson-databind advisories bypass them on deserialization (GHSA-5gvw-p9qm-jgwh, GHSA-mhm7-754m-9p8w, GHSA-5hh8-q8hv-fr38, GHSA-rcqc-6cw3-h962, GHSA-3pjw-73gf-8qr5, GHSA-9fxm-vc8v-hj55, GHSA-5jmj-h7xm-6q6v); `@InitBinder setDisallowedFields` has case/nested-path gaps (GHSA-4wp7-92pw-q264); `class.module.classLoader` binding (Spring4Shell CVE-2022-22965, WEB-109).
- **Fix**: Use a request DTO (record) + `@Valid`, mapped to the entity by hand; treat annotation-hidden entity fields as still mass-assignable; `setAllowedFields` over `setDisallowedFields`.

### JAVA-05 CSRF disabled while still using sessions (WEB-34 · P1)
- **Pitfall**: Tutorial-style `http.csrf().disable()` while authentication is still the `JSESSIONID` cookie.
- **Fix**: Only disable for pure JWT bearer auth; otherwise use `CookieCsrfTokenRepository.withHttpOnlyFalse()` with frontend support.

### JAVA-06 Wildcard CORS + credentials (WEB-35 · P1)
- **Pitfall**: `allowedOriginPatterns("*")` + `allowCredentials(true)`; `@CrossOrigin` allows all origins by default.
- **Fix**: `allowedOrigins("https://app.example.com")`; a global `CorsConfigurationSource`, removing scattered `@CrossOrigin`.

### JAVA-07 Actuator fully exposed (WEB-43 · P0)
- **Pitfall**: `management.endpoints.web.exposure.include=*` exposes `/actuator/env`, `/heapdump` (secrets in memory), `/loggers`, `/gateway` (SpEL RCE in older versions). Spring Cloud Gateway: routes with SpEL loaded from a DB/user or a writable `/actuator/gateway/routes` = environment/system-property disclosure even on recent versions (GHSA-fwxx-wv44-7qfg); the gateway forwards untrusted `X-Forwarded-*` (GHSA-6j2q-c73v-97c5) that downstream services trust (WEB-18).
- **Fix**: Expose only `health,info`; a separate, internal-only management port; put Actuator behind authentication; gateway routes from code/config only; strip and re-set forwarded headers at the edge.

### JAVA-08 JWT library misuse (WEB-08/09 · P0)
- **Pitfall**: jjwt `parseUnsecuredClaims` / older `parser().parse()` accepts unsigned tokens; auth0 java-jwt only calls `JWT.decode()`; `Keys.hmacShaKeyFor("secret".getBytes())`.
- **Fix**: `Jwts.parser().verifyWith(key).requireIssuer(ISS).build().parseSignedClaims(t)`; or Spring Security `oauth2ResourceServer().jwt()` with issuer-uri configured.

### JAVA-09 Deserialization (WEB-41 · P0)
- **Pitfall**: `ObjectInputStream.readObject()` on request/Redis/MQ data; Jackson `activateDefaultTyping` or `@JsonTypeInfo(use = Id.CLASS)`; XStream, SnakeYAML `new Yaml().load()` (SnakeYAML < 2.0 can construct arbitrary classes by default). `PolymorphicTypeValidator` has been bypassed (GHSA-j3rv-43j4-c7qm, GHSA-rmj7-2vxq-3g9f, GHSA-gx83-3vf8-gh7j): default typing on untrusted input is P0 even with a PTV. Binding request JSON into `InetAddress`/`InetSocketAddress`/`URL`/`Path`/`File` fields triggers DNS lookups or scheme handling (GHSA-hgj6-7826-r7m5, GHSA-vvgp-rfg2-7rr6, GHSA-wjgm-6hv5-3cvf; WEB-37/38). Fastjson, Hessian, XStream details: [java-legacy.md](java-legacy.md).
- **Fix**: JSON + concrete types; `ObjectInputFilter` allowlist; SnakeYAML 2.x or `SafeConstructor`; bind strings and validate before converting to network/file types.

### JAVA-10 SpEL / expression injection (WEB-25 · P0)
- **Pitfall**: `parser.parseExpression(userInput).getValue(new StandardEvaluationContext())`; a Thymeleaf view name from the user (`return "user/" + lang;`), fragment selectors (`::`) or `__${}__` preprocessing; controllers mapped to `/**` (or broad patterns) returning `void`/`null` so the request path becomes the view name — `redirect:` open redirect (GHSA-h3qp-gqrc-q736), and with `XsltView` SSRF/RCE (GHSA-pc63-qcmh-9cmg, P0); script-template views (JRuby/Jython) reading files outside the location (GHSA-4773-3jfm-qmx3). Template sandboxes are not a boundary: Thymeleaf restricted-mode protections were bypassed through 3.1.3 (GHSA-xjw8-8c5c-9r79, GHSA-r4v4-5mwr-2fwr; fixed 3.1.4) and again through 3.1.4 (GHSA-c9ph-gxww-7744; fixed 3.1.5), so user input in view names, fragments or template strings is P0 regardless of Thymeleaf version.
- **Fix**: `SimpleEvaluationContext.forReadOnlyDataBinding()`; allowlist view names and never concatenate user input into the return value; return explicit view names (or `@ResponseBody`) from catch-all mappings; no user-authored templates.

### JAVA-11 XML parsing allows DTDs by default (WEB-27 · P1)
- **Pitfall**: `DocumentBuilderFactory.newInstance()` is XXE-prone by default; SAML/SOAP/Excel parsing.
- **Fix**: `setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)`; `XMLConstants.FEATURE_SECURE_PROCESSING`.

### JAVA-12 Password encoding (WEB-45 · P1)
- **Pitfall**: `NoOpPasswordEncoder`, `MessageDigest.getInstance("MD5")`, `StandardPasswordEncoder` (SHA-256).
- **Fix**: `PasswordEncoderFactories.createDelegatingPasswordEncoder()` (bcrypt by default) or `Argon2PasswordEncoder`.

### JAVA-13 Secrets in `application.yml` (WEB-42 · P0)
- **Pitfall**: `spring.datasource.password: P@ssw0rd`, `jwt.secret:` written directly in repo config.
- **Fix**: `${DB_PASSWORD}` placeholders + environment variables / Spring Cloud Vault / AWS Secrets Manager.

### JAVA-14 Quarkus notes (WEB-05/35 · P0/P1)
- **Pitfall**: Resource classes without `@RolesAllowed`/`@Authenticated` and `quarkus.security.jaxrs.deny-unannotated-endpoints` not enabled; `quarkus.http.cors.origins=*` + credentials; Panache `find("name = '" + n + "'")`.
- **Fix**: `quarkus.security.jaxrs.deny-unannotated-endpoints=true`; exact CORS origins; Panache with parameters `find("name", n)` / `?1`.

### JAVA-15 Method-security annotations that never run (WEB-127 · P1)
- **Pitfall**: `@PreAuthorize`/`@Secured` on generic super-types or parameterized methods or private methods (AspectJ mode) were not found (GHSA-8v5q-rhf3-jphm, GHSA-jmp9-x22r-554x, GHSA-hh3m-g4qj-4835, GHSA-9pp5-9c7g-4r83); self-invocation (`this.adminOp()`) skips the proxy; `@EnableMethodSecurity` missing.
- **Fix**: Annotate the concrete public method of the proxied bean; call it from another bean; add an integration test that calls each guarded method as a low-privilege user.

### JAVA-16 Static resources from the filesystem (WEB-38 · P1)
- **Pitfall**: `RouterFunctions.resources("/**", new FileSystemResource(...))`, `addResourceLocations("file:...")`, versioned resource chains and non-compliant containers — repeated path-traversal and resource-cache advisories (GHSA-g5vr-rgqm-vf78, GHSA-r936-gwx5-v52f, GHSA-72pg-x5f8-j25j, GHSA-mq64-j8f9-9gcj, GHSA-wg35-8jpf-2xv3).
- **Fix**: Prefer `classpath:` locations; keep uploads and private files outside any resource location; serve user files through a controller that resolves ids to paths.

### JAVA-17 Redirects and saved requests (WEB-17 · P1)
- **Pitfall**: `CookieRequestCache` or a custom saved-request cookie used as the post-login target (GHSA-x2r2-rvhq-2mqv); `return "redirect:" + param`; `/**` mappings with implicit view names (JAVA-10).
- **Fix**: Default `HttpSessionRequestCache`; validate post-login targets as same-origin relative paths.

### JAVA-18 WebFlux sessions and route predicates (WEB-12 · P1)
- **Pitfall**: WebFlux login not rotating the session (GHSA-4hfh-6x8g-gwpp); Kotlin router DSL filters not applied to nested routes (GHSA-vqgp-pf68-6947); `headers()` route predicates used as access control, bypassed on preflight (GHSA-9qf2-26p9-2q2q).
- **Fix**: `WebSession.changeSessionId()` on login; authorize in `SecurityWebFilterChain` and handlers, not in route predicates.

### JAVA-19 X.509 principal mapping (WEB-80 · P0)
- **Pitfall**: `x509().subjectPrincipalRegex("CN=(.*?),")` / `SubjectDnX509PrincipalExtractor` let crafted subjects impersonate users (GHSA-293q-567p-wmwq, GHSA-2jrg-rf5x-568g).
- **Fix**: `SubjectX500PrincipalExtractor`; map on the full certificate (issuer + serial or SAN) from a single trusted CA; anchor any regex.

### JAVA-20 SSRF checks with a different URL parser (WEB-37 · P1)
- **Pitfall**: Allowlists validating with `UriComponentsBuilder`/`URI` while `RestTemplate`/`WebClient`/another client parses the host differently (GHSA-7m2p-62gw-p8qq, WEB-100).
- **Fix**: Validate the exact `URI` instance passed to the client, then check the resolved IP at connect time (custom `DnsResolver`/socket factory).

### JAVA-21 Escaping helpers and headers (WEB-29 · P1)
- **Pitfall**: `JavaScriptUtils.javaScriptEscape` for values in inline `<script>` and JSP form tags (GHSA-3chg-m5w7-qfv5, GHSA-957g-f97v-vppc); assuming `headers()` config means headers are sent (GHSA-mf92-479x-3373).
- **Fix**: JSON-encode into a `data-` attribute and read it from script; verify CSP and other headers in a real response.

### JAVA-22 Login timing and one-time tokens (WEB-16/49 · P2)
- **Pitfall**: Custom `UserDetailsService`/`DaoAuthenticationProvider` paths that throw different exceptions or skip the password hash for unknown users (GHSA-vqxh-445g-37fc, GHSA-vxf7-qj7q-83fh); one-time-token/magic-link consumption that checks then deletes (GHSA-x2wq-9x2f-fhj7).
- **Fix**: Same exception and a dummy hash for unknown users; consume tokens atomically (`DELETE … RETURNING` or a conditional update).

Source: affaan-m/ECC@b38be6a7 skills/springboot-security, skills/quarkus-security; Spring Security reference docs (Authorization / CSRF / CORS); OWASP XXE Prevention Cheat Sheet; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization; GitHub Advisory Database Spring/Jackson/Thymeleaf advisories 2024-11..2026-10 (ids inline).

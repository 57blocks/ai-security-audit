# Java / Spring Boot (with Quarkus notes) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### JAVA-01 Overly broad `permitAll` and rule order (WEB-05 · P0)
- **Pitfall**: `.requestMatchers("/api/**").permitAll()` placed before specific rules (first match wins); no trailing `.anyRequest().authenticated()`; before Spring Security 6, path-matching differences between `antMatchers` and MVC (`/admin` vs `/admin/`).
- **Fix**: Specific rules first, `anyRequest().authenticated()` last; use `requestMatchers` + method-level `@PreAuthorize`.

### JAVA-02 `@PreAuthorize` checks role but not ownership (WEB-02 · P0)
- **Pitfall**: `@PreAuthorize("hasRole('USER')") getOrder(@PathVariable Long id)` lets any user read others' orders.
- **Fix**: `repo.findByIdAndOwnerId(id, currentUserId)`, or `@PostAuthorize("returnObject.ownerId == authentication.principal.id")`.

### JAVA-03 Concatenation in JPA native queries and `@Query` (WEB-20 · P0)
- **Pitfall**: `em.createNativeQuery("... WHERE name = '" + name + "'")`; `JdbcTemplate.query("..." + x)`; `Sort.by(userInput)` used in a native query; MyBatis `${}`.
- **Fix**: Named parameters `:name` / `?1`; MyBatis `#{}`; allowlist sort fields.

### JAVA-04 Binding entities directly (WEB-04 · P1)
- **Pitfall**: `@RequestBody User user` followed by `repo.save(user)`; the client can set `role`, `id` (overwriting another record).
- **Fix**: Use a request DTO (record) + `@Valid`, mapped to the entity by hand.

### JAVA-05 CSRF disabled while still using sessions (WEB-34 · P1)
- **Pitfall**: Tutorial-style `http.csrf().disable()` while authentication is still the `JSESSIONID` cookie.
- **Fix**: Only disable for pure JWT bearer auth; otherwise use `CookieCsrfTokenRepository.withHttpOnlyFalse()` with frontend support.

### JAVA-06 Wildcard CORS + credentials (WEB-35 · P1)
- **Pitfall**: `allowedOriginPatterns("*")` + `allowCredentials(true)`; `@CrossOrigin` allows all origins by default.
- **Fix**: `allowedOrigins("https://app.example.com")`; a global `CorsConfigurationSource`, removing scattered `@CrossOrigin`.

### JAVA-07 Actuator fully exposed (WEB-43 · P0)
- **Pitfall**: `management.endpoints.web.exposure.include=*` exposes `/actuator/env`, `/heapdump` (secrets in memory), `/loggers`, `/gateway` (SpEL RCE in older versions).
- **Fix**: Expose only `health,info`; a separate, internal-only management port; put Actuator behind authentication.

### JAVA-08 JWT library misuse (WEB-08/09 · P0)
- **Pitfall**: jjwt `parseUnsecuredClaims` / older `parser().parse()` accepts unsigned tokens; auth0 java-jwt only calls `JWT.decode()`; `Keys.hmacShaKeyFor("secret".getBytes())`.
- **Fix**: `Jwts.parser().verifyWith(key).requireIssuer(ISS).build().parseSignedClaims(t)`; or Spring Security `oauth2ResourceServer().jwt()` with issuer-uri configured.

### JAVA-09 Deserialization (WEB-41 · P0)
- **Pitfall**: `ObjectInputStream.readObject()` on request/Redis/MQ data; Jackson `activateDefaultTyping` or `@JsonTypeInfo(use = Id.CLASS)`; XStream, SnakeYAML `new Yaml().load()` (SnakeYAML < 2.0 can construct arbitrary classes by default).
- **Fix**: JSON + concrete types; `ObjectInputFilter` allowlist; SnakeYAML 2.x or `SafeConstructor`.

### JAVA-10 SpEL / expression injection (WEB-25 · P0)
- **Pitfall**: `parser.parseExpression(userInput).getValue(new StandardEvaluationContext())`; a Thymeleaf view name from the user (`return "user/" + lang;`) can trigger preprocessing expressions.
- **Fix**: `SimpleEvaluationContext.forReadOnlyDataBinding()`; allowlist view names and never concatenate user input into the return value.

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

Source: affaan-m/ECC@b38be6a7 skills/springboot-security, skills/quarkus-security; Spring Security reference docs (Authorization / CSRF / CORS); OWASP XXE Prevention Cheat Sheet; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization.

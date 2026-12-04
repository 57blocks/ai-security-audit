# Spring (Boot 3, Security 6, JPA) secure patterns

Pairs with the web cards: read the card first, then its section here. Lambda DSL only; Kotlin uses the same beans.

## access
An explicit filter chain: specific rules first, `anyRequest().authenticated()` last; method security on for per-action checks.
```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class SecurityConfig {
  @Bean
  SecurityFilterChain api(HttpSecurity http) throws Exception {
    http
      .authorizeHttpRequests(a -> a
        .requestMatchers(HttpMethod.GET, "/actuator/health").permitAll()   // public: load-balancer probe
        .requestMatchers("/api/admin/**").hasRole("ADMIN")
        .anyRequest().authenticated())
      .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
      .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
      .csrf(c -> c.disable());           // only because auth is a bearer header, never a cookie
    return http.build();
  }
}
```
Ownership in the repository query, not after it:
```java
interface OrderRepository extends JpaRepository<Order, Long> {
  Optional<Order> findByIdAndTenantId(Long id, String tenantId);
  Optional<Order> findByIdAndTenantIdAndOwnerId(Long id, String tenantId, String ownerId);
}

@GetMapping("/api/orders/{id}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
OrderView get(@PathVariable Long id, @AuthenticationPrincipal Jwt jwt) {
  String tenant = jwt.getClaimAsString("tid");
  boolean admin = jwt.getClaimAsStringList("roles") != null && jwt.getClaimAsStringList("roles").contains("admin");
  Optional<Order> o = admin
      ? orders.findByIdAndTenantId(id, tenant)
      : orders.findByIdAndTenantIdAndOwnerId(id, tenant, jwt.getSubject());
  return o.map(OrderView::from).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```
Put this in a service method that every controller, listener and scheduled job calls, so the scope lives in one place.

Pitfalls
- `requestMatchers("/api/**").permitAll()` before specific rules, no trailing `anyRequest().authenticated()`, relying on Boot's default chain (JAVA-01).
- `@PreAuthorize("hasRole('USER')")` with `findById(id)` (JAVA-02).
- `@PreAuthorize` on private methods, generic super-types or called through `this.`; `@EnableMethodSecurity` missing (JAVA-15).
- WebFlux route predicates used as access control (JAVA-18).

## input
```java
public record CreateOrderRequest(
    @NotNull @Positive Long itemId,
    @Min(1) @Max(100) int quantity,
    @Size(max = 500) String note) {}          // no price, ownerId, tenantId, status

@PostMapping("/api/orders")
ResponseEntity<OrderView> create(@Valid @RequestBody CreateOrderRequest req, @AuthenticationPrincipal Jwt jwt) {
  Order o = new Order();
  o.setItemId(req.itemId());
  o.setQuantity(req.quantity());
  o.setNote(req.note());
  o.setOwnerId(jwt.getSubject());
  o.setTenantId(jwt.getClaimAsString("tid"));
  return ResponseEntity.status(HttpStatus.CREATED).body(OrderView.from(orders.save(o)));
}
```
```yaml
spring:
  jackson:
    deserialization:
      fail-on-unknown-properties: true      # Boot defaults this to false
```
Bind URLs, hosts and paths as `String`, validate, then convert.

Pitfalls
- `@RequestBody User user` then `repo.save(user)`; `@JsonIgnore` on entities treated as protection; `setDisallowedFields` (JAVA-04).
- Request JSON bound into `InetAddress`, `URL`, `Path` or `File` fields (JAVA-09).

## query
```java
@Query("select o from Order o where o.tenantId = :tenant and o.status = :status")
List<Order> findByStatus(@Param("tenant") String tenant, @Param("status") String status);

jdbc.query("SELECT id, total FROM orders WHERE tenant_id = ? AND status = ?", mapper, tenant, status);

// Sort from the request through an allowlist
private static final Map<String, String> SORTS = Map.of("created", "createdAt", "amount", "amountCents");
Sort sort = Sort.by("asc".equals(dir) ? Sort.Direction.ASC : Sort.Direction.DESC,
                    SORTS.getOrDefault(sortKey, "createdAt"));
Page<Order> page = orders.findByTenantId(tenant, PageRequest.of(pageNo, Math.min(size, 100), sort));
```
MyBatis: `#{}` only, never `${}` for values; a column name chosen by the user goes through the same allowlist.

Pitfalls
- `createNativeQuery("... '" + name + "'")`, `JdbcTemplate.query("..." + x)`, `Sort.by(userInput)` in a native query, MyBatis `${}` (JAVA-03).

## auth
```java
@Bean PasswordEncoder passwordEncoder() { return PasswordEncoderFactories.createDelegatingPasswordEncoder(); }
```
```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://login.example.com/
          audiences: api://orders
```
Hand-parsed JWT (jjwt 0.12):
```java
Claims c = Jwts.parser().verifyWith(key).requireIssuer(ISS).requireAudience(AUD)
    .build().parseSignedClaims(token).getPayload();
```
- Form login with sessions keeps Spring's default session-fixation protection (new id on login) and `logout()` invalidates the session.
- `UserDetailsService` throws the same exception for unknown user and bad password; one-time tokens are consumed with a single conditional update or delete.

Pitfalls
- `parseUnsecuredClaims`, `JWT.decode()`, `Keys.hmacShaKeyFor("secret".getBytes())` (JAVA-08).
- `NoOpPasswordEncoder`, MD5/SHA-256 hashing (JAVA-12).
- X.509 `subjectPrincipalRegex("CN=(.*?),")` (JAVA-19).
- Different errors or skipped hashing for unknown users; check-then-delete token consumption (JAVA-22).
- WebFlux login without `changeSessionId()` (JAVA-18).

## outbound
```java
HttpClient jdk = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
RestClient client = RestClient.builder().requestFactory(new JdkClientHttpRequestFactory(jdk)).build();

URI uri = URI.create(input);
if (!"https".equals(uri.getScheme()) || uri.getHost() == null) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
for (InetAddress a : InetAddress.getAllByName(uri.getHost())) {
  if (a.isAnyLocalAddress() || a.isLoopbackAddress() || a.isLinkLocalAddress() || a.isSiteLocalAddress() || a.isMulticastAddress())
    throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
}
String body = client.get().uri(uri).retrieve().body(String.class);   // the same URI instance that was checked
```
`InetAddress` flags miss CGNAT (`100.64.0.0/10`) and IPv6 ULA (`fc00::/7`); add explicit range checks, and where rebinding matters resolve once and connect to the checked address (Apache HttpClient 5 custom `DnsResolver`).

Post-login redirects: keep the default `HttpSessionRequestCache`; a `?next=` value is accepted only as a relative path starting with a single `/`.

Pitfalls
- Validating with `UriComponentsBuilder` while the client parses the host differently (JAVA-20).
- `return "redirect:" + param`; `CookieRequestCache` as the post-login target (JAVA-17).

## files
```java
@GetMapping("/api/files/{id}")
ResponseEntity<Resource> download(@PathVariable UUID id, @AuthenticationPrincipal Jwt jwt) {
  StoredFile f = files.findByIdAndTenantId(id, jwt.getClaimAsString("tid"))
      .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
  Path p = privateRoot.resolve(f.getStorageKey()).normalize();
  if (!p.startsWith(privateRoot)) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
  return ResponseEntity.ok()
      .contentType(MediaType.APPLICATION_OCTET_STREAM)
      .header(HttpHeaders.CONTENT_DISPOSITION,
              ContentDisposition.attachment().filename(f.getName(), StandardCharsets.UTF_8).build().toString())
      .header("X-Content-Type-Options", "nosniff")
      .body(new FileSystemResource(p));
}

@PostMapping(path = "/api/avatars", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
void upload(@RequestParam("file") MultipartFile file) throws IOException {
  String type = new Tika().detect(file.getInputStream());          // magic bytes, not getContentType()
  if (!Set.of("image/png", "image/jpeg").contains(type)) throw new ResponseStatusException(HttpStatus.UNSUPPORTED_MEDIA_TYPE);
  String key = UUID.randomUUID().toString();
  Files.copy(file.getInputStream(), privateRoot.resolve(key));     // never getOriginalFilename() as a path
}
```
```yaml
spring.servlet.multipart.max-file-size: 5MB
spring.servlet.multipart.max-request-size: 6MB
```
`privateRoot` is `Path.of(...).toAbsolutePath().normalize()`, computed once at startup.

Pitfalls
- `addResourceLocations("file:...")`, `RouterFunctions.resources` on a filesystem directory holding user files (JAVA-16).
- `getOriginalFilename()` joined into a path (WEB-38); uploads stored under a static resource location (WEB-39).

## money
```java
interface WalletRepository extends JpaRepository<Wallet, Long> {
  @Modifying
  @Query("update Wallet w set w.balanceCents = w.balanceCents - :amt where w.userId = :user and w.balanceCents >= :amt")
  int debit(@Param("user") String user, @Param("amt") long amt);
}

@Transactional
public Order checkout(String userId, CreateOrderRequest req) {
  Item item = items.findById(req.itemId()).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
  long total = Math.multiplyExact(item.getPriceCents(), req.quantity());   // price from the database
  if (wallets.debit(userId, total) != 1) throw new ResponseStatusException(HttpStatus.CONFLICT, "insufficient_funds");
  return orders.save(Order.of(userId, item, req.quantity(), total));
}

@PostMapping("/webhooks/stripe")
ResponseEntity<Void> webhook(@RequestBody String payload, @RequestHeader("Stripe-Signature") String sig) {
  Event event;
  try { event = Webhook.constructEvent(payload, sig, webhookSecret); }
  catch (SignatureVerificationException e) { return ResponseEntity.badRequest().build(); }
  if (processedEvents.insertIfAbsent(event.getId())) handle(event);   // unique key on event id
  return ResponseEntity.ok().build();
}
```
Use `long` minor units or `BigDecimal` with an explicit scale; `@Version` for optimistic locking on entities edited concurrently.

Pitfalls
- Amount or price taken from the request DTO (WEB-48); `findById` → check → `save` on a balance without locking (WEB-49).
- Webhook without signature verification or idempotency (WEB-50, WEB-51); `double` for money and unchecked overflow (WEB-53).

## browser
Cookie sessions keep CSRF on; SPA reads the token cookie:
```java
http
  .csrf(c -> c
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler()))
  .cors(Customizer.withDefaults())
  .headers(h -> h
    .contentSecurityPolicy(csp -> csp.policyDirectives("default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"))
    .frameOptions(f -> f.deny()));

@Bean
CorsConfigurationSource corsConfigurationSource() {
  CorsConfiguration c = new CorsConfiguration();
  c.setAllowedOrigins(List.of("https://app.example.com"));
  c.setAllowedMethods(List.of("GET", "POST", "PATCH", "DELETE"));
  c.setAllowedHeaders(List.of("Content-Type", "X-XSRF-TOKEN"));
  c.setAllowCredentials(true);
  UrlBasedCorsConfigurationSource s = new UrlBasedCorsConfigurationSource();
  s.registerCorsConfiguration("/api/**", c);
  return s;
}
```
```yaml
server.servlet.session.cookie:
  secure: true
  http-only: true
  same-site: lax
```
Thymeleaf: `th:text` (escaped), not `th:utext`, for user data; values for scripts go into a `data-` attribute as JSON. Follow the Spring Security "Single-Page Applications" CSRF guide if the token cookie must exist before the first POST.

Pitfalls
- `csrf(c -> c.disable())` while authentication is still the `JSESSIONID` cookie (JAVA-05).
- `allowedOriginPatterns("*")` with credentials; scattered `@CrossOrigin` (JAVA-06).
- `JavaScriptUtils.javaScriptEscape` for inline script values; assuming headers are sent without checking a response (JAVA-21).

## interpreters
```java
// SpEL over user input: read-only context only
Expression e = parser.parseExpression(fieldPath);
Object v = e.getValue(SimpleEvaluationContext.forReadOnlyDataBinding().build(), target);

// XML
DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
f.setXIncludeAware(false);
f.setExpandEntityReferences(false);

// YAML (SnakeYAML 2.x)
Yaml yaml = new Yaml(new SafeConstructor(new LoaderOptions()));

// Processes: argument list, no shell
new ProcessBuilder("convert", "--", in.toString(), out.toString()).redirectErrorStream(true).start();
```
View names are constants or come from an allowlist map; JSON goes into concrete DTO types, never `activateDefaultTyping` or `@JsonTypeInfo(use = Id.CLASS)`; no `ObjectInputStream` on data from outside.

Pitfalls
- `ObjectInputStream.readObject()`, Jackson default typing, `new Yaml().load()` (JAVA-09).
- `parseExpression(userInput)` with `StandardEvaluationContext`; view names built from input (`"user/" + lang`) (JAVA-10).
- `DocumentBuilderFactory.newInstance()` with defaults (JAVA-11).

## config
```yaml
spring:
  datasource:
    password: ${DB_PASSWORD}             # no default value after the colon
management:
  server:
    port: 9090                           # internal-only port
  endpoints:
    web:
      exposure:
        include: health,info
server:
  error:
    include-stacktrace: never
    include-message: never
```
```java
@RestControllerAdvice
class ErrorAdvice {
  private static final Logger log = LoggerFactory.getLogger(ErrorAdvice.class);
  @ExceptionHandler(Exception.class)
  ResponseEntity<Map<String, String>> unhandled(Exception e) {
    log.error("unhandled", e);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(Map.of("error", "internal_error"));
  }
}
```
Keep `ResponseStatusException` and validation errors mapped to their own 4xx handlers so this one only sees unexpected failures.

Pitfalls
- `management.endpoints.web.exposure.include=*` exposing `env`, `heapdump`, `gateway` (JAVA-07).
- `spring.datasource.password: P@ssw0rd`, `jwt.secret:` in committed config (JAVA-13).

# .NET / ASP.NET Core (with legacy ASP.NET notes) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### NET-01 `[AllowAnonymous]` overrides and no fallback policy (WEB-127 · P1)
- **Pitfall**: Controllers or Minimal API endpoints with no `[Authorize]`/`RequireAuthorization()` and no `FallbackPolicy`, so every new endpoint ships public; `[AllowAnonymous]` on a controller or base class silently wins over `[Authorize]` on its actions (it bypasses all authorization, at any level); `app.UseAuthorization()` placed before `UseRouting()` or missing, so attributes are never evaluated.
- **Fix**: `options.FallbackPolicy = new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build()`; grep every `[AllowAnonymous]` and `AllowAnonymous()`; keep `UseRouting → UseAuthentication → UseAuthorization → Map*` order.

### NET-02 Role check without resource-based authorization (WEB-02 · P1)
- **Pitfall**: `[Authorize(Roles = "User")] Get(int id) => _db.Orders.Find(id)` returns any user's order; policies only look at claims, never at the loaded document.
- **Fix**: Scope the query (`_db.Orders.Where(o => o.Id == id && o.OwnerId == userId)`) or call `IAuthorizationService.AuthorizeAsync(User, order, "OrderOwner")` with an `AuthorizationHandler<TRequirement, Order>` after loading.

### NET-03 Model binding overposting (WEB-04 · P1)
- **Pitfall**: Action parameters typed as the EF entity (`Update(User user)` → `_db.Update(user)`) bind `IsAdmin`, `TenantId`, `Id`; `TryUpdateModelAsync(entity)` without an include list; `[Bind]` used on edit actions where missing fields get nulled.
- **Fix**: Input DTOs/records with only editable fields, mapped by hand; `TryUpdateModelAsync(entity, "", e => e.Name, e => e.Email)`; never bind `Id`/owner fields from the body.

### NET-04 EF Core raw SQL with interpolation or concatenation (WEB-20 · P0)
- **Pitfall**: `FromSqlRaw($"SELECT ... WHERE Name = '{name}'")` / `ExecuteSqlRaw("..." + id)` — the `Raw` overloads take a plain string, so interpolation is concatenation; `SqlCommand` text built by `+`; `OrderBy(sortString)` via System.Linq.Dynamic.Core with user expressions (before 1.3.0 arbitrary method calls were allowed, CVE-2023-32571).
- **Fix**: `FromSql($"...{name}")` / `FromSqlInterpolated` / `ExecuteSql` (parameterized), or `FromSqlRaw("... {0}", name)` / `SqlParameter`; allowlist sort columns.

### NET-05 Razor and Blazor raw HTML (WEB-29 · P1)
- **Pitfall**: `@Html.Raw(Model.Bio)`, `new HtmlString(userText)`, `(MarkupString)comment` in Blazor; user data written into `<script>` blocks with only HTML encoding; Markdown rendered to HTML then `Html.Raw`.
- **Fix**: Let Razor encode by default; sanitize rich text with an allowlist sanitizer (e.g. HtmlSanitizer) before `Html.Raw`; use `JavaScriptEncoder`/`Json.Serialize` for script context.

### NET-06 Antiforgery gaps with cookie authentication (WEB-34 · P1)
- **Pitfall**: MVC controllers (not Razor Pages) with cookie auth and no `[ValidateAntiForgeryToken]`/global `AutoValidateAntiforgeryTokenAttribute`; `[IgnoreAntiforgeryToken]` on state-changing actions; Minimal API form endpoints with `.DisableAntiforgery()` or no `app.UseAntiforgery()`; JSON endpoints assumed safe while the cookie still authenticates.
- **Fix**: Add `AutoValidateAntiforgeryTokenAttribute` as a global filter; `SameSite=Lax/Strict` on the auth cookie; for SPAs send the token via header (`IAntiforgery` + `X-XSRF-TOKEN`).

### NET-07 CORS policy trusting any origin (WEB-35 · P1)
- **Pitfall**: `AllowAnyOrigin().AllowCredentials()` throws, so code switches to `SetIsOriginAllowed(_ => true).AllowCredentials()`, which reflects every origin; `SetIsOriginAllowedToAllowWildcardSubdomains()` with `https://*.example.com` when user subdomains exist; `origin.Contains("example.com")` checks.
- **Fix**: `WithOrigins("https://app.example.com")` exact list; credentials only for those; review custom `SetIsOriginAllowed` predicates for suffix/contains matching.

### NET-08 Identity reset and confirmation mail goes to the request address (WEB-15 · P0)
- **Pitfall**: Custom forgot-password/confirm flows that look up the user and then `SendEmailAsync(model.Email, link)` — the request address, not the stored one (GHSA-x3vp-85cm-q97r); token generated for one user but `ResetPasswordAsync` looked up by a different request field; change-email that updates `Email` before confirming.
- **Fix**: Send only to `user.Email` from the store; reset by the same user object the token was issued for; use `GenerateChangeEmailTokenAsync`/`ChangeEmailAsync` for address changes; patch per the advisory.

### NET-09 Identity lockout disabled and enumeration (WEB-16 · P2)
- **Pitfall**: `PasswordSignInAsync(..., lockoutOnFailure: false)` (the scaffold default) leaves no brute-force limit; `Lockout.AllowedForNewUsers = false`; forgot-password and register endpoints returning "user not found"; 2FA `TwoFactorSignInAsync` without lockout.
- **Fix**: `lockoutOnFailure: true`, sensible `MaxFailedAccessAttempts`/`DefaultLockoutTimeSpan`; uniform responses; rate limit with `AddRateLimiter` on auth endpoints.

### NET-10 `RefreshSignInAsync` and stale security stamps (WEB-83 · P1)
- **Pitfall**: `RefreshSignInAsync(user)` where `user` came from a request id or a lookup other than the signed-in principal (EoP, GHSA-2865-hh9g-w894, CVE-2025-24070; fixed in 8.0.14 / 9.0.3 and Microsoft.AspNetCore.Identity 2.3.1); password/role changes without `UpdateSecurityStampAsync`, so other cookies stay valid until `SecurityStampValidatorOptions.ValidationInterval` (30 min default).
- **Fix**: Only `RefreshSignInAsync(await _userManager.GetUserAsync(User))`; call `UpdateSecurityStampAsync` on password, 2FA and role changes and shorten the validation interval for admin roles.

### NET-11 JWT bearer validation parameters (WEB-08/11 · P0/P2)
- **Pitfall**: `TokenValidationParameters { ValidateIssuer = false, ValidateAudience = false, ValidateLifetime = false }`; `RequireSignedTokens = false` or a custom `SignatureValidator` that returns the parsed token unverified; `IssuerSigningKeyResolver` fetching keys from the token's `jku`/`kid` URL; `RequireHttpsMetadata = false` in production; hand-rolled `JwtSecurityTokenHandler.ReadJwtToken` (decode only) used for auth.
- **Fix**: Validate issuer, audience, lifetime and signing key; pin `ValidAlgorithms`; keys only from configured `Authority` metadata; small `ClockSkew`; never use `ReadJwtToken` for decisions.

### NET-12 Data Protection keys (WEB-108 · P0)
- **Pitfall**: Key ring persisted to an ephemeral container path (keys rotate per restart, and teams then "fix" it by committing a key XML); key directory shared across apps without `SetApplicationName` isolation, or shared on purpose with a less trusted app; keys unencrypted at rest on a shared volume. Whoever has the keys can mint auth cookies and antiforgery/TempData payloads.
- **Fix**: `PersistKeysTo*` on protected storage (blob/Key Vault/Redis with ACLs) + `ProtectKeysWith*`; distinct application names per trust boundary; never commit key XML; rotate after exposure.

### NET-13 ViewState and `machineKey` in legacy ASP.NET (WEB-108 · P0)
- **Pitfall**: `<machineKey validationKey=... decryptionKey=...>` committed in `web.config` or copied from a sample (known public keys are actively exploited for ViewState deserialization RCE); `enableViewStateMac="false"`; `ViewStateEncryptionMode="Never"` with sensitive state; no `ViewStateUserKey` (ViewState CSRF).
- **Fix**: Generate unique keys per deployment and keep them out of source; keep ViewState MAC on (forced since 4.5.2); set `ViewStateUserKey = Session.SessionID`; rotate keys if they were ever public.

### NET-14 Dangerous .NET deserializers (WEB-41 · P0)
- **Pitfall**: `BinaryFormatter`, `SoapFormatter`, `NetDataContractSerializer`, `LosFormatter`/`ObjectStateFormatter` on any data an attacker can influence (cookies, uploads, cache, queues); Json.NET `TypeNameHandling` other than `None` (including `Auto`) without a strict `SerializationBinder`; `JavaScriptSerializer(new SimpleTypeResolver())`; `DataContractSerializer` with user-supplied known types.
- **Fix**: `System.Text.Json` or Json.NET with `TypeNameHandling.None`; for polymorphism use `[JsonDerivedType]` allowlists; remove `BinaryFormatter` (obsolete SYSLIB0011, removed from the runtime in .NET 9).

### NET-15 XML parsing with DTDs and XSLT scripts (WEB-27 · P1)
- **Pitfall**: `XmlDocument` with `XmlResolver = new XmlUrlResolver()`, or on .NET Framework before 4.5.2 where the default resolver was active; `XmlTextReader` (`DtdProcessing.Parse` default on Framework); `XmlReaderSettings { DtdProcessing = Parse }`; `XslCompiledTransform` with `XsltSettings.TrustedXslt`/`EnableScript` on user stylesheets.
- **Fix**: `XmlReader.Create` with `DtdProcessing.Prohibit` and `XmlResolver = null`; `XsltSettings.Default` and a null resolver; never accept user XSLT.

### NET-16 `Process.Start` with user input (WEB-23 · P0)
- **Pitfall**: `Process.Start("cmd.exe", "/c convert " + file)` or `/bin/sh -c`; `ProcessStartInfo.Arguments` built by interpolation (the target program re-parses the string); `UseShellExecute = true` with user-chosen `FileName` (opens URLs/documents with the registered handler).
- **Fix**: Fixed executable, `ProcessStartInfo.ArgumentList.Add(arg)` per argument, `UseShellExecute = false`, values after `--`; allowlist inputs; prefer a library over a CLI.

### NET-17 Blazor `[Authorize]` as UI gating only (WEB-05 · P1)
- **Pitfall**: `@attribute [Authorize]` / `<AuthorizeView>` on routable components treated as the security boundary while the services, API controllers or Blazor Server event handlers they call do no checks; WASM code (including "admin" role checks) runs on the client; `AuthorizeRouteView` could act on a stale async result (GHSA-494h-xx7x-5frh — check the advisory for fixed versions).
- **Fix**: Authorize in every API endpoint and in injected services used by Blazor Server components (`AuthenticationStateProvider` + policy check per operation); treat component authorization as navigation only.

### NET-18 Kestrel request smuggling version gate (WEB-62 · P1)
- **Pitfall**: Kestrel behind a proxy on versions affected by CVE-2025-55315 (GHSA-5rrx-jjjq-q2r5, chunk-extension parsing; fixed in 8.0.21 / 9.0.10 and Kestrel.Core 2.3.6) or the later GHSA-rv87-ccxw-8ggf / GHSA-fpq8-4vhr-rcxx (check the advisories for fixed versions); apps parsing `Request.BodyReader`/trailers manually or relying on the front proxy for auth path rules.
- **Fix**: Patch the runtime/shared framework (self-contained apps must be rebuilt); keep auth decisions inside the app, not only at the proxy; have the proxy normalize or reject ambiguous framing.

### NET-19 SignalR hub authorization (WEB-36 · P1)
- **Pitfall**: Hubs without `[Authorize]` (no fallback policy reaches them unless configured); per-method checks missing on admin hub methods; `Groups.AddToGroupAsync(Context.ConnectionId, groupNameFromClient)` lets any user join another tenant's group; user id taken from a method argument instead of `Context.UserIdentifier`; `access_token` query string logged by proxies.
- **Fix**: `[Authorize]` on the hub plus `[Authorize(Policy=...)]` on sensitive methods; check membership before joining groups; derive identity from `Context.User`; strip `access_token` from logs; exact CORS origins for the hub.

### NET-20 Forwarded headers middleware trusting everyone (WEB-18 · P1)
- **Pitfall**: `ForwardedHeadersOptions` with `KnownNetworks.Clear(); KnownProxies.Clear();` (trusts any client's `X-Forwarded-For/Proto/Host`); `ForwardLimit = null`; `X-Forwarded-Host` forwarded then used for reset links or `AllowedHosts` left as `*`; `UseForwardedHeaders` placed after authentication or HTTPS redirection.
- **Fix**: List the real proxies in `KnownProxies`/`KnownNetworks` (`KnownIPNetworks` on .NET 10), forward only the headers you need, set `AllowedHosts`; call `UseForwardedHeaders` first.

### NET-21 SOAP/WSDL client proxies with user-supplied URLs (WEB-37 · P1)
- **Pitfall**: `new ServiceClient(binding, new EndpointAddress(userUrl))`, `SoapHttpClientProtocol.Url = userUrl`, or a proxy generated at runtime from a user-supplied WSDL (`ServiceDescriptionImporter`) — SSRF, and on .NET Framework the HTTP client protocol base also accepts non-HTTP schemes such as `file:`, turning a SOAP call into a file write.
- **Fix**: Never generate proxies from user WSDL; allowlist endpoint hosts and require `https`; validate the scheme yourself before assigning `Url`; apply the normal SSRF egress controls.

### NET-22 Return URLs and file paths (WEB-17/38 · P2/P0)
- **Pitfall**: `return Redirect(returnUrl)` after login; `Url.IsLocalUrl` skipped in custom handlers; `Path.Combine(root, userName)` — a rooted second argument (`/etc/x`, `C:\x`) discards `root`; `PhysicalFile(path)` with user path segments.
- **Fix**: `LocalRedirect(returnUrl)` or `Url.IsLocalUrl` check; `Path.GetFullPath(Path.Combine(root, name))` then verify it starts with the root plus separator; serve user files by id lookup.

Source: Microsoft Learn ASP.NET Core docs (Authorization fallback policy and resource-based authorization, Overposting, Antiforgery, CORS, Identity configuration, JWT bearer, Data Protection key management, Forwarded Headers Middleware, SignalR authentication, Blazor authorization); EF Core raw SQL docs; BinaryFormatter migration guide; OWASP XXE Prevention Cheat Sheet (.NET section); semgrep .NET deserialization and `TokenValidationParameters` rules; GHSA ids cited inline.

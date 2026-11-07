# PHP / Laravel pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### PHP-01 `$guarded = []` and `fill($request->all())` (WEB-04 · P0/P1)
- **Pitfall**: Setting `protected $guarded = [];` for convenience, then `User::create($request->all())` / `$user->update($request->all())`; the client can write `is_admin`, `balance`.
- **Fix**: An explicit `$fillable`; use `$request->validated()` or `$request->safe()->only([...])`.

### PHP-02 Concatenation in `DB::raw` / `whereRaw` / `orderByRaw` (WEB-20/21 · P0)
- **Pitfall**: `whereRaw("name = '$name'")`, `DB::select("... $id")`, `orderBy($request->sort)` (column names are not escaped).
- **Fix**: `whereRaw('name = ?', [$name])`; allowlist sorting with `in_array($sort, ['created_at','name'], true)`.

### PHP-03 Blade `{!! !!}` (WEB-29 · P1)
- **Pitfall**: `{!! $post->body !!}` outputs user rich text; `@php echo $x @endphp`.
- **Fix**: Default to `{{ }}`; for rich text, run HTMLPurifier (`mews/purifier`) first, then `{!! !!}`.

### PHP-04 `APP_DEBUG=true` and Ignition (WEB-43 · P0)
- **Pitfall**: Debug enabled in production exposes environment variables and stack traces; older Ignition (< 2.5.2) has an RCE (CVE-2021-3129).
- **Fix**: In production `APP_DEBUG=false`, `APP_ENV=production`; upgrade `spatie/laravel-ignition` and do not install dev dependencies in production (`composer install --no-dev`).

### PHP-05 `APP_KEY` leak / committed `.env` (WEB-42 · P0)
- **Pitfall**: `.env` committed or reachable over the web (webroot misconfigured to the project root instead of `public/`); a leaked `APP_KEY` lets attackers forge encrypted cookies and, on older versions, trigger deserialization RCE.
- **Fix**: Point the web root only at `public/`; never commit `.env`; after a leak, run `php artisan key:generate` and rotate.

### PHP-06 Policy / Gate not called (WEB-02 · P0)
- **Pitfall**: Route model binding `Route::get('/orders/{order}', ...)` fetches the object automatically, but the controller has no `$this->authorize('view', $order)`; resource controllers without `authorizeResource`.
- **Fix**: `Gate::authorize('view', $order)` in every controller method; or `->can('view', 'order')` on the route; use `$request->user()->orders()` for lists.

### PHP-07 Too many CSRF exceptions (WEB-34 · P1)
- **Pitfall**: `VerifyCsrfToken::$except = ['*']` or `api/*` while the API actually uses sessions (Sanctum SPA mode).
- **Fix**: Exclude only genuine third-party webhook paths and verify signatures there; Sanctum SPA uses `/sanctum/csrf-cookie`.

### PHP-08 `unserialize` on user data (WEB-41 · P0)
- **Pitfall**: `unserialize($_COOKIE['cart'])`, `unserialize(base64_decode($request->input('state')))`; the `phar://` wrapper triggers deserialization (`file_exists($userPath)`, higher risk on PHP < 8).
- **Fix**: `json_decode`; if necessary `unserialize($s, ['allowed_classes' => false])`; file functions reject paths with a scheme.

### PHP-09 File upload and storage (WEB-39 · P0/P1)
- **Pitfall**: `$file->move(public_path('uploads'), $file->getClientOriginalName())`; only a `mimes:jpg` check while the server executes `.php`; the upload directory becomes executable after `storage:link`.
- **Fix**: `$file->store('avatars', 's3')` or `hashName()`; rule `'file' => 'required|file|mimes:jpg,png|max:2048'`; forbid PHP execution in upload directories.
- **Array uploads**: `files.*` wildcard rules could be bypassed (GHSA-78fx-h6xr-vch4); upgrade Laravel per the advisory and re-check each `UploadedFile` (`$f->isValid()`, extension from `hashName()`/`guessExtension()`) in the loop that stores it.

### PHP-10 Loose comparison and type juggling (WEB-08/19 · P1)
- **Pitfall**: `if ($token == $stored)` (`"0e123" == "0e456"` is true); `in_array($role, $list)` without strict; `strcmp` returns null when passed an array.
- **Fix**: `hash_equals($stored, $token)`; `===`; `in_array($x, $list, true)`. Plain PHP variants: [php-other.md](php-other.md) PHPX-23.

### PHP-11 Command and code execution (WEB-23/25 · P0)
- **Pitfall**: `exec("convert $file")`, `shell_exec`, `system`, backticks; `eval`, `assert($str)`, `preg_replace('/e')`, `create_function`.
- **Fix**: `Symfony\Component\Process\Process(['convert', '--', $in, $out])`; `escapeshellarg` only as a last line of defense; remove dynamic code execution.

### PHP-12 File inclusion (WEB-38 · P0)
- **Pitfall**: `include($_GET['page'] . '.php')`, `view($request->template)`.
- **Fix**: An allowlist mapping; never let users decide the included file or view name.

### PHP-13 Sanctum / Passport tokens (WEB-11/13 · P2)
- **Pitfall**: Personal access tokens never expire (`sanctum.expiration = null`); token abilities are not checked with `tokenCan()`.
- **Fix**: Set `expiration`; check `$request->user()->tokenCan('orders:write')` for sensitive operations.

### PHP-14 Rate limiting (WEB-16/54 · P2; P1 when small-space OTP/reset codes can be brute-forced)
- **Pitfall**: Login, OTP and SMS routes without `throttle`.
- **Fix**: `RateLimiter::for('login', fn ($r) => Limit::perMinute(5)->by($r->input('email').$r->ip()))` + `->middleware('throttle:login')` on the route.

### PHP-15 Policy update/delete reuses the view check (WEB-60 · P1)
- **Pitfall**: `public function update(User $user, Item $item) { return $this->view($user, $item); }`, or update/delete also use the "visible unless private" condition; as a result, any logged-in user who can see an internal/public object can edit or delete it. A test asserting this behavior does not prove the design is safe.
- **Fix**: Check ownership or explicit write sharing separately for update/delete (`$item->user_id === $user->id || $item->editors->contains($user)`); additionally require owner/admin for fields that change ownership, visibility or the sharing list (WEB-60).
  ```php
  public function update(User $user, Item $item): bool { return $item->user_id === $user->id || $item->canBeEditedBy($user); }
  ```
- Source: bench web-2 GHSA-cj8f-h888-m57m.

### PHP-16 Non-string credentials reach token lookups (WEB-101 · P0)
- **Pitfall**: `TokenGuard` (`api_token` driver) and hand-written lookups like `User::where('api_token', $request->input('token'))->first()` accept arrays, integers or booleans from JSON/query input; MySQL type coercion then matches a row without the real token (GHSA-f9x3-7vq9-cph6).
- **Fix**: Upgrade Laravel per the advisory; `is_string($token) && $token !== ''` before any credential query; validate with `'token' => 'required|string'`; store hashed tokens and compare with `hash_equals`.

### PHP-17 `include`/`with()` relationships from the request (WEB-106 · P1; P0 when it reaches hidden or destructive relations)
- **Pitfall**: `Model::with(explode(',', $request->include))`, `$model->load($request->input('include'))`; the client can eager-load any relation (including hidden ones such as `tokens` or admin-only data) or trigger relation methods with side effects (GHSA-5wcm-3v2w-8362).
- **Fix**: Upgrade Laravel per the advisory; allowlist includes per endpoint (`spatie/laravel-query-builder` `allowedIncludes([...])`, or `array_intersect($req, ['author','tags'])`); return through API Resources so hidden fields stay hidden.

### PHP-18 Temporary signed URLs (WEB-57 · P1)
- **Pitfall**: `Storage::temporaryUrl()` on the local disk had path confusion and did not enforce expiry (GHSA-crmm-hgp2-wgrp); `URL::signedRoute` used without `->middleware('signed')` or with parameters (path, user id) outside the signature; `hasValidSignatureWhileIgnoring([...])` ignoring the parameter that selects the file.
- **Fix**: Upgrade; sign the full path and expiry (`temporarySignedRoute` + `signed` middleware); authorize the file owner again in the serving controller.

### PHP-19 `email` rule allows CR/LF into mail headers (WEB-66 · P1)
- **Pitfall**: The default `email` validation rule accepted addresses that injected headers when passed to the mailer (GHSA-5vg9-5847-vvmq); user names/subjects interpolated into `->subject()` or `->from()`.
- **Fix**: Upgrade; use `email:rfc,strict` (or `email:filter`); reject `\r`/`\n` in any header value; send to the stored, verified address rather than the request value.

### PHP-20 `register_argc_argv` switches environment from the URL (WEB-43 · P0)
- **Pitfall**: With `register_argc_argv=On` (default in images without a production `php.ini`), a query string such as `?--env=…` populated `$_SERVER['argv']` and changed the framework environment, enabling debug or other config (GHSA-gv7v-rgg6-548h, CVE-2024-52301).
- **Fix**: Upgrade to a patched release (6.20.45, 7.30.7, 8.83.28, 9.52.17, 10.48.23, 11.31.0 or later); set `register_argc_argv=Off` in the web SAPI `php.ini`; see [php-other.md](php-other.md) PHPX-28.

### PHP-21 Livewire hydration RCE version gate (WEB-55/41 · P0)
- **Pitfall**: Livewire v3 up to 3.6.3 allowed unauthenticated code execution through component property hydration (GHSA-29cq-5w36-x7w3, CVE-2025-54068) when a mounted component is configured as the advisory describes. A version match alone is a P2 upgrade finding; rate it P0 only after tracing a component reachable without login whose public properties and updates match the advisory's preconditions. Public properties typed as objects, models or collections widen what the client can send.
- **Fix**: Upgrade `livewire/livewire` to ≥ 3.6.4; keep public properties scalar; mark IDs and server-owned state `#[Locked]`.

### PHP-22 Livewire actions trust client-sent parameters (WEB-127/02 · P1; P0 for admin actions)
- **Pitfall**: Action arguments and public properties are client-controlled; `#[Authorize]`-style attributes checked a different parameter than the action used when keys were reordered (GHSA-mhf7-xp6r-6qrc); `public function delete($id) { Post::find($id)->delete(); }`.
- **Fix**: Load the model inside the action and call `$this->authorize('delete', $post)` (or `Gate::authorize`) on that object; never rely on `mount()`-time checks for later actions.

Source: affaan-m/ECC@b38be6a7 skills/laravel-security; Laravel official docs (Authorization, CSRF, Eloquent Mass Assignment, Rate Limiting); PHP manual unserialize security warning; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization "PHP Laravel Unserialize". GitHub Security Advisories GHSA-f9x3-7vq9-cph6, GHSA-5wcm-3v2w-8362, GHSA-crmm-hgp2-wgrp, GHSA-5vg9-5847-vvmq, GHSA-78fx-h6xr-vch4, GHSA-gv7v-rgg6-548h, GHSA-29cq-5w36-x7w3, GHSA-mhf7-xp6r-6qrc.

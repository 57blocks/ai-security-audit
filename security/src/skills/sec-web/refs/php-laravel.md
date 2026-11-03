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

### PHP-10 Loose comparison and type juggling (WEB-08/19 · P1)
- **Pitfall**: `if ($token == $stored)` (`"0e123" == "0e456"` is true); `in_array($role, $list)` without strict; `strcmp` returns null when passed an array.
- **Fix**: `hash_equals($stored, $token)`; `===`; `in_array($x, $list, true)`.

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

Source: affaan-m/ECC@b38be6a7 skills/laravel-security; Laravel official docs (Authorization, CSRF, Eloquent Mass Assignment, Rate Limiting); PHP manual unserialize security warning; mukul975/Anthropic-Cybersecurity-Skills@54a79883 exploiting-insecure-deserialization "PHP Laravel Unserialize".

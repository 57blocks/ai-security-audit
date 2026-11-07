# PHP (ThinkPHP / Yii / Symfony / WordPress / plain PHP) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

## ThinkPHP

### PHPX-01 ThinkPHP version gate (WEB-55 · P0)
- **Pitfall**: ThinkPHP 5.0/5.1 has a long history of pre-auth RCE through routing and controller dispatch (CVE-2018-20062; route-check RCE in 5.1 up to 5.1.41 with no patched release listed, GHSA-mrwc-mvr8-9xq5) and the `Request` method/variable override chain; the language-pack include (CVE-2022-47945) affects versions before 6.0.14 when `lang_switch_on` is enabled.
- **Fix**: Read `composer.lock` (`topthink/framework`) and treat any 5.0/5.1 deployment (5.1 ≤ 5.1.41 per GHSA-mrwc-mvr8-9xq5) as P0 until migrated to a maintained 6.x/8.x line; upgrade 6.x to ≥ 6.0.14 or keep the language switch off.

### PHPX-02 Auto and multi-app routing bypass route middleware (WEB-102 · P1; P0 for admin modules)
- **Pitfall**: `url_route_must => false` (5.x) or auto multi-app mode (6.x `think-multi-app`) lets `/module/controller/action` or compatible-mode `?s=` reach controllers that only the defined routes wrapped in auth middleware; an `admin` app is reachable even when no route points to it.
- **Fix**: `url_route_must => true`; list internal apps in `deny_app_list`; put auth in a global/app middleware or a base controller `initialize()`, not only on route groups; in a scaffold, check that the route-whitelist middleware matches the normalized path.

### PHPX-03 Array conditions, `exp` and raw `Db::query` (WEB-106/20 · P0)
- **Pitfall**: `where($request->param())` or `input('id/a')` passed into `where()` lets the client choose the operator (`exp`, `between`, raw expressions); `Db::query("select ... where id=" . request()->param('id'))`, string `where("name='$n'")`, `order(input('sort'))`, and 3.2-style `I()` with array input.
- **Fix**: Pull scalars explicitly (`input('id/d')`, `$request->param('name/s')`) and build conditions in code; `Db::query('... where id = ?', [$id])` / `whereRaw('name = :n', ['n' => $n])`; allowlist sort columns.

### PHPX-04 `{php}` tags and user-editable templates (WEB-24 · P0)
- **Pitfall**: The ThinkPHP template engine runs `{php}...{/php}` and native `<?php` in templates; CMS "theme editor" or "template management" screens and database-stored templates therefore give template authors code execution; `fetch($userTemplateName)` / `display($request->tpl)`.
- **Fix**: `tpl_deny_php => true` in the template config; do not let non-root users edit templates; map template names through an allowlist (see WEB-112).

## Yii 2

### PHPX-05 `render()` with request arrays (WEB-113/112 · P0)
- **Pitfall**: `$this->render('view', Yii::$app->request->get())` or `->post()`: view params are `extract()`ed, and a `_file_` key overwrites the internal variable holding the view path, turning into local file inclusion (GHSA-5vpg-rj7q-qpw2).
- **Fix**: Pass an explicit array (`['model' => $model]`); upgrade Yii past the advisory's fixed version; grep for `render(`/`renderPartial(` whose second argument is a request getter.

### PHPX-06 `Yii::createObject` / `__class` from user arrays (WEB-41/111 · P0)
- **Pitfall**: User-controlled arrays reaching `Yii::createObject()`, `Yii::configure()`, behavior or component config: a `__class` (or `class`) key instantiates an arbitrary class (GHSA-ggwg-cmwp-46r5, exploited in the wild, Yii before 2.0.52).
- **Fix**: Upgrade to ≥ 2.0.52; never pass decoded request JSON/arrays as object configuration; copy only allowlisted scalar keys into config.

### PHPX-07 `cookieValidationKey`, Gii and debug in production (WEB-108/43 · P0)
- **Pitfall**: `request.cookieValidationKey` committed or left at a sample value: signed cookies can be forged, and validated cookie values are unserialized; `yii\gii` / `yii\debug` modules enabled outside `YII_ENV_DEV` or with `allowedIPs` widened to `*`.
- **Fix**: Random key from the environment, rotated after a leak; keep Gii/debug bootstrap inside `if (YII_ENV_DEV)` with `allowedIPs` limited to localhost; `YII_DEBUG=false` in production.

## Symfony

### PHPX-08 `access_control` path parsing (WEB-102 · P0/P1)
- **Pitfall**: `access_control` rules are matched against the path info; requests whose PATH_INFO lacks a leading `/` did not match `^/admin` (GHSA-3rg7-wf37-54rm); unanchored patterns (`path: /admin`) also match `/public/admin-help` while missing encoded variants.
- **Fix**: Upgrade Symfony (check the advisory for the fixed version); anchor patterns `^/admin`; repeat the check in the controller with `#[IsGranted]` or `denyAccessUnlessGranted()` so the firewall map is not the only gate.

### PHPX-09 Method-scoped `#[IsGranted]` and HEAD (WEB-102/127 · P1)
- **Pitfall**: `#[IsGranted('ROLE_ADMIN', methods: ['GET'])]` (also `#[IsSignatureValid]`/`#[IsCsrfTokenValid]`, Symfony 7.4/8.0) was skipped for HEAD, which the GET handler serves (GHSA-6439-2f28-8p8q); verb-scoped rules in general (including `access_control` `methods:`) miss HEAD/OPTIONS or `_method` overrides.
- **Fix**: Do not scope read authorization by method; if you must, list `HEAD` with `GET`; upgrade per the advisory; be wary of `framework.http_method_override: true`.

### PHPX-10 Sub-requests, `failure_forward` and programmatic login skip checks (WEB-93 · P0)
- **Pitfall**: The firewall does not run on sub-requests, so `form_login.failure_forward: true` with a client-supplied `_failure_path` rendered a protected controller unauthenticated (GHSA-6h46-9jf5-q59x); any `forward()`/`render(controller())` to a user-chosen path does the same; `$security->login($user)` skipped the firewall's custom `user_checker`, logging in banned/unverified users (GHSA-jxgr-3v7q-3w9v).
- **Fix**: Keep `failure_forward: false`; never forward to a request-chosen controller or path; authorize inside forwarded controllers; call `$userChecker->checkPreAuth($user)` before `Security::login()` or upgrade past the advisory.

### PHPX-11 X509 and CAS authenticators (WEB-80/18 · P0)
- **Pitfall**: The X509 authenticator extracted the user identifier from the DN with an unanchored regex, so a certificate with a crafted subject could map to another user (GHSA-ph86-p8f6-f9r2); the CAS authenticator built the `service` URL from the `Host` header (GHSA-j8gj-9rm5-4xhx).
- **Fix**: Upgrade; map certificates by full DN or fingerprint from the TLS layer, and only when the proxy strips client-supplied `SSL_CLIENT_*` headers; configure a fixed `service` URL and `trusted_hosts`.

### PHPX-12 Remember-me and OIDC token handler (WEB-82/11 · P1)
- **Pitfall**: Persistent remember-me (`token_provider`) did not check that the stored token's username matched the cookie (GHSA-cg23-qf8f-62rr); the OIDC token handler accepted JWTs missing `aud`/`iss`/`exp` (GHSA-29fc-p6c4-24cg); custom token providers repeat both mistakes.
- **Fix**: Upgrade; custom providers must bind series → user and rotate on use; for OIDC require the claims to be present, not just equal when present (`audience`, `issuers` configured).

### PHPX-13 Webhook bridges that do not verify (WEB-50/125 · P0/P1)
- **Pitfall**: Several Symfony Webhook/RemoteEvent bridges parsed vendor payloads without checking the signature, or let the request choose the HMAC algorithm (GHSA-rrj9-5q2j-4gvr, GHSA-59f3-vp2f-mp9w, GHSA-64hg-93w9-fc35, GHSA-55rj-x2vc-4whq).
- **Fix**: Upgrade; set the bridge `secret`; confirm with a test that a wrongly signed payload is rejected; pin the algorithm in code.

### PHPX-14 `APP_SECRET`, profiler and dev commands in production (WEB-108/43 · P0)
- **Pitfall**: A leaked or default `APP_SECRET` signs `/_fragment` URLs (ESI/fragments) and remember-me/login links, enabling forged requests up to code execution; `APP_ENV=dev` exposes `/_profiler` with env and requests; `server:log` started in a prod container listened on `0.0.0.0` and unserialized input (GHSA-m7v2-7gxm-vc2v).
- **Fix**: Random secret from a vault, rotated after a leak; disable `fragments` unless used; `APP_ENV=prod`, `APP_DEBUG=0`, no `symfony/web-profiler-bundle` or `monolog` dev servers in prod images (`composer install --no-dev`).

### PHPX-15 `NoPrivateNetworkHttpClient` and IPv6 forms (WEB-37 · P1)
- **Pitfall**: `NoPrivateNetworkHttpClient` missed IPv6 transition and embedded-IPv4 forms (IPv4-mapped/compatible, 6to4, NAT64, Teredo) and had earlier resolution gaps (GHSA-38cx-cq6f-5755, GHSA-9c3x-r3wp-mgxm); home-grown PHP deny-lists using `filter_var(..., FILTER_FLAG_NO_PRIV_RANGE)` have the same holes.
- **Fix**: Upgrade; check the IP actually connected to after DNS resolution and on every redirect; restrict outbound traffic at the network layer as well.

### PHPX-16 Twig sandbox is not a boundary (WEB-24 · P0/P1)
- **Pitfall**: Rendering tenant- or user-authored Twig with `SandboxExtension` as the only control: more than a dozen sandbox bypasses and code-injection bugs (`{% use %}` names, `_self`) were fixed in 2024–2026 (GHSA-7p85-w9px-jpjp, GHSA-45vw-wh46-2vx8, GHSA-2q52-x2ff-qgfr and others); `createTemplate($request->get('tpl'))`.
- **Fix**: Do not let untrusted users author Twig; use a logic-less format (Mustache-style placeholders) for user templates; if unavoidable, upgrade Twig and isolate rendering in a process without secrets.

## WordPress plugins and themes

### PHPX-17 `wp_ajax_nopriv_*` and `is_admin()` (WEB-05 · P0/P1)
- **Pitfall**: State-changing handlers registered on `wp_ajax_nopriv_{action}` (anonymous), or on `wp_ajax_{action}` with no capability check (any subscriber); `is_admin()` used as authorization, though it is true for every `admin-ajax.php` request.
- **Fix**: Register `nopriv` only for genuinely public reads; start each handler with `current_user_can('manage_options')` (or the specific capability, with the object ID for `edit_post`); `wp_send_json_error(null, 403)` otherwise.

### PHPX-18 REST routes with `permission_callback => '__return_true'` (WEB-05 · P0/P1)
- **Pitfall**: `register_rest_route()` with `'permission_callback' => '__return_true'` (or a callback checking only `is_user_logged_in()`) on routes that write or return private data.
- **Fix**: A real callback: `fn ($r) => current_user_can('edit_post', (int) $r['id'])`; define `args` with `sanitize_callback`/`validate_callback` and a `type` for each parameter.

### PHPX-19 Nonce is not authorization (WEB-05/34 · P1)
- **Pitfall**: `check_ajax_referer()` / `wp_verify_nonce()` treated as the access check; nonces are CSRF tokens, often printed to every page for every role (including on public pages for `nopriv`), and are reusable for about a day.
- **Fix**: Nonce check and `current_user_can()` in every handler; never infer authorization from having a nonce.

### PHPX-20 `$wpdb` without `prepare` (WEB-20/21 · P0)
- **Pitfall**: `$wpdb->query("... WHERE id = $_POST[id]")`, `get_results("... LIKE '%$s%'")`, user input concatenated into the format string of `$wpdb->prepare()`, `ORDER BY` from `$_GET['orderby']`.
- **Fix**: `$wpdb->prepare('... WHERE id = %d AND name LIKE %s', $id, '%' . $wpdb->esc_like($s) . '%')`; identifiers via `%i` (WP 6.2+) or an allowlist; `esc_sql()` is not a substitute for placeholders.

### PHPX-21 `update_option` / `update_user_meta` from input (WEB-04/61 · P0)
- **Pitfall**: `update_option($_POST['key'], $_POST['value'])` lets the caller set `users_can_register` + `default_role=administrator` or `siteurl`; `update_user_meta($id, $_POST['meta_key'], ...)` can write `wp_capabilities`; `wp_update_user($_POST)` changes `role`.
- **Fix**: Allowlist option and meta keys; prefix plugin keys; never pass request arrays to `wp_update_user`/`wp_insert_user`; capability check plus `sanitize_*` per field.

### PHPX-22 File uploads via `wp_handle_upload` (WEB-39 · P0)
- **Pitfall**: `wp_handle_upload($_FILES['f'], ['test_form' => false, 'mimes' => [...]])` with a widened `mimes` list (`svg`, `html`, `phar`, `php`), `upload_mimes` filters that add types, or `move_uploaded_file` into `wp-content/uploads` with the client name.
- **Fix**: Keep the default MIME map or narrow it; verify with `wp_check_filetype_and_ext()`; sanitize SVG or disallow it; deny PHP execution under `uploads/`; capability check before accepting the file.

## Plain PHP

### PHPX-23 Loose comparison and type juggling (WEB-101 · P1; P0 for auth checks)
- **Pitfall**: `==` on tokens/hashes (`"0e…"` strings compare equal), `switch` (loose), `in_array`/`array_search` without strict, `strcmp($_GET['p'], $pw) == 0` returning `null` for arrays, `json_decode` turning `true`/`0` into non-strings; PHP 8 changed string-to-number comparison, so behavior differs by runtime.
- **Fix**: `hash_equals()` for secrets, `===`, `in_array($x, $list, true)`; check `is_string()` on request values before comparing or querying.

### PHPX-24 `extract`, `parse_str` and variable variables (WEB-113 · P1/P0)
- **Pitfall**: `extract($_REQUEST)` / `extract($_POST)` overwriting `$isAdmin`, `$file`, `$sql`; `parse_str($qs)` without a result argument (removed in PHP 8.0, still in legacy code); `foreach ($_GET as $k => $v) $$k = $v`; `import_request_variables`, `register_globals` emulation.
- **Fix**: Read named keys explicitly; if `extract` is unavoidable use `EXTR_SKIP` with an allowlisted array; `parse_str($qs, $out)`.

### PHPX-25 `include` with user paths and wrappers (WEB-112 · P0)
- **Pitfall**: `include $_GET['page'] . '.php'`, language/theme/template names concatenated into include paths; wrappers (`php://filter`, `data://`, `phar://`, `zip://`) and `allow_url_include=On`; including log, session or upload files that contain attacker text.
- **Fix**: Map user choices to a fixed array of files; `allow_url_include=Off`; reject any value containing `:` or `/`; `open_basedir` as defense in depth.

### PHPX-26 `unserialize`, `maybe_unserialize` and `phar://` (WEB-41 · P0)
- **Pitfall**: `unserialize()` on cookies, hidden fields, cache or queue data an attacker can write; WordPress `maybe_unserialize()` on option/meta/postmeta values that came from users; on PHP < 8.0 any file function (`file_exists`, `getimagesize`, `is_dir`) on a user path with `phar://` unserializes phar metadata.
- **Fix**: `json_decode`; otherwise `unserialize($s, ['allowed_classes' => false])` after an HMAC check; store user data with `wp_json_encode`; reject schemes in paths.

### PHPX-27 `preg_replace /e`, dynamic callbacks and `new $class` (WEB-25/111 · P0)
- **Pitfall**: `preg_replace` with the `/e` modifier (removed in PHP 7.0) or a user-controlled pattern on old runtimes; `mb_ereg_replace` with `e` option (removed in 8.0); `call_user_func($_GET['cb'])`, `array_map($request['fn'], ...)`, `usort` with user callbacks, `new $_POST['type']`, `$obj->{$_GET['m']}()`, `assert($str)` on PHP < 8.
- **Fix**: `preg_replace_callback` with a fixed pattern; dispatch through a `match`/array of allowed closures; never instantiate or call by user-supplied name.

### PHPX-28 `register_argc_argv` in web SAPIs (WEB-43 · P0/P1)
- **Pitfall**: With `register_argc_argv=On` (the compiled default, and the effective setting in official Docker `php` images that ship no `php.ini`), the query string populates `$_SERVER['argv']`; frameworks that read argv for `--env` switched environment/debug from a URL (Laravel GHSA-gv7v-rgg6-548h, Symfony Runtime GHSA-x8vp-gf4q-mw5j, GHSA-fqc7-9xjw-jrh3); `pearcmd.php` reachable through include bugs abuses the same setting.
- **Fix**: `register_argc_argv=Off` in the production `php.ini`; upgrade the framework; never read `$_SERVER['argv']` outside `PHP_SAPI === 'cli'`.

Source: GitHub Security Advisories listed per item (Symfony, Twig, Yii, ThinkPHP, Laravel, 2024-11..2026-10); CVE-2018-20062, CVE-2022-47945; ThinkPHP, Yii 2, Symfony Security and WordPress Plugin Handbook (AJAX, REST API permission callbacks, nonces, `$wpdb`) official docs; PHP manual (`unserialize`, `extract`, `parse_str`, `preg_replace`, `register_argc_argv`).

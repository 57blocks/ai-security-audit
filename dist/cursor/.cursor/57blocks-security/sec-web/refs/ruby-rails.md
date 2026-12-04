# Ruby / Rails (with Rack and Devise notes) pitfalls

Use together with [SKILL.md](../SKILL.md). Each item: pitfall → fix; the parentheses give the matching main-checklist item and default severity.

### RAILS-01 Strong parameters gaps (WEB-04 · P1)
- **Pitfall**: `params.require(:user).permit!`; `params.to_unsafe_h` / `to_unsafe_hash` passed to models; `permit(:name, :role, :admin)` copied from the admin form into the self-service controller; `permit(settings: {})` or `permit(metadata: {})` accepting arbitrary nested keys that the model later trusts.
- **Fix**: Per-controller `permit` lists with only user-editable fields; set `role`/`account_id`/`verified` server-side; enumerate nested keys explicitly; `config.action_controller.action_on_unpermitted_parameters = :raise` in dev/test.

### RAILS-02 Mass `update(params)` and nested attributes (WEB-04 · P1)
- **Pitfall**: `@user.update(params[:user].to_unsafe_h)`, `Model.new(params.permit!)`, `assign_attributes(request.params)`; `accepts_nested_attributes_for :memberships` where the client sends another record's `id` or `_destroy`, or a nested `role`; `update_columns`/`update_attribute` skipping validations with request data.
- **Fix**: Only `permitted_params`; scope nested associations (`reject_if`, `limit`, permit only safe nested fields); never let nested `id` point outside the parent; keep validations on.

### RAILS-03 Unscoped `find` instead of `current_user.x.find` (WEB-02 · P1)
- **Pitfall**: `Document.find(params[:id])`, `find_by(id:)`, `where(id: params[:ids])` in member actions; `before_action :set_document` unscoped while only `index` uses `current_user.documents`; Pundit/CanCanCan `authorize` forgotten on one action (`verify_authorized` not enabled).
- **Fix**: `current_user.documents.find(params[:id])` / `current_account.projects.find`; `after_action :verify_authorized` (Pundit) or `load_and_authorize_resource` (CanCanCan) on every controller.

### RAILS-04 `Marshal.load`, `YAML.load` and object deserialization (WEB-41 · P0)
- **Pitfall**: `Marshal.load(Base64.decode64(params[:state]))` or from cookies/cache/Redis shared with less trusted writers; `YAML.unsafe_load`, `YAML.load` on Psych < 4 (Ruby < 3.1), `Psych.load(..., permitted_classes: [...])` with broad classes; `Oj.load` in `:object` mode; `serialize :prefs` with the YAML coder plus `config.active_record.use_yaml_unsafe_load = true`; `cookies_serializer = :marshal`/`:hybrid` left on.
- **Fix**: JSON for untrusted data; `YAML.safe_load(str, permitted_classes: [], aliases: false)`; `Oj.load(str, mode: :strict)`; `cookies_serializer = :json`; never Marshal anything an attacker can write.

### RAILS-05 `send`, `public_send` and `constantize` with user strings (WEB-111 · P0)
- **Pitfall**: `@record.send(params[:method])`, `public_send(params[:field])` (every public method is reachable, including `destroy`, `update` and `Object#instance_variable_get`), `params[:type].constantize.new(...)`, `safe_constantize` (still any loaded class), `Object.const_get(params[:klass])`, `try(params[:attr])`.
- **Fix**: Map strings through a hash allowlist (`{ "csv" => CsvExporter }.fetch(params[:fmt])`); for STI check `klass < Base && ALLOWED.include?(klass.name)`.

### RAILS-06 `html_safe`, `raw` and `SafeBuffer#%` (WEB-29 · P1)
- **Pitfall**: `"<b>#{user.name}</b>".html_safe`, `raw(comment.body)`, `<%== value %>`; `"<a>%s</a>".html_safe % params[:x]` — formatting into a SafeBuffer had escaping bugs (GHSA-89vf-4333-qx8v), and tag/debug helper XSS (GHSA-v55j-83pf-r9cq, GHSA-pgm4-439c-5jp6); `content_tag` with user-built attribute names; `link_to user.url` with `javascript:` (WEB-30).
- **Fix**: Let ERB escape; build markup with `safe_join`/`content_tag`/`format` on escaped args; `sanitize(body, tags: ..., attributes: ...)` for rich text; validate URL schemes; keep Rails patched for these advisories.

### RAILS-07 `render` with request-controlled templates and files (WEB-112 · P0)
- **Pitfall**: `render params[:page]`, `render template: "pages/#{params[:name]}"`, `render file: params[:path]`, `render partial: params[:p]` — reads arbitrary templates/files (and older Rails rendered `file:` as ERB); `send_file params[:path]` / `send_data File.read(...)` with user paths (WEB-38).
- **Fix**: Allowlist template names (`ALLOWED.include?(name)`), never `render file:` with input; serve user files by record lookup and `File.expand_path` + root-prefix check.

### RAILS-08 `render inline:` and `ERB.new` on user text (WEB-24 · P0)
- **Pitfall**: `render inline: "Hello #{params[:name]}"` or `render inline: user_template` (ERB executes Ruby); `ERB.new(setting.body).result(binding)`; Liquid used for tenant templates but custom filters/drops exposing models or `File`.
- **Fix**: Never compile user text as ERB; pass data as locals to a fixed template; for user-authored templates use Liquid with minimal drops and no file/system access.

### RAILS-09 `where` string interpolation and hash `where(params)` (WEB-20 · P0)
- **Pitfall**: `where("name = '#{params[:name]}'")`, `order(params[:sort])`, `pluck(params[:col])`, `select("#{params[:f]}")`, `find_by_sql("..." + x)`, `exists?(params[:id])` with a string; `User.where(params[:filter].to_unsafe_h)` / `where(params.permit!)` letting the client choose columns (query by `reset_token`, `admin`, `password_digest` prefix — WEB-89/106).
- **Fix**: `where(name: v)` or `where("name = ?", v)`; `sanitize_sql_like` for LIKE; allowlist sort/column names (`%w[name created_at].include?`); build filters from a fixed key list.

### RAILS-10 Array/nil params and loose lookups (WEB-101 · P1)
- **Pitfall**: `User.find_by(reset_password_token: params[:token])` when the client sends `token[]=a&token[]=b` (becomes `IN`) or JSON `null`; `params[:code] == user.otp` comparing a string to an integer; `if params[:admin]` treating `"false"` as truthy.
- **Fix**: `params.require(:token).to_s`/`permit(:token)` (scalars only), reject blank; `ActiveSupport::SecurityUtils.secure_compare`; cast booleans with `ActiveModel::Type::Boolean`.

### RAILS-11 `redirect_to` with request data (WEB-17 · P2)
- **Pitfall**: `redirect_to params[:return_to]`, `redirect_to request.referer`, `redirect_to params.merge(host: ...)`/`url_for(params.permit!)` (client sets `host`); `allow_other_host: true` added to silence errors; Devise `FailureApp`/`after_sign_in_path_for` using `request.referrer` (GHSA-jp94-3292-c3xv, timeout redirect).
- **Fix**: `config.action_controller.raise_on_open_redirects = true` (Rails 7.0+ default for new apps; old upgraded apps keep it off); only relative paths (`url.start_with?("/") && !url.start_with?("//")`); `stored_location_for`; patch Devise.

### RAILS-12 Devise `reconfirmable` and email changes (WEB-15 · P0)
- **Pitfall**: Email change with `reconfirmable` raced so a confirmation token confirms an address the user does not own (GHSA-57hq-95w6-v4fc — check the advisory for the fixed Devise version); custom flows that send reset or confirm links to `params[:email]` rather than the stored address; `sign_in_after_reset_password` with tokens that do not expire.
- **Fix**: Patch Devise; bind the token to the exact pending address and update atomically; mail only to stored addresses; short `reset_password_within`.

### RAILS-13 Devise lockout, timeouts and paranoid mode (WEB-16 · P2)
- **Pitfall**: No `:lockable` (or `maximum_attempts` very high) and no Rack::Attack throttle on `/users/sign_in` and password reset; `config.paranoid = false` so reset/confirm/unlock reveal existence; no `:timeoutable` for admin areas; `expire_all_remember_me_on_sign_out = false`; `remember_for` of months.
- **Fix**: `:lockable` + Rack::Attack per IP and per account; `config.paranoid = true`; `timeout_in` for privileged roles; expire remember-me on sign out and password change.

### RAILS-14 `reset_session` and logout (WEB-12 · P2)
- **Pitfall**: Login without `reset_session` (fixation) in hand-rolled auth; logout deleting `session[:user_id]` only, while other keys or a restored cookie session stay valid (cookie store sessions cannot be revoked server-side; rack-session restore after deletion GHSA-vpfw-47h7-xj4g, GHSA-9j94-67jr-4cqj); password change not invalidating other sessions.
- **Fix**: `reset_session` on login and logout; for revocable sessions use a server-side store or a per-user session version checked each request; keep rack/rack-session patched.

### RAILS-15 Active Storage variants from request parameters (WEB-128 · P1)
- **Pitfall**: `blob.variant(params[:transform].to_unsafe_h)` or `variant(resize: params[:size], loader: ..., saver: ...)` — user-chosen transformation methods/options reached ImageMagick/vips options with file read or RCE impact (GHSA-r4mg-4433-c7g3, GHSA-xr9x-r78c-5hrm — check the advisories for fixed versions); untrusted uploads processed with ImageMagick without a policy.
- **Fix**: Named variants defined in the model (`has_one_attached :avatar { |a| a.variant :thumb, resize_to_limit: [200, 200] }`) selected by allowlisted name; patch Rails; prefer vips; restrictive ImageMagick `policy.xml`.

### RAILS-16 Active Storage blob keys and direct upload metadata (WEB-39 · P1)
- **Pitfall**: `ActiveStorage::Blob.create!(key: params[:key], ...)` or custom key generators from input — DiskService path traversal/glob (GHSA-9xrj-h377-fr87, GHSA-73f9-jhhh-hr5m, WEB-38); direct uploads trusting client `content_type`, `filename` and `metadata` (including internal `identified`/`analyzed` flags, GHSA-qcfx-2mfw-w4cg); `rails_blob_path` signed ids that never expire shared as "private" links (WEB-87); `content_type` allowing `text/html`/SVG served inline.
- **Fix**: Let Rails generate keys; re-identify content type server-side and validate size/type after upload; patch Rails; use `rails_storage_proxy` with authorization or short-expiry service URLs; `content_types_to_serve_as_binary` / `Content-Disposition: attachment`.

### RAILS-17 Rack session secrets and decoder fallback (WEB-108 · P0)
- **Pitfall**: `Rack::Session::Cookie` (Sinatra/plain Rack apps) with a weak or committed `secret:`, or with `secrets:` where a decrypt failure fell back to the default decoder, enabling forged sessions and Marshal deserialization (GHSA-33qg-7wpp-89cq — check the advisory for the fixed rack-session version); custom `coder:` using Marshal.
- **Fix**: Strong random secrets from the environment; patch rack-session; JSON coder; on any signature/decrypt failure reject the session, never fall back.

### RAILS-18 `secret_key_base` and credentials (WEB-108 · P0)
- **Pitfall**: `config/master.key` or `credentials/production.key` committed; `secret_key_base` in `secrets.yml`/ENV default (`ENV.fetch("SECRET_KEY_BASE", "dev-secret")`); same key across staging and production. The key signs/encrypts cookies, signed ids, `MessageVerifier`/`GlobalID` tokens and Active Storage URLs, so leakage means session forgery (and RCE where a Marshal serializer is still in use).
- **Fix**: Keys only from a secret store/ENV with no default; `.gitignore` the key files; distinct per environment; rotate with `config.action_dispatch.cookies_rotations` after exposure.

### RAILS-19 `config.hosts`, `request.host` and `Forwarded` (WEB-18 · P1)
- **Pitfall**: `config.hosts.clear` or empty in production, so Host-header values flow into `*_url` helpers in reset mails; allowlists like `request.host.end_with?("example.com")` — Rack's `req.host` accepted `@`, `/`, `?` (GHSA-g2pf-xv49-m2h5); `Forwarded` header parameter injection spoofing host/scheme (GHSA-qfgr-crr9-7r49); `request.remote_ip` trusted without configuring `trusted_proxies`.
- **Fix**: `config.hosts = ["app.example.com"]` (HostAuthorization) and `default_url_options[:host]` fixed for mailers; exact host comparison; patch rack; proxy overwrites `Forwarded`/`X-Forwarded-*`; set `config.action_dispatch.trusted_proxies`.

### RAILS-20 `X-Accel-Mapping`, `Rack::Static` and `Rack::Directory` (WEB-43 · P1)
- **Pitfall**: `config.action_dispatch.x_sendfile_header = "X-Accel-Redirect"` behind nginx that does not clear the client's `X-Accel-Mapping`, letting the client steer the redirect to arbitrary internal files (GHSA-qv7j-4883-hwh7); `Rack::Static urls: ["/css"]` prefix match also serving `/css-backup.sql`, and other Rack::Static/`Rack::Directory` traversal and header-rule bypasses (GHSA-7wqh-767x-r66v, GHSA-h2jq-g4cq-5ppq, GHSA-q4qf-9j86-f5mh); `public/` containing dumps or `.env` copies.
- **Fix**: nginx `proxy_set_header X-Accel-Mapping ""` (or set it server-side); patch rack; static `urls:` with trailing slashes and a root holding only assets; no `Rack::Directory` in production.

### RAILS-21 CSRF `protect_from_forgery` exemptions (WEB-34 · P1)
- **Pitfall**: `skip_before_action :verify_authenticity_token` on controllers still authenticated by the session cookie; `protect_from_forgery with: :null_session` copied into HTML controllers (failures are silent, and auth not stored in the session or cookie jar — HTTP Basic, custom header strategies — still proceeds); `protect_from_forgery unless: -> { request.format.json? }`; state changes on GET (`match ... via: :all`, `get "/delete"`).
- **Fix**: `protect_from_forgery with: :exception` for cookie-authenticated controllers; skip only for token-authenticated API controllers that do not read the session; state changes only on non-GET routes; `SameSite=Lax` session cookie.

### RAILS-22 Shell, `Kernel#open` and validation regexes (WEB-23/105 · P0/P2)
- **Pitfall**: `system("convert #{path}")`, backticks, `%x()`, `IO.popen("cmd #{x}")`; `open(params[:url])` / `Kernel#open` and `URI.open` on strings starting with `|` run commands (older Ruby/open-uri); `validates :slug, format: /^[a-z]+$/` — `^`/`$` match per line, so `"ok\n<script>"` passes.
- **Fix**: `system("convert", path)` / `Open3.capture2("cmd", arg)` argument arrays, `--` before user values; `File.open`/`URI.parse(url).open` after scheme allowlist; anchor with `\A` and `\z` (Rails rejects multiline anchors in `format:` unless `multiline: true`).

Source: Rails Security Guide; Rails API docs (ActionController::Parameters, ActionDispatch::HostAuthorization, Active Storage variants, `raise_on_open_redirects`); Devise README (lockable, timeoutable, paranoid); Brakeman warning types; semgrep Ruby/Rails rules (`permit!`, `constantize`, `check-render-local-file-include`, `check-validation-regex`); GHSA ids cited inline.

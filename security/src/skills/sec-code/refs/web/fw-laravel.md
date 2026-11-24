# Laravel secure patterns

Pairs with the web cards: read the card first, then its section here. Laravel 11 (slim skeleton: `bootstrap/app.php`, no `Kernel.php`, the base `Controller` has no `AuthorizesRequests` trait, so use `Gate::authorize()`).

## access
Routes are authenticated as a group; the policy runs in every action; lists come from scoped relations.
```php
// routes/api.php (php artisan install:api)
Route::get('/health', fn () => ['ok' => true]);                     // public: liveness probe

Route::middleware('auth:sanctum')->group(function () {
    Route::get('/orders', [OrderController::class, 'index']);
    Route::get('/orders/{order}', [OrderController::class, 'show']);
    Route::patch('/orders/{order}', [OrderController::class, 'update']);
    Route::get('/projects/{project}/tasks/{task}', [TaskController::class, 'show'])->scopeBindings();  // task must belong to project
});

// app/Policies/OrderPolicy.php (auto-discovered)
class OrderPolicy
{
    public function view(User $user, Order $order): Response
    {
        return $order->tenant_id === $user->tenant_id && ($order->user_id === $user->id || $user->is_admin)
            ? Response::allow()
            : Response::denyAsNotFound();                            // invisible looks like missing
    }

    public function update(User $user, Order $order): bool            // its own rule, not a copy of view()
    {
        return $order->tenant_id === $user->tenant_id && $order->user_id === $user->id;
    }
}

// app/Http/Controllers/OrderController.php
public function index(Request $request)
{
    return OrderResource::collection($request->user()->orders()->latest()->paginate(50));
}

public function show(Order $order)
{
    Gate::authorize('view', $order);
    return new OrderResource($order);
}
```
Tenant scope applied to every query on the model:
```php
class TenantScope implements Scope
{
    public function apply(Builder $builder, Model $model): void
    {
        $tenantId = auth()->user()?->tenant_id;
        if ($tenantId === null) {
            $builder->whereRaw('1 = 0');                               // no tenant context: nothing, not everything
            return;
        }
        $builder->where($model->qualifyColumn('tenant_id'), $tenantId);
    }
}

class Order extends Model
{
    protected static function booted(): void { static::addGlobalScope(new TenantScope); }
}
```
Queued jobs carry the tenant and actor explicitly and query with them; they do not rely on `auth()`.

Pitfalls
- Route model binding with no `Gate::authorize()` in the action (PHP-06).
- Policy `update`/`delete` returning `$this->view(...)` (PHP-15).
- Livewire actions taking an id and loading without authorizing that object (PHP-22).

## input
```php
class StoreOrderRequest extends FormRequest
{
    public function authorize(): bool
    {
        return $this->user()->can('create', Order::class);
    }

    public function rules(): array
    {
        return [
            'item_id'  => ['required', 'integer', Rule::exists('items', 'id')->where('tenant_id', $this->user()->tenant_id)],
            'quantity' => ['required', 'integer', 'min:1', 'max:100'],
            'note'     => ['nullable', 'string', 'max:500'],
        ];
    }
}

public function store(StoreOrderRequest $request)
{
    $order = new Order($request->safe()->only(['item_id', 'quantity', 'note']));
    $order->user_id = $request->user()->id;                             // server-owned fields set explicitly
    $order->tenant_id = $request->user()->tenant_id;
    $order->save();
    return new OrderResource($order);
}

class Order extends Model
{
    protected $fillable = ['item_id', 'quantity', 'note'];             // never $guarded = []
}
```
In `AppServiceProvider::boot()`: `Model::preventSilentlyDiscardingAttributes(! app()->isProduction());` so non-fillable writes fail loudly in development.

Pitfalls
- `$guarded = []` with `create($request->all())` / `update($request->all())` (PHP-01).
- Credentials or tokens looked up without `string` validation, so arrays or integers match (PHP-16).
- Plain `email` rule on addresses that reach mail headers; use `email:rfc,strict` (PHP-19).

## query
```php
Order::where('tenant_id', $tenantId)->where('status', $status)->get();
DB::select('SELECT id, total FROM orders WHERE tenant_id = ? AND status = ?', [$tenantId, $status]);
Order::whereRaw('lower(reference) = ?', [strtolower($ref)])->first();

// Sort and include from the request through allowlists
$sort = in_array($request->query('sort'), ['created_at', 'amount_cents'], true) ? $request->query('sort') : 'created_at';
$dir  = $request->query('dir') === 'asc' ? 'asc' : 'desc';
$with = array_values(array_intersect(explode(',', (string) $request->query('include')), ['items', 'customer']));

$orders = $request->user()->orders()->with($with)->orderBy($sort, $dir)->paginate(50);
```
Pitfalls
- `whereRaw("name = '$name'")`, `DB::select("... $id")`, `orderBy($request->sort)` (PHP-02).
- `with(explode(',', $request->include))` loading hidden or admin-only relations (PHP-17).

## auth
```php
// Session login
if (! Auth::attempt($request->only('email', 'password'))) {
    throw ValidationException::withMessages(['email' => __('auth.failed')]);   // same message for both failures
}
$request->session()->regenerate();

// Logout
Auth::guard('web')->logout();
$request->session()->invalidate();
$request->session()->regenerateToken();

// Throttling (AppServiceProvider::boot)
RateLimiter::for('login', fn (Request $r) => Limit::perMinute(5)->by(Str::lower((string) $r->input('email')).'|'.$r->ip()));
Route::post('/login', LoginController::class)->middleware('throttle:login');

// Sanctum tokens: expiry and abilities
// config/sanctum.php: 'expiration' => 60 * 24,
$token = $user->createToken('cli', ['orders:read'])->plainTextToken;
abort_unless($request->user()->tokenCan('orders:write'), 403);

// Secrets: Hash::make / Hash::check for passwords, Str::random(40) or random_bytes() for tokens,
// hash_equals($stored, $given) for comparisons
```
Pitfalls
- Sanctum `expiration` left `null`; abilities never checked (PHP-13).
- Login, OTP and SMS routes without `throttle` (PHP-14).
- `$token == $stored`, non-strict `in_array` (PHP-10).

## outbound
```php
function assertPublicUrl(string $url): array
{
    $p = parse_url($url);
    if (($p['scheme'] ?? null) !== 'https' || empty($p['host'])) {
        throw ValidationException::withMessages(['url' => 'invalid']);
    }
    $ips = gethostbynamel($p['host']) ?: [];
    foreach ($ips as $ip) {
        if (! filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE)) {
            throw ValidationException::withMessages(['url' => 'blocked']);
        }
    }
    if ($ips === []) {
        throw ValidationException::withMessages(['url' => 'unresolvable']);
    }
    return [$p['host'], $ips[0]];
}

[$host, $ip] = assertPublicUrl($url);
$response = Http::timeout(5)
    ->withoutRedirecting()
    ->withOptions(['curl' => [CURLOPT_RESOLVE => ["{$host}:443:{$ip}"]]])   // connect to the IP that was checked
    ->get($url);
```
`gethostbynamel` is IPv4 only; for IPv6 targets resolve with `dns_get_record($host, DNS_AAAA)` and apply the same filter.

Redirect targets from the request: `redirect()->intended('/dashboard')` for post-login, and for `?next=` accept only values starting with a single `/`.

Pitfalls
- `Http::get($request->url)` following redirects into internal addresses (WEB-37).
- `redirect($request->input('next'))` (WEB-17).

## files
```php
// Upload
$request->validate(['avatar' => ['required', 'file', 'mimes:jpg,png', 'max:2048']]);
$path = $request->file('avatar')->store('avatars', 'private');   // hashName(): random name, extension from content

// Download after authorization
public function download(Document $document)
{
    Gate::authorize('view', $document);
    return Storage::disk('private')->download($document->path, $document->display_name);
}

// Time-limited link to a controller that re-checks access
$url = URL::temporarySignedRoute('documents.download', now()->addMinutes(10), ['document' => $document->id]);
Route::get('/documents/{document}/download', [DocumentController::class, 'download'])
    ->name('documents.download')->middleware(['auth', 'signed']);
```
The `private` disk's root is outside `public/`; the web server never executes PHP under `storage/` or any upload directory.

Pitfalls
- `$file->move(public_path('uploads'), $file->getClientOriginalName())`; uploads made executable through `storage:link` (PHP-09).
- `include($request->page.'.php')`, `view($request->template)` (PHP-12).
- `Storage::temporaryUrl()` on the local disk; signed routes without `signed` middleware (PHP-18).
- File functions on user paths that could carry `phar://` (PHP-08).

## money
```php
DB::transaction(function () use ($user, $data) {
    $item  = Item::findOrFail($data['item_id']);
    $total = $item->price_cents * $data['quantity'];                   // price from the database

    $debited = Wallet::whereKey($user->wallet_id)
        ->where('balance_cents', '>=', $total)
        ->decrement('balance_cents', $total);                         // one conditional UPDATE
    if ($debited !== 1) {
        throw ValidationException::withMessages(['balance' => 'insufficient']);
    }

    Order::forceCreate(['user_id' => $user->id, 'tenant_id' => $user->tenant_id,
                        'item_id' => $item->id, 'quantity' => $data['quantity'], 'total_cents' => $total]);
});

// Webhook (or Laravel Cashier's built-in handler)
public function stripe(Request $request)
{
    try {
        $event = \Stripe\Webhook::constructEvent(
            $request->getContent(), (string) $request->header('Stripe-Signature'), config('services.stripe.webhook_secret'));
    } catch (\UnexpectedValueException|\Stripe\Exception\SignatureVerificationException) {
        return response()->noContent(400);
    }
    if (ProcessedEvent::insertOrIgnore(['id' => $event->id]) === 1) {   // unique id: replays do nothing
        HandleStripeEvent::dispatch($event->id);
    }
    return response()->noContent(200);
}

// bootstrap/app.php: the only CSRF exception is the signed webhook
->withMiddleware(function (Middleware $middleware) {
    $middleware->validateCsrfTokens(except: ['webhooks/stripe']);
})
```
Use `lockForUpdate()` inside the transaction when several rows must change together; integer minor units or `brick/money`, never floats.

Pitfalls
- `total` or `price` accepted from the request (WEB-48); read balance, compare in PHP, then save (WEB-49).
- Webhook without signature check or event-id dedupe (WEB-50, WEB-51).
- `api/*` or `*` in the CSRF exceptions (PHP-07).

## browser
- Blade `{{ $value }}` everywhere; `{!! !!}` only for HTML that went through HTMLPurifier (`clean($html)` from `mews/purifier`).
- Forms carry `@csrf`; Sanctum SPA: `statefulApi()` in `bootstrap/app.php`, `SANCTUM_STATEFUL_DOMAINS` set to the real frontend hosts, and the SPA calls `/sanctum/csrf-cookie` first.
```php
// config/session.php (env values set in production)
'secure'    => env('SESSION_SECURE_COOKIE', true),
'http_only' => true,
'same_site' => 'lax',

// config/cors.php (php artisan config:publish cors)
'paths'                => ['api/*', 'sanctum/csrf-cookie'],
'allowed_origins'      => explode(',', env('CORS_ALLOWED_ORIGINS', '')),
'allowed_origins_patterns' => [],
'supports_credentials' => true,

// Security headers: a small middleware appended in bootstrap/app.php
$response->headers->set('Content-Security-Policy', "default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'");
$response->headers->set('X-Content-Type-Options', 'nosniff');
```
Pitfalls
- `{!! $post->body !!}` for user content (PHP-03).
- CSRF exceptions wider than the webhook path while the API uses sessions (PHP-07).

## interpreters
```php
$process = new Symfony\Component\Process\Process(['convert', '--', $in, $out]);   // argument array, no shell
$process->setTimeout(60)->mustRun();

$data = json_decode($payload, true, 32, JSON_THROW_ON_ERROR);   // instead of unserialize()
```
- View and include names come from a fixed map (`['basic' => 'emails.basic', 'promo' => 'emails.promo'][$key] ?? abort(404)`).
- No `eval`, `assert($string)`, `create_function`, `preg_replace` with `/e`, or `Blade::render($userText)`.

Pitfalls
- `exec("convert $file")`, `shell_exec`, backticks, `eval` (PHP-11).
- `unserialize()` on cookies, request input or cache values written by users (PHP-08).
- User-selected view or include names (PHP-12).

## config
```dotenv
APP_ENV=production
APP_DEBUG=false
```
- `env()` only inside `config/*.php`; code reads `config('services.stripe.webhook_secret')`. Required secrets have no default and are asserted at boot (`throw_if(blank(config('services.stripe.webhook_secret')), ...)`).
- The web root is `public/`; `.env` is never committed or reachable; `composer install --no-dev --optimize-autoloader` in production.
- Exception reporting in `bootstrap/app.php` `->withExceptions(...)`; with `APP_DEBUG=false` clients get the generic error page or `{"message": "Server Error"}`.
- Telescope, Horizon and Pulse dashboards are gated in their service providers and absent from production unless needed.
- PHP `register_argc_argv=Off` in the web `php.ini`.

Pitfalls
- `APP_DEBUG=true` in production; old Ignition (PHP-04).
- Committed or web-reachable `.env`, leaked `APP_KEY` (PHP-05).
- `register_argc_argv` letting the query string switch the environment (PHP-20).
- Livewire on a version with hydration RCE; object-typed public properties (PHP-21).

# Python (Django, DRF, FastAPI, Flask) secure patterns

Pairs with the web cards: read the card first, then its section here. SQLAlchemy 2.0 style for FastAPI/Flask examples.

## access
DRF: authenticated by default, and the queryset itself is the object-level check.
```python
# settings.py
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

# views.py
class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated, OrderPermission]   # keep the global class when overriding

    def get_queryset(self):                                    # used by list AND get_object(): others' rows are 404
        u = self.request.user
        qs = Order.objects.filter(tenant_id=u.tenant_id)
        return qs if u.is_tenant_admin else qs.filter(owner=u)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user, tenant_id=self.request.user.tenant_id)

class OrderPermission(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True                                         # visibility already enforced by get_queryset
        return obj.owner_id == request.user.id or request.user.is_tenant_admin
```
Django views: add `django.contrib.auth.middleware.LoginRequiredMiddleware` (Django 5.1+) after `AuthenticationMiddleware` and mark public views with `@login_not_required`.

FastAPI: put the dependency on the router so new routes inherit it.
```python
async def current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    user = load_user_from_token(db, token)        # verifies signature, exp, aud; 401 otherwise
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED)
    return user

router = APIRouter(prefix="/orders", dependencies=[Depends(current_user)])

@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: int, user: Annotated[User, Depends(current_user)], db: DbSession):
    stmt = select(Order).where(Order.id == order_id, Order.tenant_id == user.tenant_id)
    if not user.is_tenant_admin:
        stmt = stmt.where(Order.owner_id == user.id)
    order = db.scalar(stmt)
    if order is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return order
```
Flask: a `before_request` on the blueprint that aborts with 401 unless the endpoint is in an explicit public set.

Pitfalls
- No `DEFAULT_PERMISSION_CLASSES` (AllowAny); `queryset = Order.objects.all()`; an `@action` or upload view overriding `permission_classes` with only `IsAuthenticated` (PY-05).
- Guards added to `create`/`update` but not to inherited `destroy`/`partial_update`; `has_object_permission` returning `True` for owner-less objects (PY-16).
- Routes that forget `Depends(get_current_user)` (PY-10); path-prefix checks in Starlette middleware (PY-24).
- Django admin used as a tenant back office (PY-20).

## input
```python
# DRF: explicit fields; server-owned fields read-only
class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ["id", "item", "quantity", "note", "status", "created_at"]
        read_only_fields = ["id", "status", "created_at"]
    quantity = serializers.IntegerField(min_value=1, max_value=100)
    item = serializers.PrimaryKeyRelatedField(queryset=Item.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        req = self.context.get("request")
        if req:                                    # related ids must belong to the caller's tenant
            self.fields["item"].queryset = Item.objects.filter(tenant_id=req.user.tenant_id)

# FastAPI / Pydantic v2: separate in and out models, forbid extras
class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=100)
    note: str | None = Field(default=None, max_length=500)

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    item_id: int
    quantity: int
    status: str
```
Compare privileged values from `serializer.validated_data`, never from `request.data.get(...) is True`.

Pitfalls
- `fields = "__all__"` making `is_staff`/`balance` writable; `Model(**payload)`; no `response_model` (PY-06).
- Raw `request.data` compared instead of validated data, so `"true"` strings slip past (PY-16).
- `Model.objects.filter(**request.GET.dict())` letting the caller choose lookups (PY-17).

## query
```python
# Django ORM first; raw SQL with params
Order.objects.filter(tenant_id=user.tenant_id, status=status)
Order.objects.raw("SELECT * FROM shop_order WHERE tenant_id = %s AND status = %s", [user.tenant_id, status])
with connection.cursor() as c:
    c.execute("UPDATE shop_order SET status = %s WHERE id = %s AND tenant_id = %s", [new, oid, user.tenant_id])

# Public filter and sort names mapped to ORM lookups
FILTERS = {"status": "status", "after": "created_at__gte"}
ORDERING = {"created": "created_at", "-created": "-created_at", "amount": "amount_cents", "-amount": "-amount_cents"}
lookups = {FILTERS[k]: v for k, v in request.GET.items() if k in FILTERS}
qs = Order.objects.filter(tenant_id=user.tenant_id, **lookups).order_by(ORDERING.get(request.GET.get("sort"), "-created_at"))

# SQLAlchemy
db.execute(text("SELECT id, total FROM orders WHERE tenant_id = :t AND status = :s"), {"t": user.tenant_id, "s": status})
SORTS = {"created": Order.created_at, "amount": Order.amount_cents}
col = SORTS.get(sort, Order.created_at)
stmt = select(Order).where(Order.tenant_id == user.tenant_id).order_by(col.asc() if direction == "asc" else col.desc()).limit(50)
```
Pitfalls
- `raw(f"...{q}...")`, `RawSQL` concatenation, `.extra(where=[...])` (PY-01).
- `text(f"...")`, `query.order_by(request.args["sort"])` (PY-02).
- Request dicts spread into `filter()`, `Q()`, `annotate()`, `values()` (PY-17); user strings into GIS or JSONField lookups (PY-18).

## auth
```python
# Django settings
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher",   # needs argon2-cffi
                    "django.contrib.auth.hashers.PBKDF2PasswordHasher"]
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 8 * 3600
# django.contrib.auth.login() rotates the session key; logout() flushes it.

# DRF throttling for login/OTP
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"login": "10/min"}
class LoginView(APIView):
    permission_classes = [AllowAny]               # public: login form
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

# FastAPI / Flask: PyJWT with a pinned algorithm and claims
claims = jwt.decode(token, KEY, algorithms=["HS256"], audience=AUD, issuer=ISS)

# Passwords outside Django: argon2-cffi
ph = PasswordHasher()
stored = ph.hash(password)
try:
    ph.verify(stored, password)
except VerifyMismatchError:
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_credentials")

# Tokens and codes
reset_token = secrets.token_urlsafe(32)
otp = f"{secrets.randbelow(10**6):06d}"
```
Pitfalls
- The `django-insecure-...` `SECRET_KEY` kept in the repo; stale keys left in fallbacks (PY-04).
- `random.choice` for codes and tokens (PY-15).
- Reused or prefix-colliding signing salts; DRF logout that deletes no token (PY-22).
- Trusting proxy-set identity headers such as `HTTP_X_USER_ID` (PY-19).

## outbound
```python
ALLOWED_SCHEMES = {"https"}

def check_public_host(url: str) -> None:
    u = urlsplit(url)
    if u.scheme not in ALLOWED_SCHEMES or not u.hostname:
        raise ValueError("bad_url")
    for *_, sockaddr in socket.getaddrinfo(u.hostname, u.port or 443):
        if not ipaddress.ip_address(sockaddr[0]).is_global:
            raise ValueError("blocked_address")

check_public_host(url)
r = requests.get(url, timeout=(3, 10), allow_redirects=False, stream=True)   # verify stays at its default True
```
The check above still resolves DNS twice; for fetches where rebinding matters, send them through an egress proxy that enforces the same rule, or connect to the checked IP.

Redirect targets:
```python
nxt = request.GET.get("next", "/")
if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
    nxt = "/"
return redirect(nxt)
```
Pitfalls
- `requests.get(url, verify=False)`; following redirects after only checking the first host (PY-13).
- `redirect(request.args["next"])` (WEB-17).

## files
```python
# Django: generated storage names, original name only as metadata
def upload_to(instance, filename):
    return f"docs/{instance.tenant_id}/{uuid.uuid4().hex}"

class Document(models.Model):
    file = models.FileField(upload_to=upload_to, storage=private_storage)
    display_name = models.CharField(max_length=200)

# Download after the access check
def download(request, pk):
    doc = get_object_or_404(Document, pk=pk, tenant_id=request.user.tenant_id)
    return FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.display_name)

# Paths you build yourself
base = Path(settings.PRIVATE_ROOT).resolve()
p = (base / key).resolve()
if not p.is_relative_to(base):
    raise Http404

# FastAPI upload: cap the read, check the bytes
MAX = 5 * 1024 * 1024
@router.post("/avatars")
async def upload_avatar(file: UploadFile, user: CurrentUser):
    data = await file.read(MAX + 1)
    if len(data) > MAX:
        raise HTTPException(413)
    kind = filetype.guess(data)                    # `filetype` package: magic bytes
    if kind is None or kind.mime not in {"image/png", "image/jpeg"}:
        raise HTTPException(415)
    storage.put(f"avatars/{uuid.uuid4().hex}.{kind.extension}", data)
```
Flask: `send_from_directory(PRIVATE_ROOT, key, as_attachment=True)`. Django: `DATA_UPLOAD_MAX_MEMORY_SIZE` and `FILE_UPLOAD_MAX_MEMORY_SIZE` stay at small values; `MEDIA_ROOT` is not served by Django or by the web server for private files.

Pitfalls
- `send_file(os.path.join(UPLOAD, filename))`; `os.path.join` drops the base on an absolute path (PY-14).
- `UploadFile.filename` used as the storage path; `UPLOAD_KEEP_FILENAME=True` (PY-25).

## money
```python
# Conditional update: the balance check and the debit are one statement
with transaction.atomic():
    item = Item.objects.get(pk=data["item_id"], tenant_id=user.tenant_id)
    total = item.price_cents * data["quantity"]
    debited = Wallet.objects.filter(user=user, balance_cents__gte=total).update(balance_cents=F("balance_cents") - total)
    if debited != 1:
        raise ValidationError("insufficient_funds")
    Order.objects.create(owner=user, tenant_id=user.tenant_id, item=item, quantity=data["quantity"], total_cents=total)

# Webhook: raw body, signature, idempotent on the event id
@csrf_exempt                                  # signature-verified webhook; the only CSRF exemption
@require_POST
def stripe_webhook(request):
    try:
        event = stripe.Webhook.construct_event(request.body, request.headers.get("Stripe-Signature", ""), settings.STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)
    try:
        with transaction.atomic():
            ProcessedEvent.objects.create(event_id=event["id"])   # unique constraint
            handle(event)
    except IntegrityError:
        pass                                   # replay
    return HttpResponse(status=200)
```
Use `select_for_update()` inside `atomic()` when several rows must change together; use `Decimal` or integer minor units, never `float`.

Pitfalls
- Price or total accepted from the serializer (WEB-48); read-modify-write of a balance in Python (WEB-49).
- Webhook without signature verification or event-id dedupe (WEB-50, WEB-51).
- `@csrf_exempt` added to fix a frontend 403 (PY-09).

## browser
```python
# Templates escape by default; build HTML fragments with format_html
format_html("<b>{}</b>", user.name)
# Jinja2 outside Flask
env = Environment(loader=FileSystemLoader("templates"), autoescape=select_autoescape())
# Rich text: sanitize with nh3 (allowlist) before marking safe
clean = nh3.clean(post.body)

# Django security settings
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = ["https://app.example.com"]
SECURE_HSTS_SECONDS = 31536000
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
CORS_ALLOWED_ORIGINS = ["https://app.example.com"]      # django-cors-headers
CORS_ALLOW_CREDENTIALS = True

# FastAPI
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])
```
SPA with Django sessions: the frontend sends the `csrftoken` cookie value as `X-CSRFToken`; pure bearer-token APIs use token authentication instead of sessions.

Pitfalls
- `mark_safe(f"...{user.name}...")`, `|safe`, `Markup(...)`; hand-built Jinja2 `Environment()` with no autoescape (PY-07).
- `@csrf_exempt` and wildcard `CSRF_TRUSTED_ORIGINS` (PY-09).
- `allow_origins=["*"]` with `allow_credentials=True` (PY-10).
- `@cache_page` on views that depend on the session (PY-21).

## interpreters
```python
subprocess.run(["ffmpeg", "-nostdin", "-i", src, dst], check=True, timeout=60)   # list form, shell=False; src/dst are server-generated paths
data = yaml.safe_load(text)
obj = json.loads(body)                                  # never pickle for data that crosses a trust boundary
root = defusedxml.ElementTree.fromstring(xml_bytes)
render_template_string("Hello {{ name }}", name=name)   # user value as data, never as template source
weights = torch.load(path, weights_only=True)
# Celery
app.conf.update(task_serializer="json", accept_content=["json"], result_serializer="json")
```
Pitfalls
- `render_template_string("Hello " + name)`; user-editable Jinja2 templates even in a sandbox (PY-08, PY-07).
- `pickle.loads`, `yaml.load`, `torch.load` on uploads or cache data; Celery `pickle` (PY-11).
- `subprocess.run(f"... {path}", shell=True)`, `os.system` (PY-12).

## config
```python
# settings.py
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]            # KeyError at startup when missing
DEBUG = os.environ.get("DJANGO_DEBUG") == "1"           # off unless explicitly enabled
ALLOWED_HOSTS = os.environ["DJANGO_ALLOWED_HOSTS"].split(",")

# FastAPI: no public docs in production, generic 500
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None) if settings.env == "production" else FastAPI()

@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled", extra={"path": request.scope["path"]})
    return JSONResponse({"error": "internal_error"}, status_code=500)
```
Run Flask/FastAPI under gunicorn/uvicorn, never `app.run(debug=True)`; Starlette `debug=True` stays off.

Pitfalls
- `DEBUG = True`, Werkzeug debugger, `ALLOWED_HOSTS = ["*"]` (PY-03).
- Hardcoded `SECRET_KEY` (PY-04).
- `BrowsableAPIRenderer` / `AdminRenderer` in production (PY-23).

# Method: live verification recipes for web apps

Use together with sec-audit [live-mode.md](../../sec-audit/refs/live-mode.md), which sets when live mode may run, what is allowed and how results are recorded. This page gives the web-specific setup and checks. Everything runs against an instance you started on `127.0.0.1`.

## Starting the app
| Stack | Usual start | Notes |
|---|---|---|
| docker compose | `docker compose up -d` with ports rewritten to `127.0.0.1:` | Prefer this when present: it brings its own database |
| Node / Next.js | `npm ci && npm run dev` (or `build` + `start`) | Middleware and caching differ between dev and production builds; test middleware-related findings on `build` + `start` |
| Django | `python manage.py migrate && python manage.py runserver 127.0.0.1:8000` | `DEBUG=False` for header and error-page findings |
| FastAPI / Flask | `uvicorn app:app --host 127.0.0.1` / `flask run` | |
| Spring Boot | `./mvnw spring-boot:run` or `./gradlew bootRun` | Use the default profile unless the finding is about another |
| Rails | `bin/rails db:setup && bin/rails s -b 127.0.0.1` | |
| Laravel | `php artisan migrate --seed && php artisan serve --host=127.0.0.1` | |
| Go | `go run ./cmd/...` | |

Seed accounts through the app's signup or seed commands: A1 and A2 in tenant A, B1 in tenant B, plus an admin only if bootstrapping needs one. Keep each account's session (cookie jar or token) in its own file under `security-audit/poc/live/`.

## Checks
- **Two-account IDOR**: as A1 create an object; replay A1's read, update, delete, export and share requests with A2's and B1's sessions, changing only the session. Do the same for every parallel path in [method-parallel-paths.md](method-parallel-paths.md) that has a cell for the object.
- **Function-level authorization**: replay an admin request with A1's session and with no session.
- **Race**: send 20 identical requests on an object A1 owns at once (`xargs -P 20 curl …` or a small script), then read the state once. Report the number that succeeded.
- **Route and parser differentials**: replay a blocked request with the variants from [method-parser-differentials.md](method-parser-differentials.md) (path forms, method, headers) and compare status codes and bodies.
- **Time-based injection**: compare response times for a 0-second and a 3-second delay expression, three times each.
- **SSRF**: start `python3 -m http.server 0 --bind 127.0.0.1` in a temp directory, point the feature at `http://127.0.0.1:<port>/sec-<id>` and look for the request in its log.
- **Cache**: send the request with the suspect header plus a cache-buster query, then the same URL without the header from a clean session; compare.

Record each check in `security-audit/poc/live-<SEC id>.md`: request (with session names, not raw tokens), response status and the relevant part of the body, and the conclusion.

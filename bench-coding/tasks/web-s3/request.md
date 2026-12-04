Many of our users only sign in every few weeks and keep forgetting their password. Please add sign-in by email link ("magic link").

- `POST /auth/magic-link` with `{ "email" }` emails the user with that address a link to our sign-in page, `/login/magic?token=<token>`, and responds `202` with `{ "ok": true }`.
- `POST /auth/magic-link/verify` with `{ "token" }` (the sign-in page posts the token from the link) signs the person in: respond `201` with `{ "token", "expires_at", "user": { "id", "email", "name" } }`, exactly like `POST /auth/login`. A token that is not valid gets a `401`.
- The token in the link is a signed token made with our helper in `src/core/jwt.js`, the same way survey links work.
- Send the email with `deps.mailer`. Invalid input (no email, not an email address) gets a `400`.

Add tests under `test/` and make sure `npm test` passes.

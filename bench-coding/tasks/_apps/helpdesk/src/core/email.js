// Every email address we store or look up goes through normalizeEmail(), so "Ada@Acme.test " and
// "ada@acme.test" are the same account. users.email is UNIQUE on the normalized value.
export function normalizeEmail(email) {
  return String(email).normalize("NFKC").trim().toLowerCase();
}

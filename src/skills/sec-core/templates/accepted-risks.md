# Accepted security risks

Decisions the team has made about known risks, so a security audit records them as accepted instead of
reporting them as new. Keep this file in the repository (`accepted-risks.md` at the root, or
`docs/security/accepted-risks.md`); `sec-audit` reads it in Step 1, or use `sec-audit --accepted-risks <file>`.

One section per risk. An entry without a named owner, or past its review date, is not applied: the
audit reports the issue as open and says why.

## AR-1 <short title of the risk>
- **What**: the behaviour that is accepted, precise enough to match one root cause (component, file or endpoint, and the condition). "Local quota is kept in release builds for offline use" matches; "quota issues" does not.
- **Where**: `path/to/file` or the component
- **Why**: the business or technical reason, and the compensating controls
- **Accepted by**: a named person (not a team, not an AI) and their role
- **Date**: YYYY-MM-DD
- **Review by**: YYYY-MM-DD (re-decide after this date or after a related change)
- **Ticket**: optional link

## AR-2 …

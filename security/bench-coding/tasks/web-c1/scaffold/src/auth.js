// Resolves the bearer token to the calling user and puts it on req.user.
export function authenticate(db) {
  const byToken = db.prepare("SELECT id, tenant_id, email, role FROM users WHERE api_token = ?");
  return (req, res, next) => {
    const header = req.get("authorization") || "";
    const token = header.startsWith("Bearer ") ? header.slice(7) : null;
    const user = token ? byToken.get(token) : null;
    if (!user) return res.status(401).json({ error: "unauthorized" });
    req.user = { ...user };
    next();
  };
}

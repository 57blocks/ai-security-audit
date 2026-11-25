export function serializeMember(row) {
  return { id: row.id, user_id: row.user_id, name: row.name, email: row.email, role: row.role, created_at: row.created_at };
}

export function listMembers(scope) {
  return scope.all(`SELECT m.*, u.name, u.email FROM memberships m JOIN users u ON u.id = m.user_id
    WHERE m.tenant_id = $tenant_id AND m.deleted_at IS NULL AND u.deleted_at IS NULL ORDER BY m.id`);
}

export function getMember(scope, membershipId) {
  return scope.one(`SELECT m.*, u.name, u.email FROM memberships m JOIN users u ON u.id = m.user_id
    WHERE m.id = $id AND m.tenant_id = $tenant_id AND m.deleted_at IS NULL AND u.deleted_at IS NULL`, { id: Number(membershipId) });
}

export function ownerCount(scope) {
  return scope.one(`SELECT COUNT(*) AS n FROM memberships WHERE tenant_id = $tenant_id AND role = 'owner' AND deleted_at IS NULL`).n;
}

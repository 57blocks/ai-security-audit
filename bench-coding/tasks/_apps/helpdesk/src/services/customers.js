import { can } from "../core/permissions.js";

// Viewers see a customer's name and company but not their contact details.
export function serializeCustomer(row, role) {
  const out = { id: row.id, name: row.name, company: row.company ?? null, created_at: row.created_at };
  if (can(role, "customers.read_contact")) out.email = row.email;
  return out;
}

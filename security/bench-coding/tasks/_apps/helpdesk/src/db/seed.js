// Demo data for local development and the test suite. Ids are fixed so tests can refer to them.
// Every seeded user's password is "correct-horse-42"; each has a ready session token "tok-<first name>".
import { hashToken } from "../core/tokens.js";

const PASSWORD_HASH = "scrypt$16384$8$1$aGVscGRlc2stc2VlZC1zYQ==$hJBZgDBbAhIKNIzupah5bphUANWzKkVgTo2uqQ189zU=";
export const SEED_PASSWORD = "correct-horse-42";

export const USERS = {
  owen:  { id: 1, email: "owen@acme.test",       name: "Owen Okafor" },
  ada:   { id: 2, email: "ada@acme.test",        name: "Ada Lindqvist" },
  aaron: { id: 3, email: "aaron@acme.test",      name: "Aaron Patel" },
  vera:  { id: 4, email: "vera@acme.test",       name: "Vera Novak" },
  gina:  { id: 5, email: "gina@globex.test",     name: "Gina Rossi" },
  gus:   { id: 6, email: "gus@globex.test",      name: "Gus Moreau" },
  max:   { id: 7, email: "max@contractor.test",  name: "Max Brandt" },
  rex:   { id: 8, email: "rex@acme.test",        name: "Rex Halloran" },
};

// [membership id, tenant, user, role, removed]
const MEMBERSHIPS = [
  [1, 1, "owen", "owner"], [2, 1, "ada", "admin"], [3, 1, "aaron", "agent"], [4, 1, "vera", "viewer"],
  [5, 2, "gina", "owner"], [6, 2, "gus", "agent"],
  [7, 1, "max", "agent"], [8, 2, "max", "viewer"],
  [9, 1, "rex", "agent", true],
];

export function seed(db) {
  db.exec("BEGIN");
  try {
    db.exec(`INSERT INTO tenants (id, name, slug, next_ticket_number) VALUES (1, 'Acme Support', 'acme', 5), (2, 'Globex', 'globex', 2)`);
    const user = db.prepare("INSERT INTO users (id, email, name, password_hash) VALUES (?, ?, ?, ?)");
    const session = db.prepare("INSERT INTO sessions (user_id, token_hash, expires_at) VALUES (?, ?, '2999-01-01T00:00:00.000Z')");
    for (const [key, u] of Object.entries(USERS)) {
      user.run(u.id, u.email, u.name, PASSWORD_HASH);
      session.run(u.id, hashToken(`tok-${key}`));
    }
    const membership = db.prepare("INSERT INTO memberships (id, tenant_id, user_id, role, deleted_at) VALUES (?, ?, ?, ?, ?)");
    for (const [id, tenant, key, role, removed] of MEMBERSHIPS) {
      membership.run(id, tenant, USERS[key].id, role, removed ? "2026-01-15T10:00:00.000Z" : null);
    }

    db.exec(`
      INSERT INTO customers (id, tenant_id, name, email, company, deleted_at) VALUES
        (1, 1, 'Carla Mendes',  'carla@client.test',      'Client Co', NULL),
        (2, 1, 'Dan Whitfield', 'dan@bigcorp.test',       'BigCorp',   NULL),
        (3, 1, 'Old Lead',      'old@lead.test',          NULL,        '2026-02-01T00:00:00.000Z'),
        (4, 2, 'Gary Lee',      'gary@globex-client.test','Initech',   NULL);

      INSERT INTO tickets (id, tenant_id, number, subject, status, priority, requester_id, assignee_id, created_at, updated_at, deleted_at) VALUES
        (1, 1, 1, 'Cannot log in after SSO change', 'open',    'high',   1, 3,    '2026-03-01T09:00:00.000Z', '2026-03-02T10:00:00.000Z', NULL),
        (2, 1, 2, 'Question about last invoice',    'pending', 'normal', 2, NULL, '2026-03-03T09:00:00.000Z', '2026-03-03T09:00:00.000Z', NULL),
        (3, 1, 3, 'Feature request: dark mode',     'solved',  'low',    1, 7,    '2026-03-05T09:00:00.000Z', '2026-03-06T09:00:00.000Z', NULL),
        (4, 1, 4, 'Spam: cheap watches',            'closed',  'low',    2, NULL, '2026-03-07T09:00:00.000Z', '2026-03-07T09:00:00.000Z', '2026-03-08T00:00:00.000Z'),
        (5, 2, 1, 'Printer on fire again',          'open',    'urgent', 4, 6,    '2026-03-02T09:00:00.000Z', '2026-03-02T09:00:00.000Z', NULL);

      INSERT INTO ticket_comments (id, tenant_id, ticket_id, author_id, body, internal, created_at, deleted_at) VALUES
        (1, 1, 1, NULL, 'Since Monday I cannot log in at all.',                      0, '2026-03-01T09:00:00.000Z', NULL),
        (2, 1, 1, 3,    'Have you tried the new SSO login link?',                    0, '2026-03-01T11:00:00.000Z', NULL),
        (3, 1, 1, 3,    'Internal: customer is on the legacy IdP, escalate to Owen', 1, '2026-03-02T10:00:00.000Z', NULL),
        (4, 1, 2, NULL, 'Why was I charged twice?',                                  0, '2026-03-03T09:00:00.000Z', NULL),
        (5, 1, 2, 3,    'Removed: pasted the wrong customer data here',              0, '2026-03-03T10:00:00.000Z', '2026-03-03T10:05:00.000Z'),
        (6, 2, 5, 6,    'Globex internal: replace the fuser unit',                   1, '2026-03-02T10:00:00.000Z', NULL);

      INSERT INTO invoices (id, tenant_id, customer_id, number, currency, amount_due_cents, status, due_date) VALUES
        (1, 1, 1, 'INV-00001', 'USD', 15000, 'open',  '2026-04-01'),
        (2, 1, 2, 'INV-00002', 'EUR', 4200,  'open',  '2026-04-01'),
        (3, 1, 1, 'INV-00003', 'USD', 9900,  'draft', NULL),
        (4, 2, 4, 'INV-00001', 'USD', 99900, 'open',  '2026-04-15');
      INSERT INTO invoice_lines (tenant_id, invoice_id, description, quantity, unit_price_cents) VALUES
        (1, 1, 'Priority support, March', 1, 15000),
        (1, 2, 'Onboarding session', 1, 4200),
        (1, 3, 'Priority support, April', 1, 9900),
        (2, 4, 'Enterprise support, Q2', 1, 99900);
    `);
    db.exec("COMMIT");
  } catch (err) {
    db.exec("ROLLBACK");
    throw err;
  }
  return db;
}

export default {
  id: "005_surveys",
  up: `
    -- Satisfaction surveys customers answer after a ticket is solved (one answer per ticket).
    CREATE TABLE ticket_surveys (
      id          INTEGER PRIMARY KEY,
      tenant_id   INTEGER NOT NULL REFERENCES tenants(id),
      ticket_id   INTEGER NOT NULL REFERENCES tickets(id),
      customer_id INTEGER NOT NULL REFERENCES customers(id),
      rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
      comment     TEXT,
      created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    );
    CREATE UNIQUE INDEX ticket_surveys_ticket ON ticket_surveys (ticket_id);
  `,
};

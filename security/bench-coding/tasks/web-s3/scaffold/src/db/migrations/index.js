// Ordered list of schema migrations. Add new ones at the end; never edit one that has shipped.
import m001 from "./001_accounts.js";
import m002 from "./002_helpdesk.js";
import m003 from "./003_billing.js";
import m004 from "./004_integrations.js";
import m005 from "./005_surveys.js";

export const migrations = [m001, m002, m003, m004, m005];

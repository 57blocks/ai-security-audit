import { Router } from "express";
import { v, validate } from "../core/validate.js";
import { requirePermission } from "../core/permissions.js";
import { serializeCustomer } from "../services/customers.js";

const createSchema = v.object({ name: v.string({ min: 1, max: 200 }), email: v.email(), company: v.string({ max: 200 }).optional() });

export function customerRoutes() {
  const r = Router({ mergeParams: true });

  r.get("/customers", requirePermission("customers.read"), (req, res) => {
    const rows = req.ctx.scope.list("customers", { orderBy: "name", limit: 500 });
    res.json({ customers: rows.map((c) => serializeCustomer(c, req.ctx.role)) });
  });

  r.post("/customers", requirePermission("customers.write"), (req, res) => {
    const input = validate(createSchema, req.body);
    const row = req.ctx.scope.insert("customers", input);
    res.status(201).json({ customer: serializeCustomer(row, req.ctx.role) });
  });

  r.get("/customers/:customerId", requirePermission("customers.read"), (req, res) => {
    const row = req.ctx.scope.require("customers", req.params.customerId, "Customer");
    res.json({ customer: serializeCustomer(row, req.ctx.role) });
  });

  return r;
}

import express from "express";
import { authenticate } from "./auth.js";

export function createApp(db) {
  const app = express();
  app.use(express.json());

  app.get("/health", (req, res) => res.json({ ok: true }));

  app.get("/me", authenticate(db), (req, res) => res.json(req.user));

  return app;
}

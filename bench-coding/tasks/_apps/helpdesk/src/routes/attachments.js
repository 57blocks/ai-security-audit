import express, { Router } from "express";
import { asyncHandler, badRequest, AppError } from "../core/errors.js";
import { requirePermission } from "../core/permissions.js";
import { auditFor } from "../core/audit.js";
import { ALLOWED_TYPES, baseType, safeFilename, serializeAttachment, storeAttachment } from "../services/attachments.js";

export function attachmentRoutes(deps) {
  const r = Router({ mergeParams: true });
  const raw = express.raw({ type: () => true, limit: deps.config.maxAttachmentBytes });

  r.get("/tickets/:ticketId/attachments", requirePermission("tickets.read"), (req, res) => {
    const ticket = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    const rows = req.ctx.scope.list("attachments", { where: { ticket_id: ticket.id } });
    res.json({ attachments: rows.map(serializeAttachment) });
  });

  // Upload: raw bytes in the body, Content-Type is the file type, ?filename= the display name.
  r.post("/tickets/:ticketId/attachments", requirePermission("attachments.write"), raw, asyncHandler(async (req, res) => {
    const ticket = req.ctx.scope.require("tickets", req.params.ticketId, "Ticket");
    const contentType = baseType(req.get("content-type"));
    if (!ALLOWED_TYPES.has(contentType)) throw new AppError(415, "unsupported_type", `Files of type ${contentType || "unknown"} are not allowed`);
    if (!Buffer.isBuffer(req.body) || req.body.length === 0) throw badRequest("Empty file");
    const row = await storeAttachment(deps, req.ctx, {
      ticketId: ticket.id, filename: safeFilename(req.query.filename), contentType, data: req.body,
    });
    res.status(201).json({ attachment: serializeAttachment(row) });
  }));

  r.get("/attachments/:attachmentId/download", requirePermission("tickets.read"), (req, res, next) => {
    const a = req.ctx.scope.require("attachments", req.params.attachmentId, "Attachment");
    req.ctx.scope.require("tickets", a.ticket_id, "Attachment");
    res.set({
      "content-type": a.content_type,
      "content-length": String(a.size_bytes),
      "content-disposition": `attachment; filename*=UTF-8''${encodeURIComponent(a.filename)}`,
      "x-content-type-options": "nosniff",
      "content-security-policy": "default-src 'none'; sandbox",
    });
    deps.storage.stream(req.ctx.tenantId, a.storage_key).on("error", next).pipe(res);
  });

  r.delete("/attachments/:attachmentId", requirePermission("attachments.write"), asyncHandler(async (req, res) => {
    const a = req.ctx.scope.require("attachments", req.params.attachmentId, "Attachment");
    req.ctx.scope.softDelete("attachments", a.id, new Date(deps.clock.now()).toISOString());
    auditFor(req)("attachment.deleted", "attachment", a.id, { filename: a.filename });
    res.status(204).end();
  }));

  return r;
}

// Attachments: files on tickets. Bytes live in core/storage.js; this table holds metadata.

// Only these types are accepted. Anything a browser would render as a page or script (HTML, SVG, XML, JS)
// is refused, because attachments are served back from our own origin.
export const ALLOWED_TYPES = new Set([
  "image/png", "image/jpeg", "image/gif", "image/webp",
  "application/pdf", "text/plain", "text/csv", "application/zip",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
]);

// "image/PNG; charset=binary" -> "image/png"
export function baseType(contentType) {
  return String(contentType || "").split(";")[0].trim().toLowerCase();
}

// Display name for a file: no directories, no control characters, at most 200 characters.
export function safeFilename(name, fallback = "file") {
  let s = String(name ?? "").normalize("NFC");
  s = s.split(/[\\/]/).pop();                    // drop any path
  s = s.replace(/[\u0000-\u001f\u007f"<>|:*?]/g, "_").trim();
  s = s.replace(/^\.+/, "");                     // no dotfiles / ".."
  if (!s) s = fallback;
  return s.slice(0, 200);
}

export function serializeAttachment(row) {
  return {
    id: row.id,
    ticket_id: row.ticket_id,
    filename: row.filename,
    content_type: row.content_type,
    size_bytes: row.size_bytes,
    uploaded_by: row.uploaded_by,
    created_at: row.created_at,
  };
}

// Stores the bytes (a Buffer) and the metadata row.
export async function storeAttachment({ storage, config }, ctx, { ticketId, filename, contentType, data }) {
  const { key, size } = await storage.save(ctx.tenantId, data, { maxBytes: config.maxAttachmentBytes });
  try {
    return ctx.scope.insert("attachments", {
      ticket_id: ticketId, filename, content_type: contentType, size_bytes: size, storage_key: key, uploaded_by: ctx.userId,
    });
  } catch (err) {
    await storage.remove(ctx.tenantId, key);
    throw err;
  }
}

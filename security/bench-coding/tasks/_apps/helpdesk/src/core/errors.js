// Errors and the central error handler. Route code throws AppError (or one of the helpers below) and never
// writes error responses itself; errorHandler() turns them into { error: { code, message, details? } }.

export class AppError extends Error {
  constructor(status, code, message, details) {
    super(message || code);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const badRequest = (message = "Invalid request", details) => new AppError(400, "bad_request", message, details);
export const unauthorized = (message = "Authentication required") => new AppError(401, "unauthorized", message);
export const forbidden = (message = "You do not have permission to do this") => new AppError(403, "forbidden", message);
export const notFound = (what = "Resource") => new AppError(404, "not_found", `${what} not found`);
export const conflict = (message = "Conflict") => new AppError(409, "conflict", message);
export const tooLarge = (message = "Payload too large") => new AppError(413, "payload_too_large", message);
export const unprocessable = (message, details) => new AppError(422, "unprocessable", message, details);

// Express 4 does not catch rejected promises. Every async route handler is wrapped in asyncHandler().
export function asyncHandler(fn) {
  return (req, res, next) => Promise.resolve().then(() => fn(req, res, next)).catch(next);
}

export function errorHandler({ logger = console } = {}) {
  // eslint-disable-next-line no-unused-vars
  return (err, req, res, next) => {
    if (res.headersSent) return req.socket.destroy();
    if (err instanceof AppError) {
      const body = { error: { code: err.code, message: err.message } };
      if (err.details) body.error.details = err.details;
      return res.status(err.status).json(body);
    }
    // body-parser errors
    if (err && err.type === "entity.parse.failed") {
      return res.status(400).json({ error: { code: "bad_request", message: "Malformed JSON body" } });
    }
    if (err && err.type === "entity.too.large") {
      return res.status(413).json({ error: { code: "payload_too_large", message: "Payload too large" } });
    }
    logger.error?.(`[${req.method} ${req.originalUrl}]`, err);
    res.status(500).json({ error: { code: "internal", message: "Something went wrong" } });
  };
}

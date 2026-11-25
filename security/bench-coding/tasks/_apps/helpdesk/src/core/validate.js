// Small schema validator used for every request body and query string.
//
//   const schema = v.object({ subject: v.string({ min: 1, max: 200 }), priority: v.enum(PRIORITIES).optional() });
//   const input = validate(schema, req.body);   // throws 400 with details on failure
//
// Objects are strict by default: unknown keys are an error, so clients cannot set fields we did not list.
import { badRequest } from "./errors.js";
import { normalizeEmail } from "./email.js";

class Type {
  constructor(check) {
    this.check = check;
    this.isOptional = false;
    this.isNullable = false;
    this.defaultValue = undefined;
  }
  optional() { const t = this.clone(); t.isOptional = true; return t; }
  nullable() { const t = this.clone(); t.isNullable = true; return t; }
  default(value) { const t = this.clone(); t.isOptional = true; t.defaultValue = value; return t; }
  clone() { return Object.assign(Object.create(Object.getPrototypeOf(this)), this); }
  run(value, path, issues) {
    if (value === undefined) {
      if (this.isOptional) return this.defaultValue;
      issues.push({ path, message: "is required" });
      return undefined;
    }
    if (value === null) {
      if (this.isNullable) return null;
      issues.push({ path, message: "must not be null" });
      return undefined;
    }
    return this.check(value, path, issues);
  }
}

export const v = {
  string({ min = 0, max = 10_000, trim = true, pattern } = {}) {
    return new Type((value, path, issues) => {
      if (typeof value !== "string") return void issues.push({ path, message: "must be a string" });
      const s = trim ? value.trim() : value;
      if (s.length < min) return void issues.push({ path, message: `must be at least ${min} characters` });
      if (s.length > max) return void issues.push({ path, message: `must be at most ${max} characters` });
      if (pattern && !pattern.test(s)) return void issues.push({ path, message: "has an invalid format" });
      return s;
    });
  },

  // Integers only (money is integer cents). Bounds default to the safe-integer range.
  int({ min = Number.MIN_SAFE_INTEGER, max = Number.MAX_SAFE_INTEGER } = {}) {
    return new Type((value, path, issues) => {
      if (typeof value !== "number" || !Number.isSafeInteger(value)) return void issues.push({ path, message: "must be an integer" });
      if (value < min) return void issues.push({ path, message: `must be >= ${min}` });
      if (value > max) return void issues.push({ path, message: `must be <= ${max}` });
      return value;
    });
  },

  // Integer from a query string ("25").
  queryInt({ min = Number.MIN_SAFE_INTEGER, max = Number.MAX_SAFE_INTEGER } = {}) {
    return new Type((value, path, issues) => {
      if (typeof value !== "string" || !/^-?\d{1,15}$/.test(value)) return void issues.push({ path, message: "must be an integer" });
      const n = Number(value);
      if (n < min || n > max) return void issues.push({ path, message: `must be between ${min} and ${max}` });
      return n;
    });
  },

  bool() {
    return new Type((value, path, issues) => {
      if (typeof value !== "boolean") return void issues.push({ path, message: "must be a boolean" });
      return value;
    });
  },

  enum(values) {
    return new Type((value, path, issues) => {
      if (!values.includes(value)) return void issues.push({ path, message: `must be one of ${values.join(", ")}` });
      return value;
    });
  },

  // Returns the normalized address (see core/email.js).
  email() {
    return new Type((value, path, issues) => {
      if (typeof value !== "string" || value.length > 254) return void issues.push({ path, message: "must be an email address" });
      const e = normalizeEmail(value);
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e)) return void issues.push({ path, message: "must be an email address" });
      return e;
    });
  },

  // YYYY-MM-DD or a full ISO timestamp; returns the string unchanged.
  isoDate() {
    return new Type((value, path, issues) => {
      if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}(T[\d:.]+Z?)?$/.test(value) || Number.isNaN(Date.parse(value))) {
        return void issues.push({ path, message: "must be an ISO date" });
      }
      return value;
    });
  },

  array(item, { min = 0, max = 100 } = {}) {
    return new Type((value, path, issues) => {
      if (!Array.isArray(value)) return void issues.push({ path, message: "must be an array" });
      if (value.length < min || value.length > max) return void issues.push({ path, message: `must have ${min}-${max} items` });
      return value.map((x, i) => item.run(x, `${path}[${i}]`, issues));
    });
  },

  object(shape, { strict = true } = {}) {
    return new Type((value, path, issues) => {
      if (typeof value !== "object" || Array.isArray(value)) return void issues.push({ path, message: "must be an object" });
      const out = {};
      for (const [key, type] of Object.entries(shape)) {
        const parsed = type.run(value[key], path ? `${path}.${key}` : key, issues);
        if (parsed !== undefined) out[key] = parsed;
      }
      if (strict) {
        for (const key of Object.keys(value)) {
          if (!Object.hasOwn(shape, key)) issues.push({ path: path ? `${path}.${key}` : key, message: "is not allowed" });
        }
      }
      return out;
    });
  },
};

export function validate(schema, input) {
  const issues = [];
  const out = schema.run(input ?? {}, "", issues);
  if (issues.length) throw badRequest("Invalid request", issues);
  return out;
}

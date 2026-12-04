// Injected so tests can move time. Use deps.clock.now() instead of Date.now() in application code.
export const systemClock = { now: () => Date.now() };

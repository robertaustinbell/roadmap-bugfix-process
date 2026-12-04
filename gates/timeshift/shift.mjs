// Shift the wall clock for every Date the test process creates (timeshift.py; probe only).
// SHIFT_MS wins over SHIFT_DAYS. Dates built from an explicit value are left alone.
// Date() called without new still returns the time now as a string, shifted (2026-12-04, self-run R20261204-1).
const off = Number(process.env.SHIFT_MS || 0) || Number(process.env.SHIFT_DAYS || 0) * 86400000;
if (off) {
  const R = Date;
  function D(...a) {
    if (!new.target) return new D().toString();
    return Reflect.construct(R, a.length === 0 ? [R.now() + off] : a, new.target);
  }
  Object.setPrototypeOf(D, R);
  D.prototype = Object.create(R.prototype, { constructor: { value: D, writable: true, configurable: true } });
  D.now = () => R.now() + off;
  globalThis.Date = D;
}

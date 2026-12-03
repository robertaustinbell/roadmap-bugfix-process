// Shift the wall clock for every Date the test process creates (timeshift.py; probe only).
// SHIFT_MS wins over SHIFT_DAYS. Dates built from an explicit value are left alone.
const off = Number(process.env.SHIFT_MS || 0) || Number(process.env.SHIFT_DAYS || 0) * 86400000;
if (off) {
  const R = Date;
  class D extends R { constructor(...a) { if (a.length === 0) super(R.now() + off); else super(...a); } static now() { return R.now() + off; } }
  globalThis.Date = D;
}

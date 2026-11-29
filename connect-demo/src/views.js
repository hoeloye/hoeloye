/**
 * ── VIEWS ────────────────────────────────────────────────────────────────
 * Plain server-rendered HTML. No template engine, no client framework: the
 * point of this sample is the Stripe calls, and a build step would only get
 * in the way of reading them.
 */

/** Escape anything that came from a user or from the API before printing it. */
export const esc = (s) =>
  String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export const money = (amount, currency = 'usd') =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: currency.toUpperCase() })
    .format((amount ?? 0) / 100);

export function layout({ title, active = '', body }) {
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>${esc(title)} — Connect demo</title>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;1,300&family=Inter:wght@300;400;500&display=swap" rel="stylesheet"/>
<link rel="stylesheet" href="/styles.css"/>
</head><body><div class="wrap">
<nav>
  <a href="/" class="${active === 'sellers' ? 'on' : ''}">Sellers</a>
  <a href="/products" class="${active === 'products' ? 'on' : ''}">Products</a>
  <a href="/storefront" class="${active === 'storefront' ? 'on' : ''}">Storefront</a>
</nav>
${body}
</div></body></html>`;
}

/** Render an error in the page rather than dumping a stack trace at the user. */
export function errorBox(message) {
  return message ? `<div class="err">${esc(message)}</div>` : '';
}

/**
 * Turn the live account status into something a seller can act on.
 * Derived fresh from the API every time; never read from our own database.
 */
export function statusPill(status) {
  if (!status) return '<span class="pill warn">Unknown</span>';
  if (status.readyToReceivePayments && status.onboardingComplete)
    return '<span class="pill ok">Ready for payouts</span>';
  if (status.onboardingComplete)
    return '<span class="pill warn">Onboarded, payouts pending</span>';
  return '<span class="pill bad">Onboarding incomplete</span>';
}

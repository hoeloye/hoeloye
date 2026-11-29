import Stripe from 'stripe';

/**
 * ── THE STRIPE CLIENT ────────────────────────────────────────────────────
 * One client, created once, used for every request in this app.
 *
 * We deliberately do NOT pass an apiVersion. The SDK already pins the
 * version it was built against (23.2.0 ships 2026-11-18.endive), and
 * overriding it by hand is how you end up with a response shape the SDK
 * cannot parse.
 */

/** Small helper so a missing value fails loudly and tells you how to fix it. */
function required(name, hint) {
  const value = process.env[name];
  if (!value || !value.trim()) {
    throw new Error(
      `\n\nMissing ${name}.\n` +
      `  ${hint}\n` +
      `  Copy .env.example to .env and fill it in, or export it in your shell.\n`
    );
  }
  return value.trim();
}

// ── FILL THIS IN ─────────────────────────────────────────────────────────
// STRIPE_SECRET_KEY: your PLATFORM account's secret key, from
// https://dashboard.stripe.com/test/apikeys. Use a TEST key (sk_test_...).
export const STRIPE_SECRET_KEY = required(
  'STRIPE_SECRET_KEY',
  'Your platform secret key from https://dashboard.stripe.com/test/apikeys (starts with sk_test_).'
);

// This demo onboards real accounts and takes real money if you point it at a
// live key. Refuse by default rather than find out afterwards.
if (STRIPE_SECRET_KEY.startsWith('sk_live_') && process.env.ALLOW_LIVE_MODE !== 'true') {
  throw new Error(
    '\n\nSTRIPE_SECRET_KEY is a LIVE key.\n' +
    '  This sample creates accounts and charges cards. Use a test key (sk_test_...).\n' +
    '  If you really mean to run it live, set ALLOW_LIVE_MODE=true.\n'
  );
}

export const stripeClient = new Stripe(STRIPE_SECRET_KEY);

/**
 * The platform's cut of each sale, in percent. With a destination charge the
 * customer pays the full price, Stripe moves the remainder to the seller, and
 * this much stays on the platform.
 */
export const PLATFORM_FEE_PERCENT = Number(process.env.PLATFORM_FEE_PERCENT ?? 10);

/**
 * Public base URL. Stripe redirects back here after onboarding and checkout,
 * so it has to be reachable from a browser.
 *
 * The default follows PORT, so changing the port does not silently leave the
 * return URLs pointing at a different server than the one that is running.
 */
export const PORT = Number(process.env.PORT ?? 4242);
export const APP_URL = (process.env.APP_URL ?? `http://localhost:${PORT}`).replace(/\/$/, '');

/**
 * Webhook signing secret. Read lazily: you can run the whole onboarding and
 * checkout flow without it, and only the webhook route needs it, so a missing
 * value should fail there rather than stop the server booting.
 */
export function webhookSecret() {
  return required(
    'STRIPE_WEBHOOK_SECRET',
    'Run: stripe listen --thin-events "v2.core.account[requirements].updated,v2.core.account[configuration.recipient].capability_status_updated" --forward-thin-to http://localhost:4242/webhook\n' +
    '  The CLI prints a whsec_... secret when it starts. That is this value.'
  );
}

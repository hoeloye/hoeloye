import 'dotenv/config';
import express from 'express';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * ── SERVER ───────────────────────────────────────────────────────────────
 * Three flows, in the order a marketplace actually needs them:
 *
 *   1. Onboard a seller        -> src/routes/onboarding.js
 *   2. Create products         -> src/routes/products.js
 *   3. Sell them               -> src/routes/storefront.js
 *   + react to account changes -> src/routes/webhooks.js
 *
 * Importing stripe-client first means a missing or live API key stops the
 * process here, with an explanation, rather than at the first request.
 */
import { APP_URL, PORT, PLATFORM_FEE_PERCENT, STRIPE_SECRET_KEY } from './stripe-client.js';
import { webhooksRouter } from './routes/webhooks.js';
import { onboardingRouter } from './routes/onboarding.js';
import { productsRouter } from './routes/products.js';
import { storefrontRouter } from './routes/storefront.js';
import { layout, esc } from './views.js';

const app = express();
const here = dirname(fileURLToPath(import.meta.url));

// ORDER MATTERS. The webhook needs the raw body for signature verification,
// so it has to be mounted before any body parser that would consume it.
app.use(webhooksRouter);

app.use(express.urlencoded({ extended: false }));
app.use(express.static(join(here, '..', 'public')));

app.use(onboardingRouter);
app.use(productsRouter);
app.use(storefrontRouter);

/**
 * Show Stripe's own message rather than a blank 500. Stripe's errors are
 * unusually good at saying what to change, and hiding them helps nobody.
 */
app.use((err, _req, res, _next) => {
  console.error(err);
  const detail = err?.raw?.message ?? err?.message ?? 'Unknown error';
  res.status(500).send(layout({
    title: 'Error',
    body: `
      <p class="k">Something went wrong</p>
      <h1>That didn't <em>work.</em></h1>
      <div class="err"><code>${esc(detail)}</code></div>
      <a class="btn" href="/">Back &rarr;</a>`,
  }));
});

app.listen(PORT, () => {
  const mode = STRIPE_SECRET_KEY.startsWith('sk_live_') ? 'LIVE' : 'test';
  console.log(`\n  Connect demo listening on ${APP_URL}  (${mode} mode)`);
  console.log(`  Platform fee: ${PLATFORM_FEE_PERCENT}%`);
  console.log(`\n  1. Sellers     ${APP_URL}/`);
  console.log(`  2. Products    ${APP_URL}/products`);
  console.log(`  3. Storefront  ${APP_URL}/storefront`);
  if (!process.env.STRIPE_WEBHOOK_SECRET) {
    console.log('\n  No STRIPE_WEBHOOK_SECRET set. Onboarding and checkout still work;');
    console.log('  /webhook will return 500 until you start the Stripe CLI and set it.');
  }
  console.log('');
});

import { Router } from 'express';
import { stripeClient, APP_URL, PLATFORM_FEE_PERCENT } from '../stripe-client.js';
import { listUsers } from '../store.js';
import { listProducts, sellerIdOf } from './products.js';
import { fetchAccountStatus } from './onboarding.js';
import { layout, esc, money, errorBox } from '../views.js';

export const storefrontRouter = Router();

/**
 * ── THE STOREFRONT ───────────────────────────────────────────────────────
 * Everything on sale, from every seller, in one place — which is the whole
 * point of a marketplace.
 */
storefrontRouter.get('/storefront', async (req, res, next) => {
  try {
    const sellers = listUsers();
    const products = await listProducts();

    // Which sellers can actually be paid right now? A product whose seller
    // has not finished onboarding cannot take a destination charge, so we
    // show it as unavailable rather than letting the buyer hit an error at
    // the checkout page.
    const payable = new Map(
      await Promise.all(
        sellers.map(async (s) => {
          try {
            const { readyToReceivePayments } = await fetchAccountStatus(s.stripeAccountId);
            return [s.stripeAccountId, readyToReceivePayments];
          } catch {
            return [s.stripeAccountId, false];
          }
        })
      )
    );

    const cards = products.map((p) => {
      const price = p.default_price;
      const accountId = sellerIdOf(p);
      const seller = sellers.find((s) => s.stripeAccountId === accountId);
      const canBuy = payable.get(accountId) === true && price;
      const fee = price ? Math.round((price.unit_amount * PLATFORM_FEE_PERCENT) / 100) : 0;

      return `
        <div class="card">
          <p class="k">${esc(seller?.displayName ?? 'Unknown seller')}</p>
          <h2>${esc(p.name)}</h2>
          <p class="muted">${esc(p.description ?? '')}</p>
          <p class="price" style="margin-top:1rem">${price ? money(price.unit_amount, price.currency) : '—'}</p>
          <p class="muted">Platform fee ${PLATFORM_FEE_PERCENT}% &middot; ${money(fee, price?.currency)}
             to us, ${money((price?.unit_amount ?? 0) - fee, price?.currency)} to the seller</p>
          ${canBuy ? `
            <form method="post" action="/checkout">
              <input type="hidden" name="productId" value="${esc(p.id)}"/>
              <button type="submit">Buy now &rarr;</button>
            </form>`
          : `<p class="muted" style="margin-top:1rem">Unavailable: this seller has not finished
             onboarding, so there is nowhere to send their share.</p>`}
        </div>`;
    }).join('');

    res.send(layout({
      title: 'Storefront',
      active: 'storefront',
      body: `
        <p class="k">Shop</p>
        <h1>Every product, every <em>seller.</em></h1>
        <p class="lede">Checkout is Stripe-hosted. Each purchase is a destination charge: the
        buyer pays the platform, the platform keeps its fee, and Stripe moves the rest to the
        seller's account.</p>
        ${errorBox(req.query.error)}
        <div class="grid">${cards || '<p class="muted">Nothing on sale yet.</p>'}</div>`,
    }));
  } catch (err) { next(err); }
});

/**
 * ── PROCESS THE CHARGE ───────────────────────────────────────────────────
 *
 * A DESTINATION CHARGE. The payment is created on the platform account, so
 * the platform owns the relationship with the buyer and carries the risk.
 * Stripe then transfers the balance, less our application fee, to the
 * connected account.
 *
 *   buyer pays unit_amount
 *     -> application_fee_amount stays with the platform
 *     -> the remainder lands on transfer_data.destination
 */
storefrontRouter.post('/checkout', async (req, res, next) => {
  try {
    const { productId } = req.body;

    // Re-read the product from Stripe rather than trusting a price posted by
    // the browser. Never let the client tell you what something costs.
    const product = await stripeClient.products.retrieve(productId, { expand: ['default_price'] });
    const price = product.default_price;
    const destination = sellerIdOf(product);

    if (!price) throw new Error(`Product ${productId} has no default price.`);
    if (!destination) throw new Error(`Product ${productId} is not linked to a connected account.`);

    const applicationFeeAmount = Math.round((price.unit_amount * PLATFORM_FEE_PERCENT) / 100);

    const session = await stripeClient.checkout.sessions.create({
      mode: 'payment',
      line_items: [
        {
          // Referencing the existing Price keeps the catalogue as the single
          // source of truth. Inline price_data would work too, but then the
          // amount lives in two places and can drift.
          price: price.id,
          quantity: 1,
        },
      ],
      payment_intent_data: {
        application_fee_amount: applicationFeeAmount,
        transfer_data: { destination },
      },
      success_url: `${APP_URL}/success?session_id={CHECKOUT_SESSION_ID}`,
      cancel_url: `${APP_URL}/storefront`,
    });

    res.redirect(303, session.url);
  } catch (err) { next(err); }
});

// ── After payment ────────────────────────────────────────────────────────
storefrontRouter.get('/success', async (req, res, next) => {
  try {
    const session = await stripeClient.checkout.sessions.retrieve(req.query.session_id, {
      expand: ['payment_intent', 'line_items'],
    });
    const pi = session.payment_intent;
    const item = session.line_items?.data?.[0];

    res.send(layout({
      title: 'Thank you',
      active: 'storefront',
      body: `
        <p class="k">Payment complete</p>
        <h1>Thank <em>you.</em></h1>
        <div class="card">
          <ul>
            <li>Item: ${esc(item?.description ?? 'n/a')}</li>
            <li>Paid: ${money(session.amount_total, session.currency)}</li>
            <li>Platform fee: ${money(pi?.application_fee_amount ?? 0, session.currency)}</li>
            <li>Transferred to: <code>${esc(pi?.transfer_data?.destination ?? 'n/a')}</code></li>
            <li>Session: <code>${esc(session.id)}</code></li>
          </ul>
          <a class="btn" href="/storefront">Back to the storefront &rarr;</a>
        </div>
        <p class="note">In production, treat <code>checkout.session.completed</code> from a webhook
        as the moment an order is real. A buyer can close this page before it ever loads.</p>`,
    }));
  } catch (err) { next(err); }
});

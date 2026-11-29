import { Router } from 'express';
import { stripeClient } from '../stripe-client.js';
import { listUsers, getUser } from '../store.js';
import { layout, esc, money, errorBox } from '../views.js';

export const productsRouter = Router();

/**
 * ── PRODUCTS LIVE ON THE PLATFORM ────────────────────────────────────────
 *
 * Every product is created on the PLATFORM account, not on the seller's
 * account. That is what "the platform is responsible for pricing" means: we
 * own the catalogue, we set the price, and we decide the fee.
 *
 * Because the product is ours, nothing about it says which seller it belongs
 * to — so we record that ourselves, in metadata. Metadata is enough for a
 * sample; in a real app you would keep this in your own database and treat
 * metadata as a convenience copy.
 */
const SELLER_KEY = 'connected_account_id';

/** Fetch the catalogue, with prices expanded so we can show and charge them. */
export async function listProducts() {
  const products = await stripeClient.products.list({
    active: true,
    limit: 100,
    expand: ['data.default_price'],
  });
  // Only products this demo created, i.e. ones tagged with a seller.
  return products.data.filter((p) => p.metadata?.[SELLER_KEY]);
}

export const sellerIdOf = (product) => product.metadata?.[SELLER_KEY];

productsRouter.get('/products', async (req, res, next) => {
  try {
    const [sellers, products] = await Promise.all([
      Promise.resolve(listUsers()),
      listProducts(),
    ]);

    const options = sellers
      .map((s) => `<option value="${esc(s.stripeAccountId)}">${esc(s.displayName)}</option>`)
      .join('');

    const rows = products.map((p) => {
      const price = p.default_price;
      const seller = sellers.find((s) => s.stripeAccountId === sellerIdOf(p));
      return `
        <div class="card">
          <div class="row">
            <div>
              <h2>${esc(p.name)}</h2>
              <p class="muted">${esc(p.description ?? '')}</p>
              <p class="muted" style="margin-top:.5rem">Seller: ${esc(seller?.displayName ?? sellerIdOf(p))}</p>
            </div>
            <p class="price">${price ? money(price.unit_amount, price.currency) : '—'}</p>
          </div>
        </div>`;
    }).join('');

    res.send(layout({
      title: 'Products',
      active: 'products',
      body: `
        <p class="k">Catalogue</p>
        <h1>Create a <em>product.</em></h1>
        <p class="lede">Products are created on the platform account and tagged with the
        connected account that sells them. The platform sets the price; the seller is paid
        through a destination charge at checkout.</p>
        ${errorBox(req.query.error)}
        <div class="card">
          <h2>New product</h2>
          ${sellers.length ? `
          <form method="post" action="/products">
            <label for="name">Name</label>
            <input id="name" name="name" required placeholder="Recomposition, 8-week programme"/>
            <label for="description">Description</label>
            <textarea id="description" name="description" rows="2"
              placeholder="Lose fat and build muscle at the same time."></textarea>
            <label for="amount">Price (in the currency's major unit, e.g. 36.00)</label>
            <input id="amount" name="amount" required placeholder="36.00" inputmode="decimal"/>
            <label for="currency">Currency</label>
            <input id="currency" name="currency" value="usd" required/>
            <label for="sellerId">Sells on behalf of</label>
            <select id="sellerId" name="sellerId" required>${options}</select>
            <button type="submit">Create product &rarr;</button>
          </form>`
          : '<p class="muted">Create a seller first — a product needs an account to pay out to.</p>'}
        </div>
        ${rows || '<p class="muted">No products yet.</p>'}`,
    }));
  } catch (err) { next(err); }
});

productsRouter.post('/products', async (req, res, next) => {
  try {
    const { name, description, amount, currency, sellerId } = req.body;

    // Money is handled in the smallest currency unit everywhere in the Stripe
    // API. Convert once, here, and never pass a float to Stripe.
    const priceInCents = Math.round(Number(amount) * 100);
    if (!Number.isFinite(priceInCents) || priceInCents <= 0) {
      return res.redirect('/products?error=' + encodeURIComponent(`"${amount}" is not a valid price.`));
    }
    if (!sellerId) {
      return res.redirect('/products?error=' + encodeURIComponent('Pick a seller for this product.'));
    }

    await stripeClient.products.create({
      name: name.trim(),
      description: description?.trim() || undefined,
      // default_price_data creates the Price alongside the Product, so there
      // is one object to reference at checkout instead of two to keep in step.
      default_price_data: {
        unit_amount: priceInCents,
        currency: (currency || 'usd').trim().toLowerCase(),
      },
      // The seller mapping. Without this the storefront cannot work out where
      // the money for this product should go.
      metadata: { [SELLER_KEY]: sellerId },
    });

    res.redirect('/products');
  } catch (err) { next(err); }
});

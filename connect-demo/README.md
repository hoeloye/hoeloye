# Stripe Connect sample integration

A working marketplace in three flows: onboard sellers, create products, sell them
with a destination charge. Styled to match astrobodyshop.fit so it reads as part
of the same product.

Built on **stripe-node 23.2.0**, which pins API version `2026-11-18.endive`
itself. Nothing in this app sets `apiVersion` by hand, and nothing should:
overriding it is how you get a response the SDK cannot parse.

## Run it

```bash
cd connect-demo
npm install
cp .env.example .env     # then fill in STRIPE_SECRET_KEY
npm start                # http://localhost:4242
```

Every value you need to supply is marked in `.env.example`. A missing one fails
with a message telling you where to get it, rather than a stack trace.

The app refuses to boot with a live key unless you set `ALLOW_LIVE_MODE=true`.
It creates real accounts and charges real cards, so that catch is deliberate.

### Webhooks

Onboarding and checkout work without this. Set it up when you want to react to
requirement changes.

```bash
stripe listen \
  --thin-events 'v2.core.account[requirements].updated,v2.core.account[configuration.recipient].capability_status_updated' \
  --forward-thin-to http://localhost:4242/webhook
```

The CLI prints a `whsec_...` secret. Put it in `.env` as `STRIPE_WEBHOOK_SECRET`.

In the Dashboard the equivalent is Developers → Webhooks → **Add destination**,
events from **Connected accounts**, and under *Show advanced options* set the
payload style to **Thin**.

## What each file does

| File | Role |
| --- | --- |
| `src/stripe-client.js` | The one Stripe client. Config validation and the live-key guard. |
| `src/store.js` | Stand-in database. Holds only the user → account ID mapping. |
| `src/routes/onboarding.js` | Create V2 accounts, mint account links, read live status. |
| `src/routes/products.js` | Platform-level products tagged with their seller. |
| `src/routes/storefront.js` | The shop, and the destination charge. |
| `src/routes/webhooks.js` | Thin event verification and dispatch. |
| `src/views.js`, `public/styles.css` | Server-rendered HTML, no build step. |

## Decisions worth knowing about

**No top-level `type` on accounts.** V2 replaced `express` / `standard` /
`custom` with `dashboard` plus `configuration`. Passing `type` is the most
common V2 migration error.

**The platform collects fees and absorbs losses.** Set in
`defaults.responsibilities`. That is what entitles the platform to set prices
and take a cut.

**Account status is never cached.** Every page reads it from the Accounts API
with `include: ['configuration.recipient', 'requirements']`. Requirements change
without you doing anything, so a stored "verified" flag goes stale silently and
you find out when a payout fails.

**Products belong to the platform, not the seller.** The seller is recorded in
product metadata as `connected_account_id`. In a real app keep that mapping in
your own database and treat metadata as a convenience copy.

**Checkout references the existing Price** rather than inlining `price_data`,
so the catalogue stays the single source of truth for what something costs. The
product is also re-read from Stripe at checkout — the browser never gets to say
what the price is.

**The webhook is mounted before the body parser.** Signature verification runs
against the exact bytes Stripe sent; a parsed-and-restringified body fails every
time.

## One correction to the brief

The integration notes call `stripeClient.parseThinEvent(...)`. That method no
longer exists — it was renamed to **`parseEventNotification(body, signature,
secret)`**, and the `Stripe.ThinEvent` type was removed with it. This app uses
the current name. `parseThinEvent` would throw "is not a function" on the first
delivery.

The SDK also offers `client.notificationHandler(secret, fallback)` with
`.on(type, cb)` if you prefer dispatch handled for you; `src/routes/webhooks.js`
dispatches explicitly because it is easier to read in a sample.

## What has and has not been tested

Verified here: the server boots, every page renders, config errors are
helpful, and the webhook round-trip works — a tampered signature is rejected
with 400 and a valid one is accepted with 200 off the raw body.

Not verified here: the Stripe API calls themselves. This sandbox blocks
outbound `api.stripe.com`, so account creation, onboarding links, product
creation and checkout have not been run against the real API. They follow the
documented V2 shapes and the SDK accepts them, but run through the flow once
with your own test key before trusting it.

import { Router } from 'express';
import { randomUUID } from 'node:crypto';
import { stripeClient, APP_URL } from '../stripe-client.js';
import { listUsers, getUser, saveUser } from '../store.js';
import { layout, esc, errorBox, statusPill } from '../views.js';

export const onboardingRouter = Router();

/**
 * ── STEP 1: CREATE A CONNECTED ACCOUNT ───────────────────────────────────
 *
 * This uses the V2 Accounts API. A few things are worth calling out, because
 * they are the decisions that shape everything downstream:
 *
 *  • There is no top-level `type`. V1's 'express' / 'standard' / 'custom'
 *    have been replaced by `dashboard` plus a set of `configuration`s. Passing
 *    `type` here is the single most common mistake when moving to V2.
 *
 *  • `dashboard: 'express'` gives the seller a Stripe-hosted dashboard to see
 *    their payouts, without you building one.
 *
 *  • `defaults.responsibilities` is what makes this a PLATFORM-priced
 *    marketplace. 'application' means we collect the fees and we eat the
 *    losses — which is what lets us set prices and take a cut below.
 *
 *  • The `recipient` configuration with `stripe_transfers` requested is what
 *    allows money to be moved to this account at all. Without it, the
 *    destination charge later has nowhere to land.
 *
 * Full object: https://docs.stripe.com/api/v2/core/accounts/object
 */
async function createConnectedAccount({ displayName, contactEmail }) {
  return stripeClient.v2.core.accounts.create({
    display_name: displayName,
    contact_email: contactEmail,
    identity: {
      country: 'us',
    },
    dashboard: 'express',
    defaults: {
      responsibilities: {
        fees_collector: 'application',
        losses_collector: 'application',
      },
    },
    configuration: {
      recipient: {
        capabilities: {
          stripe_balance: {
            stripe_transfers: {
              requested: true,
            },
          },
        },
      },
    },
  });
}

/**
 * ── STEP 2: READ THE ACCOUNT'S REAL STATUS ───────────────────────────────
 *
 * Always from the API, never from our own records. Requirements change
 * without us doing anything — regulators, card networks and banks all move
 * the goalposts — so a cached "verified" flag goes stale silently.
 *
 * `include` is required: configuration and requirements are not returned
 * unless you ask for them.
 */
export async function fetchAccountStatus(stripeAccountId) {
  const account = await stripeClient.v2.core.accounts.retrieve(stripeAccountId, {
    include: ['configuration.recipient', 'requirements'],
  });

  // Can money actually reach this account yet?
  const readyToReceivePayments =
    account?.configuration?.recipient?.capabilities?.stripe_balance?.stripe_transfers?.status ===
    'active';

  // Is Stripe still waiting on information from the seller?
  const requirementsStatus = account.requirements?.summary?.minimum_deadline?.status;
  const onboardingComplete =
    requirementsStatus !== 'currently_due' && requirementsStatus !== 'past_due';

  return { account, readyToReceivePayments, requirementsStatus, onboardingComplete };
}

/**
 * ── STEP 3: SEND THE SELLER THROUGH ONBOARDING ───────────────────────────
 *
 * An Account Link is a short-lived, single-use URL. Create a fresh one every
 * time the seller clicks the button — you cannot store and reuse these.
 *
 * `refresh_url` is where Stripe sends them if the link has expired by the
 * time they open it; it should just mint another one and bounce them onward.
 */
async function createOnboardingLink(stripeAccountId) {
  return stripeClient.v2.core.accountLinks.create({
    account: stripeAccountId,
    use_case: {
      type: 'account_onboarding',
      account_onboarding: {
        configurations: ['recipient'],
        refresh_url: `${APP_URL}/onboard/${stripeAccountId}/refresh`,
        return_url: `${APP_URL}/?accountId=${stripeAccountId}`,
      },
    },
  });
}

// ── UI: the seller list, each with live status ───────────────────────────
onboardingRouter.get('/', async (req, res, next) => {
  try {
    const users = listUsers();

    // Status is fetched per seller, in parallel, on every page load.
    const rows = await Promise.all(
      users.map(async (user) => {
        try {
          return { user, status: await fetchAccountStatus(user.stripeAccountId) };
        } catch (err) {
          // One unreachable account should not blank the whole page.
          return { user, status: null, error: err.message };
        }
      })
    );

    const cards = rows.map(({ user, status, error }) => `
      <div class="card">
        <div class="row">
          <div>
            <p class="k">Seller</p>
            <h2>${esc(user.displayName)}</h2>
            <p class="muted">${esc(user.email)}</p>
            <p class="muted"><code>${esc(user.stripeAccountId)}</code></p>
          </div>
          <div style="text-align:right">
            ${statusPill(status)}
            ${error ? `<p class="muted" style="margin-top:.5rem">${esc(error)}</p>` : ''}
          </div>
        </div>
        ${status ? `
        <ul style="margin-top:1rem">
          <li>Transfers capability: ${status.readyToReceivePayments ? 'active' : 'not active yet'}</li>
          <li>Outstanding requirements: ${esc(status.requirementsStatus ?? 'none reported')}</li>
        </ul>` : ''}
        <form method="post" action="/onboard/${encodeURIComponent(user.stripeAccountId)}">
          <button type="submit">
            ${status?.onboardingComplete ? 'Update details' : 'Onboard to collect payments'} &rarr;
          </button>
        </form>
      </div>`).join('');

    res.send(layout({
      title: 'Sellers',
      active: 'sellers',
      body: `
        <p class="k">Connect</p>
        <h1>Onboard a <em>seller.</em></h1>
        <p class="lede">Creates a V2 connected account with the platform as fees and losses
        collector, then sends the seller through Stripe-hosted onboarding. Every status on this
        page is read live from the Accounts API, never from our database.</p>
        ${errorBox(req.query.error)}
        <div class="card">
          <h2>New seller</h2>
          <form method="post" action="/sellers">
            <label for="displayName">Display name</label>
            <input id="displayName" name="displayName" required placeholder="Ayo Balogun"/>
            <label for="email">Contact email</label>
            <input id="email" name="email" type="email" required placeholder="seller@example.com"/>
            <button type="submit">Create connected account &rarr;</button>
          </form>
        </div>
        ${cards || '<p class="muted">No sellers yet. Create one above.</p>'}`,
    }));
  } catch (err) { next(err); }
});

// ── Create the account, then remember which user it belongs to ───────────
onboardingRouter.post('/sellers', async (req, res, next) => {
  try {
    const { displayName, email } = req.body;
    if (!displayName?.trim() || !email?.trim()) {
      return res.redirect('/?error=' + encodeURIComponent('Name and email are both required.'));
    }

    const account = await createConnectedAccount({
      displayName: displayName.trim(),
      contactEmail: email.trim(),
    });

    // THE ONE THING YOU MUST PERSIST: user -> Stripe account ID.
    saveUser({
      id: randomUUID(),
      displayName: displayName.trim(),
      email: email.trim(),
      stripeAccountId: account.id,
    });

    res.redirect('/');
  } catch (err) { next(err); }
});

// ── Mint a fresh onboarding link and send the seller to Stripe ───────────
onboardingRouter.post('/onboard/:accountId', async (req, res, next) => {
  try {
    const link = await createOnboardingLink(req.params.accountId);
    res.redirect(303, link.url);
  } catch (err) { next(err); }
});

// Stripe sends the seller here when a link expired before they opened it.
onboardingRouter.get('/onboard/:accountId/refresh', async (req, res, next) => {
  try {
    const link = await createOnboardingLink(req.params.accountId);
    res.redirect(303, link.url);
  } catch (err) { next(err); }
});

export { getUser };

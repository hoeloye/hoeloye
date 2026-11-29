import { Router } from 'express';
import express from 'express';
import { stripeClient, webhookSecret } from '../stripe-client.js';
import { findUserByAccountId } from '../store.js';
import { fetchAccountStatus } from './onboarding.js';

export const webhooksRouter = Router();

/**
 * ── LISTENING FOR REQUIREMENT CHANGES ────────────────────────────────────
 *
 * Account requirements change on their own — regulators, card networks and
 * banks all move the goalposts after a seller is onboarded. If you only ever
 * check at onboarding time, you will eventually try to pay someone Stripe
 * has quietly restricted.
 *
 * V2 accounts emit THIN events. A thin event is a notification, not a
 * payload: it tells you something happened and which object it happened to,
 * and you fetch the detail yourself. That is deliberate — it means the
 * webhook body never carries data you were not entitled to at delivery time.
 *
 * NOTE ON THE SDK: older docs and samples call `stripeClient.parseThinEvent()`.
 * That method was renamed. In stripe-node 23.x it is
 * `stripeClient.parseEventNotification(body, signature, secret)`, and the
 * `Stripe.ThinEvent` type is gone. Calling parseThinEvent here would throw
 * "is not a function" at the first delivery.
 *
 * Set the listener up locally with:
 *
 *   stripe listen \
 *     --thin-events 'v2.core.account[requirements].updated,v2.core.account[configuration.recipient].capability_status_updated' \
 *     --forward-thin-to http://localhost:4242/webhook
 *
 * In the Dashboard: Developers -> Webhooks -> Add destination, events from
 * "Connected accounts", payload style "Thin".
 */

/** Handlers, one per event type. Add to this map as you subscribe to more. */
const handlers = {
  /** The seller owes Stripe new information, or has stopped owing it. */
  'v2.core.account[requirements].updated': async (event, accountId) => {
    const user = findUserByAccountId(accountId);
    const status = await fetchAccountStatus(accountId);

    if (!status.onboardingComplete) {
      // Real app: email them, or flag the account in your admin UI. The point
      // is that you now know before a payout fails rather than after.
      console.log(
        `  [requirements] ${user?.displayName ?? accountId} has outstanding requirements ` +
        `(${status.requirementsStatus}). Prompt them to re-run onboarding.`
      );
    } else {
      console.log(`  [requirements] ${user?.displayName ?? accountId} is clear.`);
    }
  },

  /** A capability flipped — most importantly, whether we can transfer money. */
  'v2.core.account[configuration.recipient].capability_status_updated': async (event, accountId) => {
    const user = findUserByAccountId(accountId);
    const status = await fetchAccountStatus(accountId);
    console.log(
      `  [capability] ${user?.displayName ?? accountId} transfers = ` +
      `${status.readyToReceivePayments ? 'active' : 'inactive'}`
    );
  },
};

/**
 * express.raw, not express.json. Signature verification runs against the
 * exact bytes Stripe sent; a parsed-and-restringified body will not match and
 * every delivery will fail verification.
 */
webhooksRouter.post('/webhook', express.raw({ type: 'application/json' }), async (req, res) => {
  let notification;
  try {
    notification = stripeClient.parseEventNotification(
      req.body,
      req.headers['stripe-signature'],
      webhookSecret()
    );
  } catch (err) {
    // A bad signature is a 400, not a 500: retrying will not help the sender.
    console.error('Webhook signature verification failed:', err.message);
    return res.status(400).send(`Webhook Error: ${err.message}`);
  }

  // Acknowledge immediately. Stripe retries on anything slow or non-2xx, and
  // the work below can take longer than the delivery timeout.
  res.json({ received: true });

  try {
    // The notification names the object; this is the account the event is about.
    // Depending on SDK version this arrives camelCase or passthrough snake_case.
    const accountId = notification.relatedObject?.id ?? notification.related_object?.id;

    // Fetch the full event. The thin payload carries no detail by design.
    const event = await stripeClient.v2.core.events.retrieve(notification.id);

    console.log(`\nWebhook: ${event.type} for ${accountId}`);

    const handler = handlers[event.type];
    if (handler) {
      await handler(event, accountId);
    } else {
      // Worth logging: it usually means you subscribed to something in the
      // Dashboard that has no handler here yet.
      console.log(`  (no handler registered for ${event.type})`);
    }
  } catch (err) {
    console.error('Webhook handling failed:', err.message);
  }
});

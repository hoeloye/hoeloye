import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * ── THE "DATABASE" ───────────────────────────────────────────────────────
 * A JSON file. Swap this module for your real database and nothing else in
 * the app has to change.
 *
 * It stores exactly one thing: the mapping from a user in YOUR system to the
 * Stripe connected account ID. That mapping is the one piece you cannot ask
 * Stripe to remember for you.
 *
 * Note what is NOT stored: onboarding status, capabilities, requirements.
 * Those are read from the Accounts API on every request. Caching them is how
 * you end up showing "verified" to someone Stripe has since restricted.
 */

const DATA_FILE = join(dirname(fileURLToPath(import.meta.url)), '..', 'data', 'users.json');

function readAll() {
  if (!existsSync(DATA_FILE)) return {};
  try {
    return JSON.parse(readFileSync(DATA_FILE, 'utf8'));
  } catch {
    // A corrupt file should not take the app down; start clean and move on.
    return {};
  }
}

function writeAll(users) {
  writeFileSync(DATA_FILE, JSON.stringify(users, null, 2));
}

/** Every seller we know about, newest first. */
export function listUsers() {
  return Object.values(readAll()).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}

export function getUser(id) {
  return readAll()[id] ?? null;
}

/** Record a seller and the Stripe account we just created for them. */
export function saveUser({ id, displayName, email, stripeAccountId }) {
  const users = readAll();
  users[id] = {
    id,
    displayName,
    email,
    stripeAccountId,
    createdAt: users[id]?.createdAt ?? new Date().toISOString(),
  };
  writeAll(users);
  return users[id];
}

/** Look a seller up by their Stripe account ID, which is what webhooks carry. */
export function findUserByAccountId(stripeAccountId) {
  return listUsers().find((u) => u.stripeAccountId === stripeAccountId) ?? null;
}

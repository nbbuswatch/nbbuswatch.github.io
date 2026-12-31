-- Cancellation alerts (17 Dec 2026). No names, emails or IP addresses are stored.
-- A sign-up is a phone's push address (made by the browser), its two encryption keys, and the buses picked.
CREATE TABLE IF NOT EXISTS subs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  endpoint TEXT NOT NULL UNIQUE,
  p256dh TEXT NOT NULL,
  auth TEXT NOT NULL,
  buses TEXT NOT NULL,            -- JSON list of {route, dir, time, days}, same as "My buses" on the site
  created TEXT NOT NULL,
  seen TEXT NOT NULL,             -- last time the site checked in; sign-ups not seen for 120 days are removed
  last_test TEXT
);

-- One row per alert sent, so nobody gets the same cancellation twice. Kept 3 days.
CREATE TABLE IF NOT EXISTS sent (
  sub INTEGER NOT NULL,
  day TEXT NOT NULL,
  trip TEXT NOT NULL,
  at TEXT NOT NULL,
  PRIMARY KEY (sub, day, trip)
);

-- Settings: the server's own push key pair (made on first use) and the last data update seen.
CREATE TABLE IF NOT EXISTS config (
  k TEXT PRIMARY KEY,
  v TEXT NOT NULL
);

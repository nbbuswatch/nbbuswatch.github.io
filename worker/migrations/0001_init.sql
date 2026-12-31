-- Tip game: nicknames, tips and joins (12 Dec 2026).
-- No emails, names or IP addresses are stored. A player is a nickname plus a secret code kept on their phone
-- (only a hash of the code is stored here).
CREATE TABLE IF NOT EXISTS players (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nick TEXT NOT NULL,
  nick_key TEXT NOT NULL UNIQUE,      -- lower case, for "is it taken?"
  token_hash TEXT NOT NULL UNIQUE,
  bal INTEGER NOT NULL,
  top TEXT NOT NULL,                  -- Sydney date of the last daily top-up
  created TEXT NOT NULL,
  best_gain INTEGER,
  best_what TEXT
);

CREATE TABLE IF NOT EXISTS tips (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  player INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
  placed TEXT NOT NULL,
  day TEXT NOT NULL,                  -- service day (YYYY-MM-DD)
  w TEXT NOT NULL,                    -- time slot id
  kind TEXT NOT NULL,                 -- net | route (never one bus or one trip)
  route TEXT,
  line REAL,
  side TEXT NOT NULL,
  odds REAL NOT NULL,
  stake INTEGER NOT NULL,
  st TEXT NOT NULL DEFAULT 'open',    -- open | won | lost | void
  n INTEGER,
  pay INTEGER,
  settled TEXT
);
CREATE INDEX IF NOT EXISTS tips_st ON tips(st, day);
CREATE INDEX IF NOT EXISTS tips_player ON tips(player, id);
CREATE INDEX IF NOT EXISTS tips_day ON tips(day, st);

-- Limits how many nicknames one connection can make in a day. Holds a one-way hash of (address + date) only.
CREATE TABLE IF NOT EXISTS joins (
  k TEXT NOT NULL,
  day TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS joins_k ON joins(k, day);

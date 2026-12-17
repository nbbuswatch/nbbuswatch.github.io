-- "Back on" alerts (18 Dec 2026): when a cancelled bus is put back on, tell the riders we warned.
ALTER TABLE sent ADD COLUMN info TEXT;        -- JSON {route, headsign, m, from} so the message can name the bus
ALTER TABLE sent ADD COLUMN gone_seen TEXT;   -- data time the trip first dropped off the cancelled list
ALTER TABLE sent ADD COLUMN back_at TEXT;     -- when the "back on" alert went out

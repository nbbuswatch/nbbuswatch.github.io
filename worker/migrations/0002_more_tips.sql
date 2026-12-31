-- More tip types (12 Dec 2026): route over/under, head to head, worst route of the day, and multis.
-- route2 = the other route in a head-to-head tip; legs = a multi's picks as JSON (each with its own result once settled).
ALTER TABLE tips ADD COLUMN route2 TEXT;
ALTER TABLE tips ADD COLUMN legs TEXT;

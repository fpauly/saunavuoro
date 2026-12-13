-- Queries for the presentation (DBeaver or psql). Run one statement at a time
-- (DBeaver: put the cursor in a statement and press Ctrl+Enter).
-- Times are stored in UTC and shown here in Helsinki time.


-- 1. What is in the database
SELECT 'apartments' AS "table", count(*) AS "rows" FROM apartments
UNION ALL SELECT 'residents', count(*) FROM residents
UNION ALL SELECT 'saunas', count(*) FROM saunas
UNION ALL SELECT 'weekly_turns', count(*) FROM weekly_turns
UNION ALL SELECT 'bookings', count(*) FROM bookings;


-- 2. Saunas and their booking rules (the values the domain rules read)
SELECT name                        AS sauna,
       to_char(opens_at, 'HH24:MI') || '–' || to_char(closes_at, 'HH24:MI') AS open,
       turn_length_minutes         AS turn_min,
       max_extra_bookings_per_week AS extra_per_week,
       max_days_ahead              AS days_ahead,
       cancellation_deadline_hours AS cancel_deadline_h
FROM saunas
ORDER BY name;


-- 3. One-off bookings, newest first: book something on the page, then run this again
SELECT a.number                                                         AS apartment,
       s.name                                                           AS sauna,
       to_char(b.starts_at AT TIME ZONE 'Europe/Helsinki', 'Dy DD.MM. HH24:MI') AS turn,
       extract(week FROM b.starts_at AT TIME ZONE 'Europe/Helsinki')    AS week,
       b.starts_at                                                      AS stored_utc
FROM bookings b
JOIN apartments a ON a.id = b.apartment_id
JOIN saunas s     ON s.id = b.sauna_id
ORDER BY b.starts_at DESC;


-- 4. Weekly fixed turns (one per apartment, one apartment per slot)
SELECT a.number AS apartment,
       s.name   AS sauna,
       (ARRAY['Mon','Tue','Wed','Thu','Fri','Sat','Sun'])[w.weekday + 1] AS day,
       to_char(w.start_time, 'HH24:MI') AS time
FROM weekly_turns w
JOIN apartments a ON a.id = w.apartment_id
JOIN saunas s     ON s.id = w.sauna_id
ORDER BY a.number;


-- 5. Extra bookings per apartment and week against the limit (the WeeklyBookingLimit rule)
SELECT a.number AS apartment,
       s.name   AS sauna,
       extract(isoyear FROM b.starts_at AT TIME ZONE 'Europe/Helsinki') || '-W' ||
       lpad(extract(week FROM b.starts_at AT TIME ZONE 'Europe/Helsinki')::text, 2, '0') AS week,
       count(*) AS bookings,
       s.max_extra_bookings_per_week AS "limit"
FROM bookings b
JOIN apartments a ON a.id = b.apartment_id
JOIN saunas s     ON s.id = b.sauna_id
GROUP BY a.number, s.name, week, s.max_extra_bookings_per_week
ORDER BY week, a.number;


-- 6. The constraints that protect the data even if the code had a bug
SELECT conrelid::regclass AS "table",
       conname            AS "constraint",
       pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid::regclass::text IN ('apartments', 'residents', 'saunas', 'weekly_turns', 'bookings')
  AND contype IN ('u', 'c', 'f')
ORDER BY 1, 2;


-- 7. Try to double-book a turn directly in the database, bypassing the API.
--    Copies an existing booking to another apartment. It FAILS with
--    "duplicate key value violates unique constraint uq_bookings_slot":
--    the database refuses even when the application code is skipped.
INSERT INTO bookings (id, sauna_id, apartment_id, starts_at, ends_at)
SELECT gen_random_uuid(), b.sauna_id, a.id, b.starts_at, b.ends_at
FROM bookings b
JOIN apartments a ON a.id <> b.apartment_id
LIMIT 1;

-- LifeFlow: business questions answered with SQL (SQLite dialect; "today" = 2026-12-02, the last day in the data)

-- Q1. How many days of red-cell stock do we have for each blood group? (shortage warning)
--     days_of_supply = units available now / average units issued per day in the last 30 days
WITH stock AS (
  SELECT blood_group, COUNT(*) AS units_available
  FROM blood_units
  WHERE component = 'RBC' AND status = 'available'
  GROUP BY blood_group),
use30 AS (
  SELECT blood_group, COUNT(*) / 30.0 AS issued_per_day
  FROM blood_units
  WHERE component = 'RBC' AND status = 'issued' AND issued_on > DATE('2026-12-02', '-30 day')
  GROUP BY blood_group)
SELECT u.blood_group, IFNULL(s.units_available, 0) AS units_available,
       ROUND(u.issued_per_day, 2) AS issued_per_day,
       ROUND(IFNULL(s.units_available, 0) / u.issued_per_day, 1) AS days_of_supply,
       CASE WHEN IFNULL(s.units_available, 0) / u.issued_per_day < 3 THEN 'CRITICAL'
            WHEN IFNULL(s.units_available, 0) / u.issued_per_day < 7 THEN 'LOW' ELSE 'OK' END AS stock_status
FROM use30 u LEFT JOIN stock s USING (blood_group)
ORDER BY days_of_supply;

-- Q2. Which units will expire in the next 7 days and must be issued first? (first-expiring-first-out list)
SELECT unit_id, component, blood_group, collected_on, expires_on,
       CAST(JULIANDAY(expires_on) - JULIANDAY('2026-12-02') AS INTEGER) AS days_left
FROM blood_units
WHERE status = 'available' AND component IN ('RBC', 'Platelets')
  AND expires_on <= DATE('2026-12-02', '+7 day')
ORDER BY expires_on, blood_group;

-- Q3. What share of blood do we waste (expired) by component in the last 12 months?
SELECT component,
       SUM(status = 'issued')  AS units_issued,
       SUM(status = 'expired') AS units_expired,
       ROUND(100.0 * SUM(status = 'expired') / SUM(status IN ('issued', 'expired')), 1) AS wastage_pct
FROM blood_units
WHERE collected_on > DATE('2026-12-02', '-12 month') AND component IN ('RBC', 'Platelets')
GROUP BY component;

-- Q4. How fast and how completely do we serve hospitals, by urgency?
SELECT urgency,
       COUNT(*) AS requests,
       ROUND(100.0 * SUM(status = 'fulfilled') / COUNT(*), 1) AS fully_fulfilled_pct,
       ROUND(AVG((JULIANDAY(fulfilled_at) - JULIANDAY(requested_at)) * 24 * 60), 0) AS avg_minutes_to_fulfil
FROM blood_requests
GROUP BY urgency
ORDER BY CASE urgency WHEN 'emergency' THEN 1 WHEN 'urgent' THEN 2 ELSE 3 END;

-- Q5. Which blood groups are most often short? (red cells, last 12 months)
SELECT ri.blood_group,
       SUM(ri.units_requested) AS requested,
       SUM(ri.units_issued)    AS issued,
       SUM(ri.units_requested - ri.units_issued) AS units_short,
       ROUND(100.0 * SUM(ri.units_issued) / SUM(ri.units_requested), 1) AS fill_rate_pct
FROM request_items ri JOIN blood_requests r USING (request_id)
WHERE ri.component = 'RBC' AND r.requested_at > DATE('2026-12-02', '-12 month')
GROUP BY ri.blood_group
ORDER BY fill_rate_pct;

-- Q6. What is our repeat-donor rate? (donors with 2+ donations among all who donated in the last 12 months)
WITH d12 AS (
  SELECT donor_id, COUNT(*) AS n
  FROM donations
  WHERE donated_at > DATE('2026-12-02', '-12 month')
  GROUP BY donor_id)
SELECT COUNT(*) AS active_donors,
       SUM(n >= 2) AS repeat_donors,
       ROUND(100.0 * SUM(n >= 2) / COUNT(*), 1) AS repeat_donor_rate_pct
FROM d12;

-- Q7. Emergency donor call list: Rh-negative donors who are eligible to give whole blood again today
--     (men: 60 days since last donation, women: 90 days)
SELECT d.donor_id, d.full_name, d.blood_group, d.gender, d.district, d.phone,
       MAX(DATE(dn.donated_at)) AS last_donation,
       COUNT(dn.donation_id) AS total_donations
FROM donors d JOIN donations dn USING (donor_id)
WHERE d.blood_group LIKE '%-'
GROUP BY d.donor_id
HAVING JULIANDAY('2026-12-02') - JULIANDAY(MAX(DATE(dn.donated_at))) >= CASE d.gender WHEN 'M' THEN 60 ELSE 90 END
ORDER BY total_donations DESC, last_donation DESC
LIMIT 15;

-- Q8. Which booking channels lose donors? (no-show and deferral rate by channel)
SELECT channel,
       COUNT(*) AS visits,
       ROUND(100.0 * SUM(status = 'no-show')  / COUNT(*), 1) AS no_show_pct,
       ROUND(100.0 * SUM(status = 'deferred') / COUNT(*), 1) AS deferral_pct,
       ROUND(100.0 * SUM(status = 'completed') / COUNT(*), 1) AS completed_pct
FROM appointments
GROUP BY channel
ORDER BY no_show_pct DESC;

-- Q9. Which hospitals use the most blood? (top 5, last 12 months)
SELECT h.name, h.district,
       COUNT(DISTINCT r.request_id) AS requests,
       SUM(ri.units_issued) AS units_received,
       ROUND(100.0 * SUM(r.urgency = 'emergency') / COUNT(*), 1) AS emergency_item_pct
FROM blood_requests r
JOIN hospitals h USING (hospital_id)
JOIN request_items ri USING (request_id)
WHERE r.requested_at > DATE('2026-12-02', '-12 month')
GROUP BY h.hospital_id
ORDER BY units_received DESC
LIMIT 5;

-- Q10. Monthly trend: donations collected vs red-cell units requested (supply vs demand)
SELECT m.month, m.donations, IFNULL(q.rbc_requested, 0) AS rbc_requested
FROM (SELECT STRFTIME('%Y-%m', donated_at) AS month, COUNT(*) AS donations FROM donations GROUP BY 1) m
LEFT JOIN (SELECT STRFTIME('%Y-%m', r.requested_at) AS month, SUM(ri.units_requested) AS rbc_requested
           FROM blood_requests r JOIN request_items ri USING (request_id)
           WHERE ri.component = 'RBC' GROUP BY 1) q USING (month)
ORDER BY m.month;

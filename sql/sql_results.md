# LifeFlow - SQL query results

Database: synthetic LifeFlow dataset (2024-12-03 to 2026-12-02). "Today" = 2026-12-02.


## Q1. How many days of red-cell stock do we have for each blood group? (shortage warning)

```sql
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
```

| blood_group | units_available | issued_per_day | days_of_supply | stock_status |
|---|---|---|---|---|
| AB- | 0 | 0.03 | 0.0 | CRITICAL |
| B- | 1 | 0.2 | 5.0 | LOW |
| A- | 3 | 0.23 | 12.9 | OK |
| B+ | 24 | 1.67 | 14.4 | OK |
| A+ | 28 | 1.37 | 20.5 | OK |
| O- | 7 | 0.2 | 35.0 | OK |
| AB+ | 14 | 0.3 | 46.7 | OK |
| O+ | 64 | 0.9 | 71.1 | OK |


## Q2. Which units will expire in the next 7 days and must be issued first? (first-expiring-first-out list)

```sql
SELECT unit_id, component, blood_group, collected_on, expires_on,
       CAST(JULIANDAY(expires_on) - JULIANDAY('2026-12-02') AS INTEGER) AS days_left
FROM blood_units
WHERE status = 'available' AND component IN ('RBC', 'Platelets')
  AND expires_on <= DATE('2026-12-02', '+7 day')
ORDER BY expires_on, blood_group;
```

| unit_id | component | blood_group | collected_on | expires_on | days_left |
|---|---|---|---|---|---|
| 8865 | RBC | O+ | 2026-10-22 | 2026-12-03 | 1 |
| 8869 | RBC | O+ | 2026-10-22 | 2026-12-03 | 1 |
| 8875 | RBC | O+ | 2026-10-22 | 2026-12-03 | 1 |
| 8883 | RBC | O+ | 2026-10-23 | 2026-12-04 | 2 |
| 8890 | RBC | O+ | 2026-10-24 | 2026-12-05 | 3 |
| 9476 | Platelets | AB+ | 2026-12-02 | 2026-12-07 | 5 |
| 9490 | Platelets | O+ | 2026-12-02 | 2026-12-07 | 5 |
| 9477 | Platelets | O- | 2026-12-02 | 2026-12-07 | 5 |
| 8918 | RBC | O+ | 2026-10-27 | 2026-12-08 | 6 |
| 8923 | RBC | O+ | 2026-10-27 | 2026-12-08 | 6 |
| 8928 | RBC | O+ | 2026-10-27 | 2026-12-08 | 6 |
| 8934 | RBC | B+ | 2026-10-28 | 2026-12-09 | 7 |
| 8936 | RBC | B+ | 2026-10-28 | 2026-12-09 | 7 |
| 8938 | RBC | O+ | 2026-10-28 | 2026-12-09 | 7 |


## Q3. What share of blood do we waste (expired) by component in the last 12 months?

```sql
SELECT component,
       SUM(status = 'issued')  AS units_issued,
       SUM(status = 'expired') AS units_expired,
       ROUND(100.0 * SUM(status = 'expired') / SUM(status IN ('issued', 'expired')), 1) AS wastage_pct
FROM blood_units
WHERE collected_on > DATE('2026-12-02', '-12 month') AND component IN ('RBC', 'Platelets')
GROUP BY component;
```

| component | units_issued | units_expired | wastage_pct |
|---|---|---|---|
| Platelets | 251 | 112 | 30.9 |
| RBC | 1826 | 219 | 10.7 |


## Q4. How fast and how completely do we serve hospitals, by urgency?

```sql
SELECT urgency,
       COUNT(*) AS requests,
       ROUND(100.0 * SUM(status = 'fulfilled') / COUNT(*), 1) AS fully_fulfilled_pct,
       ROUND(AVG((JULIANDAY(fulfilled_at) - JULIANDAY(requested_at)) * 24 * 60), 0) AS avg_minutes_to_fulfil
FROM blood_requests
GROUP BY urgency
ORDER BY CASE urgency WHEN 'emergency' THEN 1 WHEN 'urgent' THEN 2 ELSE 3 END;
```

| urgency | requests | fully_fulfilled_pct | avg_minutes_to_fulfil |
|---|---|---|---|
| emergency | 242 | 90.9 | 36.0 |
| urgent | 715 | 93.4 | 72.0 |
| routine | 2049 | 89.0 | 196.0 |


## Q5. Which blood groups are most often short? (red cells, last 12 months)

```sql
SELECT ri.blood_group,
       SUM(ri.units_requested) AS requested,
       SUM(ri.units_issued)    AS issued,
       SUM(ri.units_requested - ri.units_issued) AS units_short,
       ROUND(100.0 * SUM(ri.units_issued) / SUM(ri.units_requested), 1) AS fill_rate_pct
FROM request_items ri JOIN blood_requests r USING (request_id)
WHERE ri.component = 'RBC' AND r.requested_at > DATE('2026-12-02', '-12 month')
GROUP BY ri.blood_group
ORDER BY fill_rate_pct;
```

| blood_group | requested | issued | units_short | fill_rate_pct |
|---|---|---|---|---|
| B- | 78 | 52 | 26 | 66.7 |
| AB- | 33 | 27 | 6 | 81.8 |
| A- | 85 | 70 | 15 | 82.4 |
| O- | 92 | 78 | 14 | 84.8 |
| B+ | 516 | 510 | 6 | 98.8 |
| A+ | 538 | 532 | 6 | 98.9 |
| AB+ | 127 | 127 | 0 | 100.0 |
| O+ | 513 | 513 | 0 | 100.0 |


## Q6. What is our repeat-donor rate? (donors with 2+ donations among all who donated in the last 12 months)

```sql
WITH d12 AS (
  SELECT donor_id, COUNT(*) AS n
  FROM donations
  WHERE donated_at > DATE('2026-12-02', '-12 month')
  GROUP BY donor_id)
SELECT COUNT(*) AS active_donors,
       SUM(n >= 2) AS repeat_donors,
       ROUND(100.0 * SUM(n >= 2) / COUNT(*), 1) AS repeat_donor_rate_pct
FROM d12;
```

| active_donors | repeat_donors | repeat_donor_rate_pct |
|---|---|---|
| 1829 | 585 | 32.0 |


## Q7. Emergency donor call list: Rh-negative donors who are eligible to give whole blood again today

```sql
SELECT d.donor_id, d.full_name, d.blood_group, d.gender, d.district, d.phone,
       MAX(DATE(dn.donated_at)) AS last_donation,
       COUNT(dn.donation_id) AS total_donations
FROM donors d JOIN donations dn USING (donor_id)
WHERE d.blood_group LIKE '%-'
GROUP BY d.donor_id
HAVING JULIANDAY('2026-12-02') - JULIANDAY(MAX(DATE(dn.donated_at))) >= CASE d.gender WHEN 'M' THEN 60 ELSE 90 END
ORDER BY total_donations DESC, last_donation DESC
LIMIT 15;
```

| donor_id | full_name | blood_group | gender | district | phone | last_donation | total_donations |
|---|---|---|---|---|---|---|---|
| 270 | Nurlan Mukhamedzhan | O- | M | Zhetysu | +7 706 ***-**-92 | 2026-09-16 | 7 |
| 3977 | Laura Ivanova | B- | F | Auezov | +7 700 ***-**-71 | 2026-06-09 | 6 |
| 776 | Sergey Karimov | O- | M | Zhetysu | +7 702 ***-**-24 | 2026-05-27 | 6 |
| 1701 | Timur Utepov | O- | M | Turksib | +7 700 ***-**-28 | 2026-09-29 | 5 |
| 1472 | Arman Tulegenov | A- | M | Bostandyk | +7 701 ***-**-76 | 2026-09-22 | 5 |
| 644 | Alikhan Baimukhanov | A- | M | Almaly | +7 705 ***-**-27 | 2026-09-21 | 5 |
| 3461 | Madi Zhumabekov | A- | M | Almaly | +7 701 ***-**-76 | 2026-09-18 | 5 |
| 3058 | Ruslan Akhmetov | B- | M | Alatau | +7 701 ***-**-61 | 2026-08-27 | 5 |
| 1809 | Dauren Abenov | O- | M | Alatau | +7 706 ***-**-81 | 2026-08-20 | 5 |
| 692 | Yerlan Seitkali | A- | M | Nauryzbay | +7 701 ***-**-25 | 2026-08-03 | 5 |
| 3586 | Gulnara Utepova | B- | F | Zhetysu | +7 700 ***-**-68 | 2026-07-28 | 5 |
| 2771 | Dauren Yessenov | O- | M | Nauryzbay | +7 703 ***-**-30 | 2026-06-24 | 5 |
| 2860 | Bekzat Utepov | O- | M | Bostandyk | +7 706 ***-**-34 | 2026-09-10 | 4 |
| 755 | Arman Kassymov | O- | M | Medeu | +7 701 ***-**-48 | 2026-09-05 | 4 |
| 4183 | Askar Akhmetov | A- | M | Nauryzbay | +7 702 ***-**-19 | 2026-08-10 | 4 |


## Q8. Which booking channels lose donors? (no-show and deferral rate by channel)

```sql
SELECT channel,
       COUNT(*) AS visits,
       ROUND(100.0 * SUM(status = 'no-show')  / COUNT(*), 1) AS no_show_pct,
       ROUND(100.0 * SUM(status = 'deferred') / COUNT(*), 1) AS deferral_pct,
       ROUND(100.0 * SUM(status = 'completed') / COUNT(*), 1) AS completed_pct
FROM appointments
GROUP BY channel
ORDER BY no_show_pct DESC;
```

| channel | visits | no_show_pct | deferral_pct | completed_pct |
|---|---|---|---|---|
| phone | 945 | 16.0 | 16.7 | 67.3 |
| social media | 928 | 15.9 | 16.6 | 67.5 |
| corporate campaign | 1007 | 14.8 | 18.2 | 67.0 |
| walk-in | 4150 | 3.9 | 19.7 | 76.4 |


## Q9. Which hospitals use the most blood? (top 5, last 12 months)

```sql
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
```

| name | district | requests | units_received | emergency_item_pct |
|---|---|---|---|---|
| Maternity Hospital No.18 | Bostandyk | 105 | 216 | 6.6 |
| Maternity Hospital No.17 | Auezov | 88 | 192 | 13.1 |
| Children's Hospital No.21 | Nauryzbay | 94 | 183 | 9.8 |
| Military Clinic No.24 | Almaly | 90 | 179 | 6.8 |
| City Hospital No.11 | Zhetysu | 86 | 176 | 5.1 |


## Q10. Monthly trend: donations collected vs red-cell units requested (supply vs demand)

```sql
SELECT m.month, m.donations, IFNULL(q.rbc_requested, 0) AS rbc_requested
FROM (SELECT STRFTIME('%Y-%m', donated_at) AS month, COUNT(*) AS donations FROM donations GROUP BY 1) m
LEFT JOIN (SELECT STRFTIME('%Y-%m', r.requested_at) AS month, SUM(ri.units_requested) AS rbc_requested
           FROM blood_requests r JOIN request_items ri USING (request_id)
           WHERE ri.component = 'RBC' GROUP BY 1) q USING (month)
ORDER BY m.month;
```

| month | donations | rbc_requested |
|---|---|---|
| 2024-12 | 238 | 136 |
| 2025-01 | 193 | 170 |
| 2025-02 | 181 | 148 |
| 2025-03 | 168 | 114 |
| 2025-04 | 207 | 179 |
| 2025-05 | 226 | 174 |
| 2025-06 | 248 | 214 |
| 2025-07 | 168 | 199 |
| 2025-08 | 169 | 180 |
| 2025-09 | 217 | 208 |
| 2025-10 | 256 | 187 |
| 2025-11 | 220 | 165 |
| 2025-12 | 205 | 163 |
| 2026-01 | 208 | 144 |
| 2026-02 | 242 | 144 |
| 2026-03 | 204 | 199 |
| 2026-04 | 230 | 156 |
| 2026-05 | 214 | 164 |
| 2026-06 | 260 | 198 |
| 2026-07 | 166 | 160 |

_…5 more rows_

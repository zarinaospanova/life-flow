"""Export compact JSON for the LifeFlow web prototype."""
import sqlite3, json, sys
asis, tobe, sqlj, fcj, out = sys.argv[1:6]
con = sqlite3.connect(asis); t = sqlite3.connect(tobe)
q = lambda c, s: c.execute(s).fetchall()

def kpis(c):
    r = {}
    for comp, w in q(c, """SELECT component, 100.0*SUM(status='expired')/SUM(status IN ('expired','issued')) FROM blood_units
                         WHERE collected_on > DATE('2026-12-02','-12 month') AND component IN ('RBC','Platelets') GROUP BY 1"""):
        r["waste_" + comp] = round(w, 1)
    r["fill_pct"] = round(q(c, "SELECT 100.0*SUM(status='fulfilled')/COUNT(*) FROM blood_requests WHERE requested_at > DATE('2026-12-02','-12 month')")[0][0], 1)
    r["unit_fill_pct"] = round(q(c, """SELECT 100.0*SUM(units_issued)/SUM(units_requested) FROM request_items JOIN blood_requests USING(request_id)
                                      WHERE component='RBC' AND requested_at > DATE('2026-12-02','-12 month')""")[0][0], 1)
    for u, m in q(c, """SELECT urgency, AVG((JULIANDAY(fulfilled_at)-JULIANDAY(requested_at))*1440) FROM blood_requests
                      WHERE requested_at > DATE('2026-12-02','-12 month') GROUP BY 1"""):
        r["min_" + u] = round(m)
    r["expired_rbc_12m"] = q(c, "SELECT COUNT(*) FROM blood_units WHERE status='expired' AND component='RBC' AND collected_on > DATE('2026-12-02','-12 month')")[0][0]
    r["expired_plt_12m"] = q(c, "SELECT COUNT(*) FROM blood_units WHERE status='expired' AND component='Platelets' AND collected_on > DATE('2026-12-02','-12 month')")[0][0]
    r["short_units_12m"] = q(c, """SELECT SUM(units_requested-units_issued) FROM request_items JOIN blood_requests USING(request_id)
                                  WHERE requested_at > DATE('2026-12-02','-12 month')""")[0][0]
    return r

K = {"asis": kpis(con), "tobe": kpis(t)}
K["repeat_rate"] = q(con, """WITH d AS (SELECT donor_id, COUNT(*) n FROM donations WHERE donated_at > DATE('2026-12-02','-12 month') GROUP BY 1)
                             SELECT ROUND(100.0*SUM(n>=2)/COUNT(*),1), COUNT(*) FROM d""")[0]
K["no_show"] = q(con, "SELECT ROUND(100.0*SUM(status='no-show')/COUNT(*),1) FROM appointments WHERE channel!='walk-in'")[0][0]
K["deferral"] = q(con, "SELECT ROUND(100.0*SUM(status='deferred')/COUNT(*),1) FROM appointments")[0][0]
K["monthly"] = q(con, """SELECT m.month, m.donations, IFNULL(r.req,0), IFNULL(x.exp,0) FROM
   (SELECT STRFTIME('%Y-%m',donated_at) month, COUNT(*) donations FROM donations GROUP BY 1) m
   LEFT JOIN (SELECT STRFTIME('%Y-%m',requested_at) month, SUM(units_requested) req FROM blood_requests JOIN request_items USING(request_id) WHERE component='RBC' GROUP BY 1) r USING(month)
   LEFT JOIN (SELECT STRFTIME('%Y-%m',expires_on) month, COUNT(*) exp FROM blood_units WHERE status='expired' GROUP BY 1) x USING(month)
   WHERE m.month < '2026-12' ORDER BY 1""")
K["issued30"] = dict(q(con, "SELECT blood_group, COUNT(*)/30.0 FROM blood_units WHERE component='RBC' AND status='issued' AND issued_on > DATE('2026-12-02','-30 day') GROUP BY 1"))
K["counts"] = {tb: q(con, f"SELECT COUNT(*) FROM {tb}")[0][0] for tb in
               ["donors", "appointments", "donations", "lab_tests", "blood_units", "blood_requests", "request_items", "hospitals", "staff"]}

donors = q(con, """SELECT d.donor_id, d.full_name, d.gender, d.birth_date, d.blood_group, d.weight_kg, d.district, d.phone,
                   MAX(DATE(dn.donated_at)), COUNT(dn.donation_id)
                   FROM donors d LEFT JOIN donations dn USING(donor_id) GROUP BY d.donor_id""")
units = q(con, """SELECT unit_id, component, blood_group, collected_on, expires_on FROM blood_units WHERE status='available' ORDER BY expires_on""")
hosp = q(con, "SELECT hospital_id, name, district FROM hospitals")
reqs = q(con, """SELECT r.request_id, r.hospital_id, r.requested_at, r.urgency, r.channel, r.status, r.fulfilled_at,
                 GROUP_CONCAT(ri.component || '|' || ri.blood_group || '|' || ri.units_requested || '|' || ri.units_issued, ';')
                 FROM blood_requests r JOIN request_items ri USING(request_id)
                 WHERE r.requested_at > DATE('2026-12-02','-21 day') GROUP BY r.request_id ORDER BY r.requested_at DESC""")
appts = q(con, """SELECT a.appointment_id, a.donor_id, a.slot_time, a.channel, a.status FROM appointments a
                  WHERE a.slot_time > DATE('2026-12-02','-7 day') ORDER BY a.slot_time DESC""")
data = dict(kpi=K, donors=donors, units=units, hospitals=hosp, requests=reqs, appts=appts,
            sql=json.load(open(sqlj)), forecast=json.load(open(fcj)))
json.dump(data, open(out, "w"), separators=(",", ":"))
print("written", out, round(len(open(out).read()) / 1024), "KB")
print(json.dumps(K["asis"]), "\n", json.dumps(K["tobe"]), K["repeat_rate"], K["no_show"], K["deferral"])

"""
LifeFlow - synthetic dataset generator.
Simulates 2 years (2024-12-03 .. 2026-12-02) of a blood centre in Almaty serving 28 hospitals,
scaled to ~10% of the real city volume (public figures: 19-20k donors/year, 110-120 transfusions/day).
AS-IS policy: manual search -> random unit of the right group (not first-expiring-first-out).
All data is SYNTHETIC (generated), modelled on public statistics.
"""
import sqlite3, random, math, os, json, sys
from datetime import date, datetime, timedelta
import numpy as np

SEED = 169
random.seed(SEED); rng = np.random.default_rng(SEED)
OUT = sys.argv[1] if len(sys.argv) > 1 else "lifeflow.db"
POLICY = sys.argv[2] if len(sys.argv) > 2 else "asis"  # asis = manual random pick; tobe = LifeFlow FEFO + compatibility
alloc = random.Random(7)  # separate RNG so both policies see identical donors and requests
START = date(2024, 12, 3); END = date(2026, 12, 2); DAYS = (END - START).days + 1

GROUPS = ["O+", "O-", "A+", "A-", "B+", "B-", "AB+", "AB-"]
GROUP_P = [0.26, 0.045, 0.26, 0.04, 0.27, 0.035, 0.08, 0.01]
# who can RECEIVE red cells from whom
RBC_COMPAT = {
    "O-": ["O-"], "O+": ["O+", "O-"], "A-": ["A-", "O-"], "A+": ["A+", "A-", "O+", "O-"],
    "B-": ["B-", "O-"], "B+": ["B+", "B-", "O+", "O-"], "AB-": ["AB-", "A-", "B-", "O-"],
    "AB+": GROUPS[:],
}
SHELF = {"RBC": 42, "Platelets": 5, "Plasma": 365}

MALE = ["Arman", "Nurlan", "Daniyar", "Yerlan", "Askar", "Timur", "Ruslan", "Aibek", "Bekzat", "Dauren",
        "Alikhan", "Sanzhar", "Madi", "Olzhas", "Azamat", "Yerbol", "Kairat", "Marat", "Dmitry", "Sergey"]
FEMALE = ["Aigerim", "Dana", "Aruzhan", "Madina", "Saule", "Gulnara", "Aliya", "Zarina", "Kamila", "Asel",
          "Dinara", "Akbota", "Tomiris", "Ainur", "Zhanar", "Moldir", "Elena", "Anna", "Assem", "Laura"]
LAST = ["Abenov", "Seitkali", "Nurlanov", "Zhumabekov", "Omarov", "Tulegenov", "Kassymov", "Sadykov",
        "Akhmetov", "Iskakov", "Bekov", "Myrzakhmetov", "Karimov", "Ibraimov", "Ivanov", "Kim", "Ten",
        "Aliyev", "Serikbayev", "Dzhaksybekov", "Utepov", "Mukhamedzhan", "Baimukhanov", "Yessenov"]
DISTRICTS = ["Almaly", "Auezov", "Bostandyk", "Zhetysu", "Medeu", "Nauryzbay", "Turksib", "Alatau"]


def fem(last):  # female surname form
    if last.endswith("ov") or last.endswith("ev") or last.endswith("in"):
        return last + "a"
    return last


con = sqlite3.connect(OUT)
cur = con.cursor()
cur.executescript(open(os.path.join(os.path.dirname(__file__), "schema.sql")).read())

# ---------------- hospitals ----------------
hosp = []
for i in range(1, 29):
    kind = "City Hospital" if i <= 12 else ("Maternity Hospital" if i <= 18 else ("Children's Hospital" if i <= 22 else ("Military Clinic" if i <= 24 else "Specialised Centre")))
    size = rng.choice([1.0, 1.5, 2.5], p=[0.5, 0.3, 0.2])
    hosp.append((i, f"{kind} No.{i}", DISTRICTS[i % 8], kind, float(size)))
cur.executemany("INSERT INTO hospitals VALUES (?,?,?,?,?)", hosp)
hw = np.array([h[4] for h in hosp]); hw = hw / hw.sum()

# ---------------- staff ----------------
staff = [(1, "Gulmira Sarsenova", "Donor coordinator"), (2, "Aidos Kenzhebekov", "Nurse"),
         (3, "Zhanna Omarova", "Nurse"), (4, "Bauyrzhan Ali", "Nurse"), (5, "Saltanat Iskakova", "Lab technician"),
         (6, "Yerzhan Tokhtarov", "Lab technician"), (7, "Irina Pak", "Transfusiologist (doctor)"),
         (8, "Nursultan Abdrakhmanov", "Storage & dispatch"), (9, "Aizhan Beisenova", "Storage & dispatch"),
         (10, "Rustem Zhakupov", "Courier"), (11, "Alua Kaliyeva", "Head of centre"), (12, "Ilyas Mukanov", "IT admin")]
cur.executemany("INSERT INTO staff VALUES (?,?,?)", staff)

# ---------------- donors ----------------
N_DONORS = 4200
donors = []
for d in range(1, N_DONORS + 1):
    g = "M" if random.random() < 0.62 else "F"
    first = random.choice(MALE if g == "M" else FEMALE)
    last = random.choice(LAST); last = last if g == "M" else fem(last)
    age = int(np.clip(rng.normal(33, 10), 18, 64))
    bd = date(2026, 12, 3) - timedelta(days=age * 365 + random.randint(0, 364))
    grp = rng.choice(GROUPS, p=GROUP_P)
    weight = int(np.clip(rng.normal(78 if g == "M" else 63, 11), 50, 130))
    reg = START + timedelta(days=int(rng.integers(-900, DAYS - 5)))
    loyalty = rng.choice(["one-time", "occasional", "regular"], p=[0.55, 0.30, 0.15])
    phone = f"+7 70{random.randint(0,9)} ***-**-{random.randint(10,99)}"  # masked
    donors.append(dict(id=d, name=f"{first} {last}", gender=g, birth=bd, group=str(grp), weight=weight,
                       district=random.choice(DISTRICTS), reg=reg, loyalty=str(loyalty), phone=phone,
                       next_ok=max(reg, START), visits=0))
cur.executemany("INSERT INTO donors (donor_id,full_name,gender,birth_date,blood_group,weight_kg,district,phone,registered_on,donor_type) VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(x["id"], x["name"], x["gender"], x["birth"].isoformat(), x["group"], x["weight"], x["district"], x["phone"], x["reg"].isoformat(), x["loyalty"]) for x in donors])

# ---------------- simulation ----------------
appt_rows, don_rows, lab_rows, unit_rows, req_rows, item_rows = [], [], [], [], [], []
inventory = {}  # unit_id -> dict
unit_id = 0; don_id = 0; appt_id = 0; req_id = 0; item_id = 0
loyal_rate = {"one-time": 0.0009, "occasional": 0.0050, "regular": 0.016}
CHANNELS = ["walk-in", "phone", "corporate campaign", "social media"]


def season(day):
    doy = day.timetuple().tm_yday
    return 1 + 0.10 * math.sin(2 * math.pi * (doy - 120) / 365)  # demand peaks around summer (trauma, surgery season)


def supply_season(day):
    s = 1.0
    if day.month in (7, 8): s *= 0.72  # summer holidays
    if (day.month == 1 and day.day <= 8) or (day.month == 3 and 20 <= day.day <= 24): s *= 0.45  # New Year, Nauryz
    if day.month == 6 and 10 <= day.day <= 16: s *= 1.8  # World Blood Donor Day campaigns
    return s


def hhmm(day, h0, h1):
    return datetime.combine(day, datetime.min.time()) + timedelta(minutes=random.randint(h0 * 60, h1 * 60 - 1))


# keep total supply stable while the registered donor pool grows over time
reg_sorted = sorted(x["reg"] for x in donors)
import bisect
pool = [bisect.bisect_right(reg_sorted, START + timedelta(days=k)) for k in range(DAYS)]
pool_ref = pool[DAYS // 2]

for k in range(DAYS):
    day = START + timedelta(days=k); wd = day.weekday()
    pool_f = pool_ref / pool[k]
    # ---- donor visits ----
    if wd < 6:  # centre works Mon-Sat
        wk = 1.0 if wd < 5 else 0.6
        for dn in donors:
            if dn["reg"] > day or day < dn["next_ok"]:
                continue
            p = loyal_rate[dn["loyalty"]] * wk * supply_season(day) * pool_f
            if dn["visits"] == 0 and dn["reg"] >= START and (dn["reg"] - day).days == 0:
                p = 0.85  # first visit on registration day
            if random.random() >= p:
                continue
            appt_id += 1
            booked = random.random() < 0.55
            ch = random.choice(CHANNELS) if booked else "walk-in"
            slot = hhmm(day, 8, 14)
            if booked and random.random() < 0.16:
                appt_rows.append((appt_id, dn["id"], slot.isoformat(sep=" "), ch, "no-show", None)); continue
            deferred = random.random() < 0.20  # ~1 in 5 deferred (public data)
            if deferred:
                reason = random.choice(["low haemoglobin", "high blood pressure", "recent illness", "recent tattoo/piercing", "recent vaccination", "medication"])
                appt_rows.append((appt_id, dn["id"], slot.isoformat(sep=" "), ch, "deferred", reason))
                dn["next_ok"] = day + timedelta(days=random.choice([14, 30, 60])); continue
            appt_rows.append((appt_id, dn["id"], slot.isoformat(sep=" "), ch, "completed", None))
            don_id += 1; dn["visits"] += 1
            dtype = "platelets (apheresis)" if (random.random() < 0.18 and dn["loyalty"] != "one-time") else "whole blood"
            vol = 450 if dtype == "whole blood" else 250
            nurse = random.choice([2, 3, 4])
            don_rows.append((don_id, dn["id"], appt_id, nurse, slot.isoformat(sep=" "), dtype, vol))
            gap = (60 if dn["gender"] == "M" else 90) if dtype == "whole blood" else 14
            dn["next_ok"] = day + timedelta(days=gap)
            ok = random.random() > 0.015
            lab_rows.append((don_id, don_id, (slot + timedelta(hours=random.randint(20, 30))).isoformat(sep=" "),
                             "negative" if ok else random.choice(["HBV reactive", "HCV reactive", "syphilis reactive", "HIV reactive"]),
                             "passed" if ok else "failed", random.choice([5, 6])))
            comps = ["RBC", "Plasma"] if dtype == "whole blood" else ["Platelets"]
            for c in comps:
                unit_id += 1
                ready = day + timedelta(days=1)
                exp = day + timedelta(days=SHELF[c])
                u = dict(id=unit_id, don=don_id, comp=c, group=dn["group"], collected=day, ready=ready, exp=exp,
                         status="available" if ok else "discarded (lab)", req_item=None, issued=None)
                unit_rows.append(u)
                if ok: inventory[unit_id] = u

    # ---- hospital requests (AS-IS: phone + manual search) ----
    dow = [1.08, 1.05, 1.04, 1.02, 1.0, 0.72, 0.62][wd]
    lam = 4.4 * dow * season(day)
    n_req = rng.poisson(lam)
    for _ in range(n_req):
        req_id += 1
        h = int(rng.choice(np.arange(1, 29), p=hw))
        urg = str(rng.choice(["routine", "urgent", "emergency"], p=[0.68, 0.24, 0.08]))
        t_req = hhmm(day, 0, 24) if urg == "emergency" else hhmm(day, 8, 18)
        n_items = 1 if random.random() < 0.75 else 2
        got_all, got_any = True, False
        used_comps = set()
        for _i in range(n_items):
            comp = str(rng.choice(["RBC", "Plasma", "Platelets"], p=[0.62, 0.24, 0.14]))
            if comp in used_comps: continue
            used_comps.add(comp)
            grp = str(rng.choice(GROUPS, p=[0.27, 0.045, 0.265, 0.04, 0.255, 0.035, 0.08, 0.01]))  # Rh- demand a bit higher (O- universal use)
            qty = int(rng.choice([1, 2, 3, 4], p=[0.35, 0.40, 0.15, 0.10]))
            if comp == "Platelets": qty = int(rng.choice([1, 2], p=[0.7, 0.3]))
            item_id += 1
            avail = lambda c, gs: [u for u in inventory.values() if u["comp"] == c and u["group"] in gs and u["ready"] <= day and u["exp"] > day]
            if POLICY == "asis":
                # manual search: exact group, random unit (NOT first-expiring-first-out)
                cands = avail(comp, [grp])
                if len(cands) < qty and comp == "RBC" and urg != "routine":
                    cands += avail("RBC", [g for g in RBC_COMPAT[grp] if g != grp])
                if len(cands) < qty and comp == "Platelets":  # platelets: any ABO group accepted if exact is missing
                    cands += avail("Platelets", [g for g in GROUPS if g != grp])
                alloc.shuffle(cands)
            else:
                # LifeFlow: exact group first-expiring-first-out, then compatible groups (O- kept for emergencies)
                fefo = lambda L: sorted(L, key=lambda u: u["exp"])
                cands = fefo(avail(comp, [grp]))
                if comp == "RBC":
                    alt = [g for g in RBC_COMPAT[grp] if g != grp and (g != "O-" or urg == "emergency")]
                    cands += fefo(avail("RBC", alt))
                elif comp == "Platelets":
                    cands += fefo(avail("Platelets", [g for g in GROUPS if g != grp]))
            take = cands[:qty]
            for u in take:
                u["status"] = "issued"; u["req_item"] = item_id; u["issued"] = day
                del inventory[u["id"]]
            issued = len(take)
            item_rows.append((item_id, req_id, comp, grp, qty, issued))
            if issued < qty: got_all = False
            if issued > 0: got_any = True
        status = "fulfilled" if got_all else ("partial" if got_any else "unfilled")
        mins = {"routine": (90, 300), "urgent": (35, 110), "emergency": (18, 55)}[urg]
        wait = random.randint(*mins)  # always drawn so both policies keep identical random streams
        if POLICY == "tobe":  # portal request + automatic matching: minutes, not hours
            wait = {"routine": 25, "urgent": 14, "emergency": 9}[urg] + wait % 12
        t_done = (t_req + timedelta(minutes=wait)).isoformat(sep=" ") if got_any else None
        req_rows.append((req_id, h, t_req.isoformat(sep=" "), urg, "phone" if POLICY == "asis" else "portal", status, t_done))

    # ---- expiry ----
    for uid in [u for u, x in inventory.items() if x["exp"] <= day]:
        inventory[uid]["status"] = "sent to fractionation" if inventory[uid]["comp"] == "Plasma" else "expired"; del inventory[uid]
    # plasma older than 300 days is sent for fractionation (plasma-derived medicines), not wasted
    for uid in [u for u, x in inventory.items() if x["comp"] == "Plasma" and (day - x["collected"]).days >= 300]:
        inventory[uid]["status"] = "sent to fractionation"; del inventory[uid]

cur.executemany("INSERT INTO appointments VALUES (?,?,?,?,?,?)", appt_rows)
cur.executemany("INSERT INTO donations VALUES (?,?,?,?,?,?,?)", don_rows)
cur.executemany("INSERT INTO lab_tests VALUES (?,?,?,?,?,?)", lab_rows)
cur.executemany("INSERT INTO blood_requests VALUES (?,?,?,?,?,?,?)", req_rows)
cur.executemany("INSERT INTO request_items VALUES (?,?,?,?,?,?)", item_rows)
cur.executemany("INSERT INTO blood_units VALUES (?,?,?,?,?,?,?,?,?)",
                [(u["id"], u["don"], u["comp"], u["group"], u["collected"].isoformat(), u["exp"].isoformat(),
                  u["status"], u["req_item"], u["issued"].isoformat() if u["issued"] else None) for u in unit_rows])
con.commit()
for t in ["hospitals", "staff", "donors", "appointments", "donations", "lab_tests", "blood_units", "blood_requests", "request_items"]:
    print(t, cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
con.close()

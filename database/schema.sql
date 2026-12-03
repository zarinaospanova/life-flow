-- LifeFlow database schema (SQLite / PostgreSQL compatible)
DROP TABLE IF EXISTS blood_units; DROP TABLE IF EXISTS request_items; DROP TABLE IF EXISTS blood_requests;
DROP TABLE IF EXISTS lab_tests; DROP TABLE IF EXISTS donations; DROP TABLE IF EXISTS appointments;
DROP TABLE IF EXISTS donors; DROP TABLE IF EXISTS staff; DROP TABLE IF EXISTS hospitals;

CREATE TABLE hospitals (
  hospital_id   INTEGER PRIMARY KEY,
  name          TEXT NOT NULL,
  district      TEXT NOT NULL,
  hospital_type TEXT NOT NULL,
  size_factor   REAL NOT NULL            -- relative demand weight
);

CREATE TABLE staff (
  staff_id  INTEGER PRIMARY KEY,
  full_name TEXT NOT NULL,
  role      TEXT NOT NULL
);

CREATE TABLE donors (
  donor_id      INTEGER PRIMARY KEY,
  full_name     TEXT NOT NULL,
  gender        TEXT CHECK (gender IN ('M','F')),
  birth_date    DATE NOT NULL,
  blood_group   TEXT NOT NULL CHECK (blood_group IN ('O+','O-','A+','A-','B+','B-','AB+','AB-')),
  weight_kg     INTEGER CHECK (weight_kg >= 50),
  district      TEXT,
  phone         TEXT,
  registered_on DATE NOT NULL,
  donor_type    TEXT                      -- one-time / occasional / regular (behaviour segment)
);

CREATE TABLE appointments (
  appointment_id  INTEGER PRIMARY KEY,
  donor_id        INTEGER NOT NULL REFERENCES donors(donor_id),
  slot_time       DATETIME NOT NULL,
  channel         TEXT NOT NULL,          -- walk-in / phone / corporate campaign / social media / LifeFlow app
  status          TEXT NOT NULL CHECK (status IN ('completed','no-show','deferred','booked','cancelled')),
  deferral_reason TEXT
);

CREATE TABLE donations (
  donation_id    INTEGER PRIMARY KEY,
  donor_id       INTEGER NOT NULL REFERENCES donors(donor_id),
  appointment_id INTEGER REFERENCES appointments(appointment_id),
  staff_id       INTEGER REFERENCES staff(staff_id),
  donated_at     DATETIME NOT NULL,
  donation_type  TEXT NOT NULL,           -- whole blood / platelets (apheresis)
  volume_ml      INTEGER NOT NULL
);

CREATE TABLE lab_tests (
  test_id     INTEGER PRIMARY KEY,
  donation_id INTEGER NOT NULL UNIQUE REFERENCES donations(donation_id),
  tested_at   DATETIME NOT NULL,
  infections  TEXT NOT NULL,             -- negative / HBV reactive / ...
  result      TEXT NOT NULL CHECK (result IN ('passed','failed')),
  staff_id    INTEGER REFERENCES staff(staff_id)
);

CREATE TABLE blood_requests (
  request_id   INTEGER PRIMARY KEY,
  hospital_id  INTEGER NOT NULL REFERENCES hospitals(hospital_id),
  requested_at DATETIME NOT NULL,
  urgency      TEXT NOT NULL CHECK (urgency IN ('routine','urgent','emergency')),
  channel      TEXT NOT NULL,            -- phone (AS-IS) / portal (TO-BE)
  status       TEXT NOT NULL CHECK (status IN ('fulfilled','partial','unfilled','pending')),
  fulfilled_at DATETIME
);

CREATE TABLE request_items (
  item_id         INTEGER PRIMARY KEY,
  request_id      INTEGER NOT NULL REFERENCES blood_requests(request_id),
  component       TEXT NOT NULL CHECK (component IN ('RBC','Plasma','Platelets')),
  blood_group     TEXT NOT NULL,
  units_requested INTEGER NOT NULL CHECK (units_requested > 0),
  units_issued    INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE blood_units (
  unit_id         INTEGER PRIMARY KEY,
  donation_id     INTEGER NOT NULL REFERENCES donations(donation_id),
  component       TEXT NOT NULL CHECK (component IN ('RBC','Plasma','Platelets')),
  blood_group     TEXT NOT NULL,
  collected_on    DATE NOT NULL,
  expires_on      DATE NOT NULL,
  status          TEXT NOT NULL,          -- available / issued / expired / discarded (lab) / quarantine
  request_item_id INTEGER REFERENCES request_items(item_id),
  issued_on       DATE
);

CREATE INDEX ix_units_stock ON blood_units(status, component, blood_group, expires_on);
CREATE INDEX ix_req_time ON blood_requests(requested_at);

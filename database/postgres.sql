-- Données courantes et agrégats. Script rejouable.
CREATE TABLE IF NOT EXISTS vehicles_current (
    bike_id          text PRIMARY KEY,
    vehicle_type_id  text NOT NULL,
    lat              double precision NOT NULL,
    lon              double precision NOT NULL,
    battery_percent  double precision CHECK (battery_percent BETWEEN 0 AND 100),
    battery_level    text NOT NULL,
    range_km         double precision CHECK (range_km >= 0),
    is_disabled      boolean,
    is_reserved      boolean,
    is_available     boolean NOT NULL,
    last_reported    timestamptz,
    is_stale         boolean NOT NULL,
    snapshot_ts      timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS vehicles_current_battery_idx
    ON vehicles_current (battery_percent);

CREATE TABLE IF NOT EXISTS snapshot_kpis (
    snapshot_ts          timestamptz PRIMARY KEY,
    total                integer NOT NULL,
    available            integer NOT NULL,
    disabled             integer NOT NULL,
    reserved             integer NOT NULL,
    critical             integer NOT NULL,
    low                  integer NOT NULL,
    ok                   integer NOT NULL,
    avg_battery_percent  double precision,
    avg_range_km         double precision
);

CREATE TABLE IF NOT EXISTS weather (
    snapshot_ts       timestamptz PRIMARY KEY,
    observed_at       timestamptz,
    temperature_c     double precision,
    humidity_percent  double precision,
    precipitation_mm  double precision,
    wind_speed_kmh    double precision
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at  timestamptz NOT NULL,
    status      text NOT NULL CHECK (status IN ('success', 'partial', 'failed')),
    vehicles    integer NOT NULL,
    rejected    jsonb NOT NULL,
    errors      jsonb NOT NULL
);

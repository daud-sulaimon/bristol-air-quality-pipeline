-- Landing area. Rows are only ever added here; cleaning happens in dbt.
create schema if not exists raw;

create table if not exists raw.load_batches (
    batch_id      bigint generated always as identity primary key,
    source        text        not null check (source in ('historic_csv', 'live_api')),
    source_name   text        not null,
    content_hash  text        not null,
    status        text        not null default 'running'
                  check (status in ('running', 'succeeded', 'failed')),
    rows_read     bigint,
    rows_inserted bigint,
    error         text,
    started_at    timestamptz not null default now(),
    finished_at   timestamptz
);

create table if not exists raw.readings (
    row_hash         text        primary key,
    batch_id         bigint      not null references raw.load_batches (batch_id),
    source           text        not null,
    source_object_id bigint,
    station_id       integer,
    measured_at      timestamptz,
    nox              double precision,
    no2              double precision,
    no               double precision,
    pm10             double precision,
    pm2_5            double precision,
    nvpm10           double precision,
    nvpm2_5          double precision,
    vpm10            double precision,
    vpm2_5           double precision,
    o3               double precision,
    temperature      double precision,
    rh               double precision,
    co               double precision,
    so2              double precision,
    pressure         double precision,
    loaded_at        timestamptz not null default now()
);

create index if not exists readings_batch_id_idx on raw.readings (batch_id);

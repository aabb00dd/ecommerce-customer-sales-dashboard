create schema if not exists pipeline_ops;
create schema if not exists silver;

create table if not exists pipeline_ops.batch (
    batch_date date primary key,
    fingerprint text not null,
    stage text not null check (stage in ('silver', 'published')),
    is_backfill boolean not null,
    quality jsonb not null,
    published_at timestamptz
);

create table if not exists pipeline_ops.attempt (
    attempt_id uuid primary key,
    batch_date date not null,
    started_at timestamptz not null default now(),
    finished_at timestamptz,
    status text not null check (status in ('running', 'succeeded', 'failed', 'skipped', 'interrupted')),
    step text not null,
    error_type text
);

create table if not exists pipeline_ops.record_issue (
    batch_date date not null references pipeline_ops.batch(batch_date) deferrable initially deferred,
    source_table text not null,
    source_row bigint not null,
    severity text not null check (severity in ('rejected', 'warning')),
    codes text not null,
    primary key (batch_date, source_table, source_row, severity)
);

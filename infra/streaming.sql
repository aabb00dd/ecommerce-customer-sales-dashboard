create schema if not exists olist_stream;
create table if not exists olist_stream.bronze_message (
    topic text not null,
    partition_id integer not null,
    kafka_offset bigint not null,
    payload bytea,
    received_at timestamptz not null default now(),
    disposition text not null,
    primary key (topic, partition_id, kafka_offset)
);
create table if not exists olist_stream.silver_order_event (
    topic text not null,
    event_id text not null,
    order_id text not null,
    occurred_at timestamptz not null,
    order_status text not null,
    partition_id integer not null,
    kafka_offset bigint not null,
    primary key (topic, event_id),
    unique (topic, order_id),
    foreign key (topic, partition_id, kafka_offset)
        references olist_stream.bronze_message (topic, partition_id, kafka_offset)
);
create table if not exists olist_stream.progress (
    topic text primary key,
    max_event_time timestamptz
);
create table if not exists olist_stream.dead_letter (
    topic text not null,
    partition_id integer not null,
    kafka_offset bigint not null,
    reason text not null,
    sent_at timestamptz,
    primary key (topic, partition_id, kafka_offset),
    foreign key (topic, partition_id, kafka_offset)
        references olist_stream.bronze_message (topic, partition_id, kafka_offset)
);
create or replace view olist_stream.gold_daily_activity as
select topic, (occurred_at at time zone 'UTC')::date as order_day, order_status,
       count(*) as simulated_orders
from olist_stream.silver_order_event
group by 1, 2, 3;

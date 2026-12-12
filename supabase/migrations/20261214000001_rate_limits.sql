-- Sprint 5: request counters shared by every backend instance. Additive; no existing data is touched.
-- Keys are salted hashes, so no IP address, phone number or session id is stored.
create table if not exists public.rate_limits (
    key          varchar(64) not null,
    window_start bigint      not null,
    count        integer     not null default 0,
    primary key (key, window_start)
);
create index if not exists rate_limits_window_idx on public.rate_limits (window_start);
alter table public.rate_limits enable row level security;

-- Customer memory and "Delete chat". Additive only; no existing data is changed or removed.
-- Notes the assistant keeps about one customer (a website browser or a WhatsApp number).
create table if not exists public.customer_memories (
    channel      varchar(20)  not null,
    customer_ref varchar(120) not null,
    notes        text         not null,
    updated_at   timestamptz  not null default now(),
    primary key (channel, customer_ref)
);
alter table public.customer_memories enable row level security;

-- Set when a website customer deletes their chat: hidden from them and from the assistant, kept for staff.
alter table public.conversations add column if not exists customer_deleted_at timestamptz;

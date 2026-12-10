-- Sprint 1: conversation and message records shared by all channels.
-- Applied to Supabase PostgreSQL (or any PostgreSQL 15+). Idempotent.

create table if not exists public.conversations (
    id           uuid primary key default gen_random_uuid(),
    channel      varchar(20)  not null default 'website'
                 check (channel in ('website', 'whatsapp')),
    customer_ref varchar(120),
    status       varchar(20)  not null default 'active'
                 check (status in ('active', 'handover', 'closed')),
    created_at   timestamptz  not null default now(),
    updated_at   timestamptz  not null default now()
);

create index if not exists conversations_customer_ref_idx on public.conversations (customer_ref);
create index if not exists conversations_channel_updated_idx on public.conversations (channel, updated_at desc);

create table if not exists public.messages (
    id              uuid primary key default gen_random_uuid(),
    conversation_id uuid         not null references public.conversations (id) on delete cascade,
    role            varchar(20)  not null check (role in ('user', 'assistant')),
    content         text         not null check (length(content) > 0),
    metadata        jsonb        not null default '{}'::jsonb,
    created_at      timestamptz  not null default now()
);

create index if not exists messages_conversation_created_idx on public.messages (conversation_id, created_at);

-- Row Level Security: enabled with no policies, so the public anon/authenticated
-- Supabase keys cannot read or write these tables through the Data API.
-- The FastAPI backend connects with the database owner role, which bypasses RLS.
-- Admin read policies are added in Sprint 2 together with Supabase Auth.
alter table public.conversations enable row level security;
alter table public.messages enable row level security;

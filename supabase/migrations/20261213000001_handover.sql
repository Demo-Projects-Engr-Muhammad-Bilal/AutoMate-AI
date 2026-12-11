-- Sprint 4: unified human handover and admin roles. Additive and idempotent; no data is deleted.

-- Conversation lifecycle: active (AI answers) -> handover (waiting for a human, AI paused)
-- -> human (an admin claimed it, AI paused) -> closed (resolved). Resuming the AI sets it back to active.
alter table public.conversations drop constraint if exists conversations_status_check;
alter table public.conversations
    add constraint conversations_status_check check (status in ('active', 'handover', 'human', 'closed'));

alter table public.conversations add column if not exists handover_reason text;
alter table public.conversations add column if not exists handover_requested_at timestamptz;
alter table public.conversations add column if not exists assigned_to uuid references public.admin_users (user_id) on delete set null;
alter table public.conversations add column if not exists assigned_email varchar(320);
alter table public.conversations add column if not exists assigned_at timestamptz;
alter table public.conversations add column if not exists resolved_at timestamptz;

create index if not exists conversations_status_updated_idx on public.conversations (status, updated_at desc);
create index if not exists conversations_assigned_idx on public.conversations (assigned_to) where assigned_to is not null;

-- Admin roles: owner (everything), admin (inventory, documents, conversations), agent (conversations, test drives).
-- Admins that already exist keep full access (owner); new admins default to the least privileged role.
alter table public.admin_users add column if not exists role varchar(20) not null default 'owner';
alter table public.admin_users alter column role set default 'agent';
alter table public.admin_users drop constraint if exists admin_users_role_check;
alter table public.admin_users add constraint admin_users_role_check check (role in ('owner', 'admin', 'agent'));

-- Audit trail of handling actions.
create table if not exists public.conversation_events (
    id              uuid primary key default gen_random_uuid(),
    conversation_id uuid        not null references public.conversations (id) on delete cascade,
    type            varchar(40) not null,
    actor_email     varchar(320),
    detail          text,
    created_at      timestamptz not null default now()
);
create index if not exists conversation_events_conversation_idx on public.conversation_events (conversation_id, created_at);
alter table public.conversation_events enable row level security;

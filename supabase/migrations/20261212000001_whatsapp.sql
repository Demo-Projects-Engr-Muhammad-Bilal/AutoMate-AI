-- Sprint 3: WhatsApp Cloud API message log.
-- One row per WhatsApp message id (wamid), inbound or outbound. The primary key makes
-- duplicate webhook deliveries of the same inbound message a no-op, and outbound rows
-- receive delivery status updates (sent / delivered / read / failed). Idempotent.

create table if not exists public.whatsapp_messages (
    wa_message_id   varchar(255) primary key,
    direction       varchar(10)  not null check (direction in ('inbound', 'outbound')),
    wa_id           varchar(32)  not null,
    conversation_id uuid         references public.conversations (id) on delete cascade,
    message_id      uuid         references public.messages (id) on delete set null,
    kind            varchar(20)  not null default 'text',
    status          varchar(20)  not null default 'received'
                    check (status in ('received', 'processing', 'processed', 'ignored', 'error',
                                      'accepted', 'sent', 'delivered', 'read', 'failed')),
    error           text,
    created_at      timestamptz  not null default now(),
    updated_at      timestamptz  not null default now()
);

create index if not exists whatsapp_messages_conversation_idx on public.whatsapp_messages (conversation_id, created_at);
create index if not exists whatsapp_messages_message_idx on public.whatsapp_messages (message_id);

-- Backend-only table: RLS on, no policies (the public Supabase keys cannot touch it).
alter table public.whatsapp_messages enable row level security;

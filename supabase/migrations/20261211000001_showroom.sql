-- Sprint 2: inventory, test drives, knowledge base (pgvector), admins, handover.
-- Idempotent. No dollar-quoted bodies (scripts/apply_migrations.py splits on ';').

create extension if not exists vector with schema extensions;

-- ---------- Admin allow-list (Supabase Auth users who may use the admin dashboard)
create table if not exists public.admin_users (
    user_id    uuid primary key references auth.users (id) on delete cascade,
    email      varchar(320) not null,
    created_at timestamptz  not null default now()
);

create or replace function public.is_admin() returns boolean
    language sql stable security definer set search_path = ''
    as 'select exists (select 1 from public.admin_users where user_id = auth.uid())';

revoke all on function public.is_admin() from public;
grant execute on function public.is_admin() to authenticated;

-- ---------- Vehicles
create table if not exists public.vehicles (
    id             uuid primary key default gen_random_uuid(),
    make           varchar(60)   not null check (length(trim(make)) > 0),
    model          varchar(60)   not null check (length(trim(model)) > 0),
    variant        varchar(80),
    model_year     smallint      not null check (model_year between 1950 and 2100),
    price          numeric(14,2) not null check (price >= 0),
    currency       char(3)       not null default 'PKR',
    transmission   varchar(20)   not null check (transmission in ('automatic', 'manual', 'cvt', 'dct', 'other')),
    fuel_type      varchar(20)   not null check (fuel_type in ('petrol', 'diesel', 'hybrid', 'plug_in_hybrid', 'electric', 'cng', 'lpg', 'other')),
    body_type      varchar(30),
    mileage_km     integer       not null default 0 check (mileage_km >= 0),
    condition      varchar(20)   not null check (condition in ('new', 'used', 'certified_pre_owned')),
    color          varchar(40),
    description    text,
    specifications jsonb         not null default '{}'::jsonb,
    availability   varchar(20)   not null default 'available' check (availability in ('available', 'reserved', 'sold')),
    images         jsonb         not null default '[]'::jsonb,
    is_active      boolean       not null default true,
    created_at     timestamptz   not null default now(),
    updated_at     timestamptz   not null default now()
);

create index if not exists vehicles_active_availability_idx on public.vehicles (is_active, availability);
create index if not exists vehicles_make_model_idx on public.vehicles (lower(make), lower(model));
create index if not exists vehicles_price_idx on public.vehicles (price);
create index if not exists vehicles_year_idx on public.vehicles (model_year);

-- ---------- Test-drive requests
create table if not exists public.test_drive_requests (
    id              uuid primary key default gen_random_uuid(),
    vehicle_id      uuid         not null references public.vehicles (id) on delete restrict,
    conversation_id uuid         references public.conversations (id) on delete set null,
    channel         varchar(20)  not null default 'website' check (channel in ('website', 'whatsapp', 'admin')),
    customer_name   varchar(120) not null check (length(trim(customer_name)) > 0),
    contact_number  varchar(32)  not null,
    preferred_date  date         not null,
    preferred_time  time         not null,
    status          varchar(20)  not null default 'new' check (status in ('new', 'contacted', 'confirmed', 'completed', 'cancelled')),
    admin_notes     text,
    created_at      timestamptz  not null default now(),
    updated_at      timestamptz  not null default now()
);

create index if not exists test_drive_status_created_idx on public.test_drive_requests (status, created_at desc);
create index if not exists test_drive_vehicle_idx on public.test_drive_requests (vehicle_id);
create index if not exists test_drive_conversation_idx on public.test_drive_requests (conversation_id);

-- ---------- Knowledge base
create table if not exists public.knowledge_documents (
    id             uuid primary key default gen_random_uuid(),
    title          varchar(200) not null,
    filename       varchar(255) not null,
    storage_path   text,
    content_sha256 char(64)     not null unique,
    size_bytes     integer      not null check (size_bytes > 0),
    page_count     integer,
    chunk_count    integer      not null default 0,
    status         varchar(20)  not null default 'uploaded' check (status in ('uploaded', 'processing', 'ready', 'failed')),
    error_message  text,
    uploaded_by    uuid,
    created_at     timestamptz  not null default now(),
    updated_at     timestamptz  not null default now()
);

create table if not exists public.document_chunks (
    id          uuid primary key default gen_random_uuid(),
    document_id uuid    not null references public.knowledge_documents (id) on delete cascade,
    chunk_index integer not null,
    page_number integer,
    content     text    not null,
    embedding   extensions.vector(768) not null,
    created_at  timestamptz not null default now(),
    unique (document_id, chunk_index)
);

create index if not exists document_chunks_embedding_idx
    on public.document_chunks using hnsw (embedding extensions.vector_cosine_ops);

-- ---------- Human handover on conversations
alter table public.conversations add column if not exists handover_reason text;
alter table public.conversations add column if not exists handover_requested_at timestamptz;
create index if not exists conversations_status_idx on public.conversations (status, updated_at desc);

-- ---------- Row Level Security: backend-only tables (no policies => no Data API access)
alter table public.admin_users enable row level security;
alter table public.vehicles enable row level security;
alter table public.test_drive_requests enable row level security;
alter table public.knowledge_documents enable row level security;
alter table public.document_chunks enable row level security;

-- ---------- Private Storage bucket for knowledge-base PDFs (10 MB, PDF only)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('knowledge-base', 'knowledge-base', false, 10485760, array['application/pdf'])
on conflict (id) do nothing;

drop policy if exists "kb admins read" on storage.objects;
create policy "kb admins read" on storage.objects for select to authenticated
    using (bucket_id = 'knowledge-base' and public.is_admin());

drop policy if exists "kb admins insert" on storage.objects;
create policy "kb admins insert" on storage.objects for insert to authenticated
    with check (bucket_id = 'knowledge-base' and public.is_admin());

drop policy if exists "kb admins delete" on storage.objects;
create policy "kb admins delete" on storage.objects for delete to authenticated
    using (bucket_id = 'knowledge-base' and public.is_admin());

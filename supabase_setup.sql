-- Run this once in Supabase Dashboard > SQL Editor.
-- The Streamlit app uses the SERVICE ROLE key on the server only.

create extension if not exists pgcrypto;

create table if not exists public.wedding_guests (
  id uuid primary key default gen_random_uuid(),
  guest_name text not null,
  code_hash text not null unique,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.wedding_settings (
  key text primary key,
  value text not null default ''
);

create table if not exists public.access_logs (
  id bigint generated always as identity primary key,
  guest_id uuid references public.wedding_guests(id) on delete set null,
  guest_name text not null default 'Unknown',
  outcome text not null check (outcome in ('approved','blocked')),
  detail text not null default '',
  accessed_at timestamptz not null default now()
);

alter table public.wedding_guests enable row level security;
alter table public.wedding_settings enable row level security;
alter table public.access_logs enable row level security;

-- Intentionally create NO anon/authenticated policies. Only the server-side
-- service-role key used by Streamlit can read/write these tables.

insert into public.wedding_settings(key,value) values
 ('bride','Bride Name'),
 ('bride_father','Bride Father Name'),
 ('bride_mother','Bride Mother Name'),
 ('groom','Groom Name'),
 ('groom_father','Groom Father Name'),
 ('groom_mother','Groom Mother Name')
on conflict (key) do nothing;

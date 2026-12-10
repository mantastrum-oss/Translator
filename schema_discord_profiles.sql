-- Translator: public Discord profiles of users who asked for a translation, so the
-- analytics dashboard can show and search users by name (privacy notice §1, §4).
-- Written by the bot (service role) when a profile changes or a day after the last
-- write, so updated_at is roughly "last used". The bot deletes rows not updated for
-- 60 days (DISCORD_PROFILE_RETENTION_DAYS). Run in the Supabase SQL editor (DEV, then PROD).

create table if not exists public.discord_profiles (
  user_id       text        primary key,
  username      text        not null,               -- Discord username (unique handle)
  display_name  text,                               -- Discord global display name, if set
  avatar_hash   text,                               -- the account's avatar; null = Discord default
  updated_at    timestamptz not null default now()
);
create index if not exists discord_profiles_updated_at_idx on public.discord_profiles (updated_at);

alter table public.discord_profiles enable row level security;  -- no policies: service role only
-- PROD doesn't grant new tables to API roles automatically: grant explicitly, service_role only.
revoke all on public.discord_profiles from anon, authenticated;
grant select, insert, update, delete on public.discord_profiles to service_role;

-- Check (both should be: anon false, service_role true):
-- select has_table_privilege('anon', 'public.discord_profiles', 'select'),
--        has_table_privilege('service_role', 'public.discord_profiles', 'insert');

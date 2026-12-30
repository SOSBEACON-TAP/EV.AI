-- Run once in Supabase > SQL Editor. (If you ran an older version of this file, first run: drop table if exists public.ai_usage cascade;) Counts free-AI messages per person per day (UTC).
create table if not exists public.ai_usage (
  user_id text not null,
  day date not null default (now() at time zone 'utc')::date,
  count int not null default 0,
  primary key (user_id, day)
);
alter table public.ai_usage enable row level security;   -- no policies: only the Edge Function (service role) touches it

-- Adds one message and returns the new count, or -1 when the daily limit is already used up.
create or replace function public.ev_ai_take(uid text, daily_limit int) returns int
language plpgsql security definer set search_path = public as $$
declare d date := (now() at time zone 'utc')::date; n int;
begin
  insert into ai_usage(user_id, day, count) values (uid, d, 0) on conflict do nothing;
  update ai_usage set count = count + 1 where user_id = uid and day = d and count < daily_limit returning count into n;
  if n is null then return -1; end if;
  return n;
end $$;
revoke all on function public.ev_ai_take(text, int) from public, anon, authenticated;

-- Tabela do ranking global. Rode no SQL Editor do projeto Supabase do jogo.
create table if not exists public.scores (
    id bigint generated always as identity primary key,
    name text not null check (char_length(name) between 1 and 12),
    level smallint not null check (level between 0 and 9),
    time_seconds real not null check (time_seconds between 5 and 3600),  -- recusa tempos impossíveis
    created_at timestamptz not null default now()
);

create index if not exists scores_level_time on public.scores (level, time_seconds);

-- qualquer jogador (chave pública) pode ler e inserir, mas não pode editar nem apagar
alter table public.scores enable row level security;

drop policy if exists "ler ranking" on public.scores;
create policy "ler ranking" on public.scores for select to anon using (true);

drop policy if exists "enviar score" on public.scores;
create policy "enviar score" on public.scores for insert to anon with check (true);

grant select, insert on public.scores to anon;

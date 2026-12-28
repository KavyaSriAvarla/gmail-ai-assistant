create extension if not exists vector with schema extensions;

create table email_chunks (
  id bigint generated always as identity primary key,
  email_id text not null,
  chunk_index int not null,
  sender text,
  subject text,
  email_date timestamptz,
  content text not null,
  embedding vector(768),
  created_at timestamptz default now(),
  unique (email_id, chunk_index)
);

create function match_email_chunks(
  query_embedding vector(768),
  match_count int default 5
)
returns table (
  id bigint, email_id text, sender text, subject text,
  email_date timestamptz, content text, similarity float
)
language sql stable
as $$
  select id, email_id, sender, subject, email_date, content,
         1 - (embedding <=> query_embedding) as similarity
  from email_chunks
  order by embedding <=> query_embedding
  limit match_count;
$$;
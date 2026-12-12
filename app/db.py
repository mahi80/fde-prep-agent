from __future__ import annotations

from typing import Any

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

SCHEMA = [
    """create table if not exists documents (
        id bigserial primary key,
        path text unique not null,
        title text not null,
        round text,
        topic text,
        source text,
        content text not null,
        content_hash text not null,
        created_at timestamptz not null default now()
    )""",
    """create table if not exists chunks (
        id bigserial primary key,
        document_id bigint not null references documents(id) on delete cascade,
        ordinal int not null,
        content text not null,
        embedding vector({dim}) not null,
        tsv tsvector generated always as (to_tsvector('english', content)) stored,
        unique (document_id, ordinal)
    )""",
    "create index if not exists chunks_embedding_idx on chunks using hnsw (embedding vector_cosine_ops)",
    "create index if not exists chunks_tsv_idx on chunks using gin (tsv)",
    """create table if not exists sessions (
        id uuid primary key default gen_random_uuid(),
        title text not null,
        created_at timestamptz not null default now()
    )""",
    """create table if not exists messages (
        id bigserial primary key,
        session_id uuid not null references sessions(id) on delete cascade,
        role text not null,
        content text not null,
        citations jsonb,
        created_at timestamptz not null default now()
    )""",
    """create table if not exists facts (
        id bigserial primary key,
        content text not null,
        kind text not null default 'weak_spot',
        source text not null default 'grading',
        created_at timestamptz not null default now()
    )""",
]


class Database:
    def __init__(self, conninfo: str, embed_dim: int = 384):
        with psycopg.connect(conninfo, autocommit=True) as conn:
            conn.execute("create extension if not exists vector")

        self.embed_dim = embed_dim
        self.pool = ConnectionPool(
            conninfo,
            min_size=1,
            max_size=6,
            open=True,
            configure=register_vector,
            kwargs={"row_factory": dict_row},
        )
        self.pool.wait(timeout=30)

    def migrate(self) -> None:
        with self.pool.connection() as conn:
            for statement in SCHEMA:
                conn.execute(statement.format(dim=int(self.embed_dim)))
            conn.commit()

    def close(self) -> None:
        self.pool.close()

    # -- corpus ---------------------------------------------------------

    def upsert_document(
        self,
        *,
        path: str,
        title: str,
        round_: str | None,
        topic: str | None,
        source: str | None,
        content: str,
        content_hash: str,
    ) -> int | None:
        """Return the new document id, or None when the hash is unchanged."""
        with self.pool.connection() as conn:
            row = conn.execute(
                "select id, content_hash from documents where path = %s", (path,)
            ).fetchone()
            if row and row["content_hash"] == content_hash:
                return None
            if row:
                conn.execute("delete from documents where id = %s", (row["id"],))
            new = conn.execute(
                """insert into documents (path, title, round, topic, source, content, content_hash)
                   values (%s, %s, %s, %s, %s, %s, %s) returning id""",
                (path, title, round_, topic, source, content, content_hash),
            ).fetchone()
            conn.commit()
            return int(new["id"])

    def insert_chunks(self, document_id: int, texts: list[str], vectors: list[list[float]]) -> None:
        rows = [
            (document_id, ordinal, text, Vector(vector))
            for ordinal, (text, vector) in enumerate(zip(texts, vectors, strict=True))
        ]
        with self.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """insert into chunks (document_id, ordinal, content, embedding)
                       values (%s, %s, %s, %s)""",
                    rows,
                )
            conn.commit()

    def reset_corpus(self) -> None:
        with self.pool.connection() as conn:
            conn.execute("delete from documents")
            conn.commit()

    def corpus_stats(self) -> dict[str, int]:
        with self.pool.connection() as conn:
            row = conn.execute(
                """select (select count(*) from documents) as documents,
                          (select count(*) from chunks) as chunks"""
            ).fetchone()
        return {"documents": int(row["documents"]), "chunks": int(row["chunks"])}

    # -- retrieval ------------------------------------------------------

    def vector_search(
        self, embedding: list[float], limit: int, round_: str | None = None
    ) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """select c.id, c.content, d.title, d.source, d.round, d.topic,
                          1 - (c.embedding <=> %(vec)s) as score
                   from chunks c
                   join documents d on d.id = c.document_id
                   where (%(round)s::text is null or d.round = %(round)s)
                   order by c.embedding <=> %(vec)s
                   limit %(limit)s""",
                {"vec": Vector(embedding), "round": round_, "limit": limit},
            ).fetchall()
        return [dict(row) for row in rows]

    def lexical_search(
        self, query: str, limit: int, round_: str | None = None
    ) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """with q as (select websearch_to_tsquery('english', %(query)s) as tsq)
                   select c.id, c.content, d.title, d.source, d.round, d.topic,
                          ts_rank_cd(c.tsv, q.tsq) as score
                   from chunks c
                   join documents d on d.id = c.document_id, q
                   where c.tsv @@ q.tsq
                     and (%(round)s::text is null or d.round = %(round)s)
                   order by score desc
                   limit %(limit)s""",
                {"query": query, "round": round_, "limit": limit},
            ).fetchall()
        return [dict(row) for row in rows]

    # -- conversation memory -------------------------------------------

    def session_exists(self, session_id: str) -> bool:
        with self.pool.connection() as conn:
            row = conn.execute("select 1 from sessions where id = %s", (session_id,)).fetchone()
        return row is not None

    def create_session(self, title: str) -> str:
        with self.pool.connection() as conn:
            row = conn.execute(
                "insert into sessions (title) values (%s) returning id", (title,)
            ).fetchone()
            conn.commit()
        return str(row["id"])

    def list_sessions(self, limit: int = 20) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """select s.id, s.title, s.created_at,
                          (select count(*) from messages m where m.session_id = s.id) as messages
                   from sessions s order by s.created_at desc limit %s""",
                (limit,),
            ).fetchall()
        return [_session(row) for row in rows]

    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        citations: list[dict[str, Any]] | None = None,
    ) -> None:
        with self.pool.connection() as conn:
            conn.execute(
                """insert into messages (session_id, role, content, citations)
                   values (%s, %s, %s, %s)""",
                (session_id, role, content, Jsonb(citations) if citations else None),
            )
            conn.commit()

    def get_messages(self, session_id: str, limit: int = 8) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                """select role, content, citations, created_at from (
                       select * from messages where session_id = %s order by id desc limit %s
                   ) recent order by id asc""",
                (session_id, limit),
            ).fetchall()
        return [
            {
                "role": row["role"],
                "content": row["content"],
                "citations": row["citations"] or [],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]

    # -- long-term memory ----------------------------------------------

    def add_fact(self, content: str, kind: str = "weak_spot", source: str = "grading") -> int:
        with self.pool.connection() as conn:
            row = conn.execute(
                "insert into facts (content, kind, source) values (%s, %s, %s) returning id",
                (content, kind, source),
            ).fetchone()
            conn.commit()
        return int(row["id"])

    def list_facts(self, limit: int = 30) -> list[dict[str, Any]]:
        with self.pool.connection() as conn:
            rows = conn.execute(
                "select id, content, kind, source, created_at from facts order by id desc limit %s",
                (limit,),
            ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "content": row["content"],
                "kind": row["kind"],
                "source": row["source"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]

    def delete_fact(self, fact_id: int) -> bool:
        with self.pool.connection() as conn:
            result = conn.execute("delete from facts where id = %s", (fact_id,))
            conn.commit()
        return result.rowcount > 0


def _session(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(row["id"]),
        "title": row["title"],
        "messages": int(row["messages"]),
        "created_at": row["created_at"].isoformat(),
    }

# Documind Codebase Engine — Development Log

## 2026-12-02 — Phase 0: Project Scaffolding & Base Setup
- **Branch:** `main` (initial setup)
- **Commit:** `chore(init): scaffold FastAPI backend, Ollama config, and Alembic setup`
- **What Changed:**
  - Initialized repository structure (`app/`, `storage/`, `tests/`).
  - Configured `qwen3-embedding:0.6b` (768d) and `qwen2.5-coder:7b` via Ollama in `app/core/config.py`.
  - Created PostgreSQL connection (`app/db/database.py`), Alembic configuration, and `/health` endpoint.
- **Verified By:** `GET /health` returned HTTP 200 with active model settings; `ollama list` confirmed both models available.
- **Next Step:** Phase 1 — Create database models (`projects`, `code_snapshots`, `code_chunks`, `generated_docs`) + HNSW Alembic migration on branch `feature/db-schema-and-hnsw`.

## 2026-12-12 — Phase 1: Database Schema & pgvector HNSW Index
- **Branch:** `feature/db-schema-and-hnsw` (merged to `main`)
- **Commit:** `feat(db): add project, snapshot, code_chunk (HNSW), and generated_doc models`
- **What Changed:**
  - Added `ProjectModel`, `CodeSnapshotModel`, `CodeChunkModel`, and `GeneratedDocModel` in `app/models/`.
  - Configured HNSW cosine index (`m=16, ef_construction=64`) on `code_chunks.embedding` using configured vector dimensions.
  - Updated `alembic/env.py` and generated migration `2cd3f82ad8ba_create_projects_snapshots_code_chunks_.py` with `pgvector` support.
- **Verified By:** `alembic upgrade head` succeeded, `\dt` / `\di` confirmed all tables and `ix_code_chunks_embedding_hnsw`, and `GET /health` returned HTTP 200.
- **Next Step:** Implement safe `.zip` archive extraction & ignore filtering on `feature/zip-extractor`.
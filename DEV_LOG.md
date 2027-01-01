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

## 2026-12-15 — Phase 2: ZIP Extractor 
- **Branch:** `feature/zip-extractor`
- **Commit:** `feat(zip): add secure ZIP extraction with archive limits`
- **What Changed:**
  - Added configurable ZIP extraction limits in `app/core/config.py` and `.env.example`.
  - Created `app/services/zip_extractor.py` for secure ZIP extraction.
  - Added ZIP Slip protection, file filtering, size limits, compression-ratio checks, and directory-depth validation.
  - Added `MAX_ARCHIVE_ENTRIES` to limit total ZIP entries.
  - Added initial extraction tests in `tests/test_zip_extractor.py`.
- **Verified By:** 6 ZIP extractor tests passed.
- **Next Step:** Zip extraction hardening

## 2026-12-30 — ZIP Extractor Hardening
- **Branch:** `feature/zip-extractor-hardening`
- **Commit:** `feat(zip): prevent duplicate archive path extraction`, `git commit -m "style(zip): format extractor security tests`, `test(zip): complete extraction security verification`
- **What Changed:**
  - Added duplicate archive path detection.
  - Added case-insensitive path comparison using `casefold()` for cross-platform protection.
  - Added tests for duplicate and case-insensitive duplicate ZIP entries.
  - Verified duplicate entries are rejected before extraction.
- **Verified By:** 8 ZIP extractor tests passed. Ruff and Python compilation checks passed.
- **Next Step:** Continue ZIP extraction security testing, failure handling, cleanup, and remaining Phase 2 integration work.

## 2026-12-31 — Project CRUD Implementation
- **Branch:** `feature/project-crud`
- **Commit:** `feat(api): implement project CRUD endpoints`
- **What Changed:**
  - Implemented Project CRUD endpoints for creating, listing, retrieving, updating, and deleting projects.
  - Added Pydantic request and response schemas.
  - Implemented SQLAlchemy-based project database operations.
  - Integrated the Project router with FastAPI.
  - Added API tests for Project CRUD operations.
- **Verified By:** All Project CRUD operations successfully tested against PostgreSQL through Swagger. Ruff and Python compilation checks passed.
- **Next Step:** Implement Snapshot CRUD and project version management.

## 2026-12-31 — Snapshot CRUD & Lifecycle Management
- **Branch:** `feature/snapshot-crud`
- **Commit:** `feat(api): implement snapshot CRUD endpoints`
- **What Changed:**
  - Implemented Snapshot creation, listing, retrieval, updating, and deletion endpoints.
  - Added automatic snapshot version numbering within each project.
  - Added snapshot status and metadata management.
  - Added database-level unique constraint for project and snapshot version.
  - Integrated snapshot operations with existing Project relationships.
- **Verified By:** Snapshot creation, version numbering, listing, retrieval, updating, and deletion successfully verified against PostgreSQL. Confirmed project records and remaining snapshots are preserved after deletion.
- **Next Step:** Complete Snapshot CRUD automated testing and move towards ZIP ingestion and AST parsing integration.

## 2026-12-31 — Phase 3.1 & 3.2: AST Foundation & Python Parsing
- **Branch:** `feature/ast-parser-chunker`
- **What Changed:**
  - Established the common AST parser interface and parser registry.
  - Integrated Tree-sitter using `tree-sitter-language-pack`.
  - Implemented the unified source parsing and chunking service.
  - Added Python AST parsing for classes, functions, methods, and decorated definitions.
  - Captured symbol names, types, parent relationships, and exact source line ranges.
  - Added SHA-256 content hashing for extracted code symbols.
  - Added syntax-error reporting and unsupported-file handling.
  - Resolved Tree-sitter 2.x API compatibility.
- **Verified By:** 9 AST tests passed. Ruff checks, formatting checks, and Python compilation passed.
- **Next Step:** Implement JavaScript and TypeScript AST parsing.

## 2026-12-31 — Phase 3.3: JavaScript & TypeScript AST Parsing
- **Branch:** `feature/ast-parser-chunker`
- **What Changed:**
  - Implemented Tree-sitter-based JavaScript and TypeScript parsers.
  - Added support for `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.mts`, `.cts`, and `.tsx`.
  - Added extraction of functions, classes, methods, interfaces, and type aliases.
  - Integrated both parsers into the existing parser registry.
  - Added tests for JavaScript, TypeScript, arrow functions, and TSX components.
  - Fixed Ruff class-attribute and unused-variable issues.
- **Verified By:** AST tests passed. Ruff checks, formatting checks, and Python compilation passed.
- **Next Step:** Implement Java and C# AST parsing.

## 2026-12-31 — Phase 3.4: Java + C# AST Parsing

- **Branch:** `feature/java-csharp-ast`
- **What Changed:**
  - Implemented Java AST parser using Tree-sitter.
  - Added extraction of classes, interfaces, methods, constructors, enums, records and annotations.
  - Implemented C# AST parser using Tree-sitter.
  - Added extraction of classes, interfaces, structs, records, methods, constructors, properties, indexers and events.
  - Integrated Java and C# extensions into the existing parser registry.
  - Preserved symbol relationships, source line ranges and SHA-256 content hashes.
  - Added parser tests for both languages, including syntax-error handling.
- **Verified By:** 18 AST tests passed. Ruff and Python compilation checks passed.
- **Next Step:** Implement VB.NET AST parsing and complete multi-language AST integration.

## 2026-12-31 — Phase 3.5: VB.NET AST Parser
- **Branch:** feature/vbnet-ast
- **What Changed:**
  - Added VB.NET Tree-sitter parser.
  - Added extraction for classes, interfaces, modules, methods, properties, constructors and enums.
  - Added namespace and nested class handling.
  - Integrated VB.NET extensions into the parser registry.
  - Added parser and registry tests.
- **Verified By:** AST tests, Ruff and Python compilation checks passed.
- **Next Step:** Multi-language AST integration and dependency analysis.

## 2027-01-01 — Phase 3.6: Multi-language AST Integration
- **Branch:** `feature/ast-multilanguage-integration`
- **What Changed:**
  - Implemented a unified AST integration layer for processing multiple source files.
  - Integrated the existing Python, JavaScript, TypeScript, Java, C# and VB.NET parsers.
  - Added source file path normalization and consistent symbol metadata handling.
  - Added SHA-256 fingerprint generation for source content.
  - Implemented file-level error isolation to prevent individual parsing failures from interrupting processing.
  - Added integration tests for multi-language parsing, source references, fingerprints and error handling.
- **Verified By:** Integration tests, complete test suite, Ruff checks, formatting checks and Python compilation checks passed.
- **Next Step:** Complete CI verification and merge into main, then implement AST symbol relationship extraction and dependency analysis in Phase 3.7.


## 2027-01-01 — Phase 3.7: AST Symbol Relationships & Dependency Analysis

- **Branch:** `feature/ast-relationships`
- **What Changed:**
  - Implemented AST-based relationship extraction across supported languages.
  - Added import and dependency reference extraction.
  - Added Python class inheritance and function/method call detection.
  - Added inheritance relationship evidence for Java and C#.
  - Preserved source file paths and line references for extracted relationships.
  - Added file-level error isolation during relationship extraction.
  - Added unit and integration tests for imports, inheritance, method calls and error handling.
- **Verified By:** Relationship extraction tests, complete test suite, Ruff checks, formatting checks and Python compilation checks passed.
- **Next Step:** Implement repository-wide symbol indexing and cross-file dependency resolution in Phase 3.8.


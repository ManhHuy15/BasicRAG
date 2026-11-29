-- ============================================================
-- Database setup for RAG Service — RUN ONCE
--
-- NOTE: This script has 2 PARTS executed on 2 DIFFERENT CONNECTIONS.
-- It cannot be run as a single batch because extensions must be
-- created while connected TO the target database (extensions are per-DB).
-- ============================================================


-- Part 1: Run while connected to the default database (postgres)
CREATE DATABASE rag_db;

-- Part 2: Connect TO the newly created database (rag_db) and run:
CREATE EXTENSION IF NOT EXISTS vector;


SELECT current_database() AS db, extversion AS pgvector_version
FROM pg_extension
WHERE extname = 'vector';
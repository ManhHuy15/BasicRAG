-- ============================================================
-- Setup database cho RAG Service — CHẠY MỘT LẦN
--
-- LƯU Ý: file này gồm 2 PHẦN chạy trên 2 KẾT NỐI KHÁC NHAU.
-- Không thể chạy cả file một lượt, vì extension phải được tạo
-- khi đã kết nối VÀO database mới (extension là theo từng database).
-- ============================================================


-- Phần 1: chạy khi kết nối vào database mặc định (postgres)
CREATE DATABASE rag_db;

-- Phần 2: kết nối VÀO database vừa tạo (rag_db) rồi chạy tiếp:
CREATE EXTENSION IF NOT EXISTS vector;


SELECT current_database() AS db, extversion AS pgvector_version
FROM pg_extension
WHERE extname = 'vector';
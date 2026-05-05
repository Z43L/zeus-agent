# Fase 4 - Nucleo de Datos Local (SQLite + sqlite-vec)

## Objetivo
Implementar capa de persistencia local unica con SQLite y busqueda vectorial con sqlite-vec.

## Entregables
- Esquema DB v1
- Migraciones
- Data access layer
- Instrumentacion de retrieval logs

## Esquema minimo propuesto
- `documents(id, source, uri, checksum, created_at)`
- `chunks(id, document_id, chunk_index, text, metadata_json)`
- `embeddings(id, chunk_id, model, dim, vector)`
- `retrieval_logs(id, query, topk_json, latency_ms, created_at)`
- `memory_events(id, session_id, kind, payload_json, created_at)`
- `eval_runs(id, suite, score_json, created_at)`

## Plan tecnico
1. Definir DB path profile-safe con `get_hermes_home()`
2. Crear migrador versionado
3. Implementar repositorio de lectura/escritura
4. Añadir indices y pruebas de rendimiento base

## Modulos a tocar
- Nuevo paquete de storage (p.ej. `agent/storage/`)
- Integracion con RAG y memoria

## Riesgos
- Diseño inicial insuficiente para escalado
- Sobrecoste de serializacion JSON

## Criterios de aceptacion
- CRUD estable para docs/chunks/embeddings
- Query vectorial local funcional
- Trazabilidad de retrieval persistida

## Pruebas
- Unit tests DAO/repositorios
- Integracion con dataset pequeno
- Bench de latencia local

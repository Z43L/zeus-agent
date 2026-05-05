# Fase 5 - RAG v1 (Haystack + LlamaIndex)

## Objetivo
Construir pipeline RAG robusto local-first con ingestión y retrieval trazables.

## Entregables
- Ingestion pipeline
- Retriever principal + fallback
- Citas de fuentes en respuesta
- Configuracion por proyecto/perfil

## Arquitectura
- LlamaIndex: loaders/parsers/chunking
- Haystack: orquestacion pipeline retrieval/rerank
- Backend vectorial: sqlite-vec

## Plan tecnico
1. Ingestion adapters (file, markdown, pdf opcional)
2. Chunking configurable por tipo de documento
3. Embeddings provider abstraido
4. Retrieval top-k + opcional rerank
5. Logging de evidencia en SQLite

## Modulos a tocar
- `agent/` (context/memory hooks)
- nuevo modulo `rag/` o `agent/rag/`
- settings en config

## Riesgos
- Dependencias pesadas si no se modulariza bien
- Latencia por chunking/embedding suboptimo

## Criterios de aceptacion
- Mejora medible frente a baseline sin RAG
- Respuestas con fuentes trazables
- Pipeline configurable sin tocar codigo

## Pruebas
- E2E con corpus controlado
- Exactitud factual y grounding
- Latencia P50/P95

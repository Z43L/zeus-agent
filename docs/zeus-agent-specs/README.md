# Zeus Agent - Documento Tecnico Operativo (Master)

Fecha: 2026-05-05
Estado: Borrador operativo v1

## Objetivo
Transformar Zeus Agent en Zeus Agent con:
- Rebranding total Hermes -> Zeus (sin referencias visibles a Hermes)
- Rediseño UI Web minimalista/profesional en tonos azules
- Rediseño TUI estilo CodexCLI con identidad Zeus y logo ASCII de rayo
- Stack local-first sin Docker: sqlite-vec + Haystack + LlamaIndex + Hindsight + DSPy
- GraphRAG selectivo en fase avanzada

## Restricciones de arquitectura
- Sin Docker obligatorio en runtime ni setup principal
- Instalacion y configuracion con script de setup unificado
- Persistencia local en SQLite
- Indexado vectorial con sqlite-vec
- Compatibilidad multiplataforma: macOS, Linux, WSL2

## Fases
- [Fase 0 - Rebranding Total](./phase-0-rebranding-total.md)
- [Fase 1 - Rediseño UI Web](./phase-1-web-ui-redesign.md)
- [Fase 2 - Rediseño TUI](./phase-2-tui-redesign.md)
- [Fase 3 - Setup Unificado Sin Docker](./phase-3-unified-setup.md)
- [Fase 4 - Nucleo de Datos Local](./phase-4-local-data-core.md)
- [Fase 5 - RAG v1](./phase-5-rag-v1.md)
- [Fase 6 - Memoria y Automejora](./phase-6-memory-self-improvement.md)
- [Fase 7 - Evaluacion Continua](./phase-7-evaluation-quality.md)
- [Fase 8 - GraphRAG v2 Selectivo](./phase-8-graphrag-v2.md)

## Secuencia recomendada
1. Fase 0 y 1
2. Fase 2 y 3
3. Fase 4 y 5
4. Fase 6 y 7
5. Fase 8

## Definicion de terminado global
- 0 referencias visibles a Hermes en UX, docs publicas y mensajes de interfaz
- Onboarding en una sola ejecucion de setup
- RAG local operativo con trazabilidad en SQLite
- Bucle de mejora con metricas y gates de calidad
- UI web y TUI coherentes bajo brand Zeus

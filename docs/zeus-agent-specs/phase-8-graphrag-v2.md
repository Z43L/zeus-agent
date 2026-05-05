# Fase 8 - GraphRAG v2 Selectivo

## Objetivo
Incorporar GraphRAG solo en dominios donde supere al RAG clasico.

## Entregables
- Pipeline GraphRAG opcional
- Router de consulta (RAG clasico vs GraphRAG)
- Evaluacion comparativa A/B

## Estrategia
- Default: RAG clasico
- Activacion GraphRAG por dominio o tipo de pregunta
- Fallback automatico a clasico ante timeout/error

## Plan tecnico
1. Definir dominios candidatos (alta relacion entre entidades)
2. Construir pipeline de extraccion de entidades/relaciones
3. Implementar enrutador con reglas + metricas
4. Medir ganancia neta de precision vs coste/latencia

## Riesgos
- Complejidad de mantenimiento
- Coste de indexacion de grafos

## Criterios de aceptacion
- Mejora significativa en dominios objetivo
- Sin impacto negativo en consultas generales

## Pruebas
- Benchmark por dominio
- Comparativa latencia/coste/calidad
- Pruebas de fallback

# Fase 7 - Evaluacion Continua y Calidad

## Objetivo
Formalizar control de calidad continuo para cada release.

## Entregables
- Suite de evaluacion versionada
- Dashboard de metricas
- Quality gates de merge/release

## KPIs iniciales
- Accuracy factual
- Grounding/citation quality
- Tool success rate
- Latencia P50/P95
- Costo estimado por tarea

## Plan tecnico
1. Dataset interno por dominios y dificultad
2. Runner de evaluacion local y CI
3. Reporte automatico en PR/release
4. Regla de no-regresion por umbrales

## Riesgos
- Dataset sesgado
- Flakiness en pruebas no deterministas

## Criterios de aceptacion
- Ningun release sin reporte de evaluacion
- Gates bloquean degradaciones relevantes

## Pruebas
- Repetibilidad de benchmark
- Sensibilidad de metricas ante cambios reales

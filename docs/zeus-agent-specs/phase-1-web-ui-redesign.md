# Fase 1 - Rediseño UI Web

## Objetivo
Construir una UI web profesional, limpia y minimalista con tonos azules y bordes redondeados.

## Principios de diseño
- Jerarquia visual clara
- Densidad moderada (sin ruido)
- Accesibilidad minima AA en contraste
- Tokens de diseño centralizados

## Entregables
- Design system v1 (tokens + componentes)
- Tema Zeus Blue
- Refactor visual de paginas principales

## Arquitectura UI
- Tokens CSS globales en `website/src/css/custom.css` o capa de theme
- Componentes reutilizables: cards, badges, inputs, tabs, tables, alerts
- Estados unificados: loading/empty/error/success

## Paleta inicial (propuesta)
- Primary: `#1D4ED8`
- Primary soft: `#DBEAFE`
- Accent: `#0EA5E9`
- Text: `#0F172A`
- Surface: `#F8FAFC`
- Border: `#CBD5E1`
- Radius scale: `10px`, `14px`, `18px`

## Plan tecnico
1. Auditar layout actual y deuda visual
2. Definir tokens y variables
3. Refactor de componentes base
4. Aplicar tema a home/docs criticos
5. Responsive pass desktop/mobile

## Modulos a tocar
- `website/src/css/custom.css`
- `website/src/components/**`
- `website/src/pages/**`
- `website/static/img/**`

## Riesgos
- Regresiones visuales por estilos globales
- Inconsistencia entre componentes heredados

## Criterios de aceptacion
- Coherencia visual total en paginas clave
- Layout responsive estable
- Estados UX completos en vistas principales

## Pruebas
- Build website
- Regression screenshots (si aplica)
- QA manual en resoluciones 1440/1024/768/390

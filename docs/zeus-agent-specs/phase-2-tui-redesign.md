# Fase 2 - Rediseño TUI estilo CodexCLI + Zeus

## Objetivo
Rediseñar la TUI para un look profesional estilo CodexCLI, manteniendo identidad Zeus con logo ASCII de rayo.

## Entregables
- Header Zeus con ASCII lightning
- Tema visual azul minimal
- Mejoras de legibilidad en transcript y actividad de tools

## Lineamientos
- Menos ornamentacion, mas legibilidad
- Separacion clara entre prompt, tool stream y respuesta
- Consistencia con Web UI

## Plan tecnico
1. Diseñar variantes del logo ASCII y seleccionar una estable
2. Actualizar branding en Ink (`ui-tui/src`)
3. Ajustar estilos de bloques de actividad y output
4. Revisar compatibilidad dashboard PTY

## Modulos a tocar
- `ui-tui/src/app.tsx`
- `ui-tui/src/components/*`
- `ui-tui/src/theme.ts`
- `tui_gateway/*` (eventos de branding si aplica)
- `hermes_cli/skin_engine.py` (sincronizacion visual CLI clasica)

## Riesgos
- Desalineacion con render en terminales estrechos
- Problemas de ancho Unicode en ASCII art

## Criterios de aceptacion
- Render correcto en 80/100/120 columnas
- Identidad Zeus visible y limpia
- Sin degradar flujo de slash commands/aprobaciones

## Pruebas
- `npm run type-check` en `ui-tui`
- `npm test` en `ui-tui`
- Smoke `hermes --tui` y dashboard `/chat`

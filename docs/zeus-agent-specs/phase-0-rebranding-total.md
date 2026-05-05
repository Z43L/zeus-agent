# Fase 0 - Rebranding Total Hermes -> Zeus

## Objetivo
Eliminar cualquier referencia visible a "Hermes" y consolidar naming Zeus Agent en CLI, TUI, Web, docs y assets.

## Alcance
- Branding visible al usuario
- Mensajes de ayuda, banners, labels, textos web/docs
- Renombrado de assets (logos, favicon, banners)
- Alias de compatibilidad temporal para comandos antiguos

## Fuera de alcance
- Refactor masivo de nombres internos de modulos Python en esta fase
- Cambios funcionales en runtime

## Entregables
- Diccionario de naming oficial (Zeus Agent)
- Script de auditoria de referencias legacy
- PRs de rebranding por subsistema

## Plan tecnico
1. Inventario: ejecutar busqueda repo de "Hermes" y variantes.
2. Clasificacion: visible al usuario vs interno tecnico.
3. Sustitucion por capas:
- Capa 1: Web/docs/README/public assets
- Capa 2: CLI/TUI copy y branding runtime
- Capa 3: Plugins/skills public-facing text
4. Compatibilidad:
- Mantener comandos legacy con deprecacion controlada
- Mensaje de migracion no intrusivo

## Modulos a tocar
- `README.md`
- `website/` (docs + src + static/img)
- `cli.py`, `hermes_cli/skin_engine.py`, `agent/display.py`
- `ui-tui/src/*`, `tui_gateway/*`

## Riesgos
- Romper links docs por cambios de slug
- Inconsistencia parcial entre CLI y gateway help

## Mitigacion
- Redirects o aliases de rutas docs
- Test de snapshot para help/comandos

## Criterios de aceptacion
- 0 ocurrencias de "Zeus Agent" en UI visible
- 0 textos legacy en banners, help, landing docs
- Alias legacy funcionando en compatibilidad

## Pruebas
- Grep automatizado de cadenas prohibidas
- Smoke tests CLI/TUI/web docs

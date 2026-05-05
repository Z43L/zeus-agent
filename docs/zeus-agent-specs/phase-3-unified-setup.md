# Fase 3 - Setup Unificado Sin Docker

## Objetivo
Unificar instalacion y configuracion en un solo script reproducible, sin dependencia Docker.

## Entregables
- `setup-zeus.sh` (o evolucion de `setup-hermes.sh`)
- Wizard de configuracion inicial
- Comando `zeus doctor` para validacion integral

## Requisitos
- Crear/activar venv
- Instalar deps Python/Node necesarias
- Instalar y verificar `sqlite-vec`
- Validar embeddings provider configurado

## Plan tecnico
1. Diseñar flujo idempotente (se puede re-ejecutar)
2. Separar pasos por OS (macOS/Linux/WSL)
3. Añadir checks de version minima de Python y build tools
4. Integrar pruebas de humo post-setup

## Modulos a tocar
- `setup-hermes.sh` -> `setup-zeus.sh` (estrategia de transicion)
- `hermes_cli/setup_wizard.py` (si aplica)
- CLI commands de diagnostico

## Riesgos
- Variabilidad de toolchains por SO
- Fallos en wheels/compilacion de extensiones

## Criterios de aceptacion
- Setup exitoso en entorno limpio sin pasos manuales ocultos
- `doctor` confirma vector search + RAG deps + memoria

## Pruebas
- Test en macOS limpio
- Test en Ubuntu/WSL
- Re-run idempotente del setup

#!/bin/bash
# Backward-compatible wrapper.
# setup-hermes.sh is kept for transition, but the canonical installer is setup-zeus.sh.

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

exec "$SCRIPT_DIR/setup-zeus.sh" "$@"

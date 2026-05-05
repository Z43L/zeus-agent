#!/bin/bash
# ============================================================================
# Zeus Agent Setup Script (Unified, idempotent, no Docker required)
# ============================================================================
# Usage:
#   ./setup-zeus.sh [--skip-wizard] [--quick-wizard] [--skip-node] [--skip-doctor]
#                   [--force-recreate-venv] [--yes]
#
# This script:
# 1. Detects platform (desktop/server vs Termux)
# 2. Ensures Python 3.11 + virtualenv
# 3. Installs existing project dependencies
# 4. Installs/verifies sqlite-vec (new local vector backend dependency)
# 5. Installs optional Node deps for TUI/Web (unless skipped)
# 6. Creates command links for both `hermes` and `zeus` (transition phase)
# 7. Runs smoke checks (`doctor` + sqlite-vec import check)
# ============================================================================

set -e

GREEN='\033[0;32m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
RED='\033[0;31m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_VERSION="3.11"
SKIP_WIZARD=0
QUICK_WIZARD=0
SKIP_NODE=0
SKIP_DOCTOR=0
FORCE_RECREATE_VENV=0
ASSUME_YES=0

usage() {
    cat <<USAGE
Usage: ./setup-zeus.sh [options]

Options:
  --skip-wizard          Skip interactive setup wizard
  --quick-wizard         Run wizard in --quick mode
  --skip-node            Skip website/ui-tui npm install steps
  --skip-doctor          Skip post-setup doctor smoke check
  --force-recreate-venv  Recreate venv even if already present
  --yes                  Non-interactive defaults for prompts
  -h, --help             Show this help
USAGE
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --skip-wizard) SKIP_WIZARD=1 ;;
        --quick-wizard) QUICK_WIZARD=1 ;;
        --skip-node) SKIP_NODE=1 ;;
        --skip-doctor) SKIP_DOCTOR=1 ;;
        --force-recreate-venv) FORCE_RECREATE_VENV=1 ;;
        --yes) ASSUME_YES=1 ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option:${NC} $1"
            usage
            exit 1
            ;;
    esac
    shift
done

is_termux() {
    [ -n "${TERMUX_VERSION:-}" ] || [[ "${PREFIX:-}" == *"com.termux/files/usr"* ]]
}

get_command_link_dir() {
    if is_termux && [ -n "${PREFIX:-}" ]; then
        echo "$PREFIX/bin"
    else
        echo "$HOME/.local/bin"
    fi
}

get_shell_config() {
    if [[ "$SHELL" == *"zsh"* ]]; then
        echo "$HOME/.zshrc"
    elif [[ "$SHELL" == *"bash"* ]]; then
        if [ -f "$HOME/.bashrc" ]; then
            echo "$HOME/.bashrc"
        else
            echo "$HOME/.bash_profile"
        fi
    elif [ -f "$HOME/.zshrc" ]; then
        echo "$HOME/.zshrc"
    elif [ -f "$HOME/.bashrc" ]; then
        echo "$HOME/.bashrc"
    else
        echo ""
    fi
}

prompt_yes_no_default_yes() {
    local prompt="$1"
    if [ "$ASSUME_YES" -eq 1 ]; then
        return 0
    fi
    read -r -p "$prompt [Y/n] " REPLY
    [[ -z "$REPLY" || "$REPLY" =~ ^[Yy]$ ]]
}

ensure_uv() {
    if is_termux; then
        UV_CMD=""
        echo -e "${CYAN}→${NC} Termux detected — using stdlib venv + pip"
        return
    fi

    UV_CMD=""
    if command -v uv >/dev/null 2>&1; then
        UV_CMD="uv"
    elif [ -x "$HOME/.local/bin/uv" ]; then
        UV_CMD="$HOME/.local/bin/uv"
    elif [ -x "$HOME/.cargo/bin/uv" ]; then
        UV_CMD="$HOME/.cargo/bin/uv"
    fi

    if [ -n "$UV_CMD" ]; then
        echo -e "${GREEN}✓${NC} uv found ($($UV_CMD --version 2>/dev/null))"
        return
    fi

    echo -e "${CYAN}→${NC} Installing uv..."
    if curl -LsSf https://astral.sh/uv/install.sh | sh 2>/dev/null; then
        if [ -x "$HOME/.local/bin/uv" ]; then
            UV_CMD="$HOME/.local/bin/uv"
        elif [ -x "$HOME/.cargo/bin/uv" ]; then
            UV_CMD="$HOME/.cargo/bin/uv"
        fi
    fi

    if [ -z "$UV_CMD" ]; then
        echo -e "${RED}✗${NC} Failed to install uv"
        exit 1
    fi

    echo -e "${GREEN}✓${NC} uv installed ($($UV_CMD --version 2>/dev/null))"
}

ensure_python() {
    echo -e "${CYAN}→${NC} Checking Python $PYTHON_VERSION..."
    if is_termux; then
        if ! command -v python >/dev/null 2>&1; then
            echo -e "${RED}✗${NC} Python not found (Termux). Run: pkg install python"
            exit 1
        fi
        PYTHON_PATH="$(command -v python)"
        if ! "$PYTHON_PATH" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
            echo -e "${RED}✗${NC} Python 3.11+ required in Termux"
            exit 1
        fi
        echo -e "${GREEN}✓${NC} $($PYTHON_PATH --version 2>/dev/null)"
    else
        if $UV_CMD python find "$PYTHON_VERSION" >/dev/null 2>&1; then
            PYTHON_PATH="$($UV_CMD python find "$PYTHON_VERSION")"
            echo -e "${GREEN}✓${NC} $($PYTHON_PATH --version 2>/dev/null)"
        else
            echo -e "${CYAN}→${NC} Installing Python $PYTHON_VERSION via uv..."
            $UV_CMD python install "$PYTHON_VERSION"
            PYTHON_PATH="$($UV_CMD python find "$PYTHON_VERSION")"
            echo -e "${GREEN}✓${NC} $($PYTHON_PATH --version 2>/dev/null)"
        fi
    fi
}

setup_venv() {
    echo -e "${CYAN}→${NC} Preparing virtual environment..."

    if [ "$FORCE_RECREATE_VENV" -eq 1 ] && [ -d "venv" ]; then
        echo -e "${CYAN}→${NC} Recreating venv (--force-recreate-venv)"
        rm -rf venv
    fi

    if [ -d "venv" ] && [ -x "venv/bin/python" ]; then
        if venv/bin/python -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
            echo -e "${GREEN}✓${NC} Reusing existing venv ($(venv/bin/python --version 2>/dev/null))"
        else
            echo -e "${YELLOW}⚠${NC} Existing venv python is too old; recreating"
            rm -rf venv
        fi
    fi

    if [ ! -d "venv" ]; then
        if is_termux; then
            "$PYTHON_PATH" -m venv venv
        else
            $UV_CMD venv venv --python "$PYTHON_VERSION"
        fi
        echo -e "${GREEN}✓${NC} venv created"
    fi

    # Convenience for tooling that prefers .venv
    if [ ! -e ".venv" ]; then
        ln -s venv .venv || true
    fi

    export VIRTUAL_ENV="$SCRIPT_DIR/venv"
    SETUP_PYTHON="$SCRIPT_DIR/venv/bin/python"
}

install_python_deps() {
    echo -e "${CYAN}→${NC} Installing Python dependencies..."
    if is_termux; then
        "$SETUP_PYTHON" -m pip install --upgrade pip setuptools wheel
        if [ -f "constraints-termux.txt" ]; then
            "$SETUP_PYTHON" -m pip install -e ".[termux]" -c constraints-termux.txt || "$SETUP_PYTHON" -m pip install -e "." -c constraints-termux.txt
        else
            "$SETUP_PYTHON" -m pip install -e ".[termux]" || "$SETUP_PYTHON" -m pip install -e "."
        fi
    else
        if [ -f "uv.lock" ]; then
            UV_PROJECT_ENVIRONMENT="$SCRIPT_DIR/venv" $UV_CMD sync --all-extras --locked 2>/dev/null || {
                echo -e "${YELLOW}⚠${NC} uv sync failed, falling back to pip install"
                $UV_CMD pip install -e ".[all]" || $UV_CMD pip install -e "."
            }
        else
            $UV_CMD pip install -e ".[all]" || $UV_CMD pip install -e "."
        fi
    fi
    echo -e "${GREEN}✓${NC} Python dependencies ready"
}

install_optional_submodules() {
    echo -e "${CYAN}→${NC} Installing optional submodules..."
    if is_termux; then
        echo -e "${CYAN}→${NC} Skipping tinker-atropos in Termux"
        return
    fi

    if [ -d "tinker-atropos" ] && [ -f "tinker-atropos/pyproject.toml" ]; then
        if [ -n "${UV_CMD:-}" ]; then
            $UV_CMD pip install -e "./tinker-atropos" || echo -e "${YELLOW}⚠${NC} tinker-atropos install failed"
        else
            "$SETUP_PYTHON" -m pip install -e "./tinker-atropos" || echo -e "${YELLOW}⚠${NC} tinker-atropos install failed"
        fi
    else
        echo -e "${YELLOW}⚠${NC} tinker-atropos not found (submodule?)"
    fi
}

install_sqlite_vec() {
    if is_termux; then
        echo -e "${CYAN}→${NC} Skipping sqlite-vec in Termux"
        return
    fi

    echo -e "${CYAN}→${NC} Verifying sqlite-vec..."

    if "$SETUP_PYTHON" -c "import sqlite_vec" >/dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} sqlite-vec Python package available"
        return
    fi

    echo -e "${CYAN}→${NC} Installing sqlite-vec Python package..."
    if [ -n "${UV_CMD:-}" ] && ! is_termux; then
        $UV_CMD pip install sqlite-vec || "$SETUP_PYTHON" -m pip install sqlite-vec
    else
        "$SETUP_PYTHON" -m pip install sqlite-vec
    fi

    if "$SETUP_PYTHON" -c "import sqlite_vec" >/dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} sqlite-vec installed"
    else
        echo -e "${YELLOW}⚠${NC} sqlite-vec not importable yet. Check build toolchain."
    fi
}

install_zeus_rag_memory_stack() {
    echo -e "${CYAN}→${NC} Installing Zeus RAG/memory stack dependencies..."

    local deps=()

    if is_termux; then
        echo -e "${CYAN}→${NC} Skipping sqlite-vec in Termux"
    else
        deps+=("sqlite-vec")
    fi

    deps+=(
        "haystack-ai"
        "llama-index"
        "dspy"
        "hindsight-client>=0.4.22"
    )

    local dep
    for dep in "${deps[@]}"; do
        echo -e "${CYAN}→${NC} Installing $dep ..."
        if [ -n "${UV_CMD:-}" ] && ! is_termux; then
            $UV_CMD pip install "$dep" || "$SETUP_PYTHON" -m pip install "$dep" || echo -e "${YELLOW}⚠${NC} Failed to install $dep"
        else
            "$SETUP_PYTHON" -m pip install "$dep" || echo -e "${YELLOW}⚠${NC} Failed to install $dep"
        fi
    done
}

install_node_deps() {
    if [ "$SKIP_NODE" -eq 1 ]; then
        echo -e "${CYAN}→${NC} Skipping Node dependency setup (--skip-node)"
        return
    fi

    if ! command -v npm >/dev/null 2>&1; then
        echo -e "${YELLOW}⚠${NC} npm not found; skipping website/ui-tui install"
        return
    fi

    echo -e "${CYAN}→${NC} Installing Node dependencies (root)..."
    if [ -f "package.json" ]; then
        npm install || echo -e "${YELLOW}⚠${NC} root npm install failed"
    fi

    if [ -d "ui-tui" ] && [ -f "ui-tui/package.json" ]; then
        echo -e "${CYAN}→${NC} Installing Node dependencies (ui-tui)..."
        (cd ui-tui && npm install) || echo -e "${YELLOW}⚠${NC} ui-tui npm install failed"
    fi

    if [ -d "website" ] && [ -f "website/package.json" ]; then
        echo -e "${CYAN}→${NC} Installing Node dependencies (website)..."
        (cd website && npm install) || echo -e "${YELLOW}⚠${NC} website npm install failed"
    fi
}

setup_env_file() {
    if [ ! -f ".env" ] && [ -f ".env.example" ]; then
        cp .env.example .env
        echo -e "${GREEN}✓${NC} Created .env from template"
    else
        echo -e "${GREEN}✓${NC} .env already present"
    fi
}

setup_command_links() {
    echo -e "${CYAN}→${NC} Setting up command links..."
    local cmd_dir
    local shell_config
    cmd_dir="$(get_command_link_dir)"
    mkdir -p "$cmd_dir"

    local hermes_bin="$SCRIPT_DIR/venv/bin/hermes"
    ln -sf "$hermes_bin" "$cmd_dir/hermes"
    ln -sf "$hermes_bin" "$cmd_dir/zeus"
    echo -e "${GREEN}✓${NC} Linked commands: hermes, zeus"

    if is_termux; then
        export PATH="$cmd_dir:$PATH"
        return
    fi

    shell_config="$(get_shell_config)"
    if [ -n "$shell_config" ]; then
        touch "$shell_config" 2>/dev/null || true
        if ! grep -q 'HOME/.local/bin' "$shell_config" 2>/dev/null; then
            {
                echo ""
                echo "# Zeus Agent — ensure ~/.local/bin is on PATH"
                echo 'export PATH="$HOME/.local/bin:$PATH"'
            } >> "$shell_config"
            echo -e "${GREEN}✓${NC} PATH update written to $shell_config"
        fi
    fi
}

sync_skills() {
    local skills_dir="${HERMES_HOME:-$HOME/.zeus}/skills"
    mkdir -p "$skills_dir"

    echo -e "${CYAN}→${NC} Syncing bundled skills..."
    if "$SETUP_PYTHON" "$SCRIPT_DIR/tools/skills_sync.py" >/dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} Skills synced"
    elif [ -d "$SCRIPT_DIR/skills" ]; then
        cp -rn "$SCRIPT_DIR/skills/"* "$skills_dir/" 2>/dev/null || true
        echo -e "${GREEN}✓${NC} Skills copied"
    fi
}

run_smoke_checks() {
    if [ "$SKIP_DOCTOR" -eq 1 ]; then
        echo -e "${CYAN}→${NC} Skipping doctor smoke checks (--skip-doctor)"
        return
    fi

    if is_termux; then
        echo -e "${CYAN}→${NC} Skipping sqlite-vec smoke check in Termux"
    else
        echo -e "${CYAN}→${NC} Running sqlite-vec smoke check..."
        "$SETUP_PYTHON" - <<'PY'
import sqlite3
import sys

try:
    import sqlite_vec
except Exception as exc:
    print(f"sqlite-vec import failed: {exc}")
    raise SystemExit(1)

conn = sqlite3.connect(":memory:")
conn.enable_load_extension(True)
sqlite_vec.load(conn)
print("sqlite-vec loaded into sqlite3 successfully")
PY
        echo -e "${GREEN}✓${NC} sqlite-vec runtime smoke check passed"
    fi

    echo -e "${CYAN}→${NC} Running import smoke check for RAG/memory stack..."
    "$SETUP_PYTHON" - <<'PY'
mods = {
    "haystack": "Haystack",
    "llama_index": "LlamaIndex",
    "dspy": "DSPy",
    "hindsight_client": "Hindsight client",
}
failed = []
for mod, label in mods.items():
    try:
        __import__(mod)
    except Exception as exc:
        failed.append(f"{label} ({mod}): {exc}")

if failed:
    print("Optional stack imports with issues:")
    for item in failed:
        print(f" - {item}")
else:
    print("RAG/memory stack imports OK")
PY

    echo -e "${CYAN}→${NC} Running doctor smoke check..."
    if "$SETUP_PYTHON" -m hermes_cli.main doctor; then
        echo -e "${GREEN}✓${NC} doctor completed"
    else
        echo -e "${YELLOW}⚠${NC} doctor reported issues (review output above)"
    fi
}

run_setup_wizard() {
    if [ "$SKIP_WIZARD" -eq 1 ]; then
        echo -e "${CYAN}→${NC} Skipping setup wizard (--skip-wizard)"
        return
    fi

    local mode=()
    if [ "$QUICK_WIZARD" -eq 1 ]; then
        mode=(--quick)
    fi

    if [ ! -t 0 ] && [ ! -e /dev/tty ]; then
        echo -e "${YELLOW}⚠${NC} No interactive TTY; skipping wizard"
        return
    fi

    if prompt_yes_no_default_yes "Run setup wizard now?"; then
        "$SETUP_PYTHON" -m hermes_cli.main setup "${mode[@]}"
    fi
}

print_summary() {
    local shell_config
    shell_config="$(get_shell_config)"

    echo ""
    echo -e "${GREEN}✓ Zeus setup complete${NC}"
    echo ""
    echo "Next steps:"
    if ! is_termux && [ -n "$shell_config" ]; then
        echo "  1. Reload shell: source $shell_config"
        echo "  2. Configure: zeus setup"
        echo "  3. Diagnose: zeus doctor"
        echo "  4. Start: zeus"
    else
        echo "  1. Configure: zeus setup"
        echo "  2. Diagnose: zeus doctor"
        echo "  3. Start: zeus"
    fi
    echo ""
    echo "Compatibility: 'hermes' command remains available during transition."
}

main() {
    echo ""
    echo -e "${CYAN}⚡ Zeus Agent Setup${NC}"
    echo ""

    ensure_uv
    ensure_python
    setup_venv
    install_python_deps
    install_optional_submodules
    install_sqlite_vec
    install_zeus_rag_memory_stack
    install_node_deps
    setup_env_file
    setup_command_links
    sync_skills
    run_smoke_checks
    run_setup_wizard
    print_summary
}

main

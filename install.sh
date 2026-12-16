#!/bin/sh
# Run as the user who will use Lore. Keep the invocation last for piped installs.
set -eu
fail() { echo "Lore: $*" >&2; exit 1; }
install_lore() {
    umask 077
    [ "$(uname -sm)" = "Linux x86_64" ] || fail "Linux x86-64 required."
    [ "$(id -u)" != 0 ] || fail "Run without sudo."
    case "$HOME" in /*) ;; *) fail "Set an absolute HOME." ;; esac
    tag=v2.3.0
    action=install
    backend=--v2
    case "${1-}" in
        --v1) backend= ;;
        --update) action=update; tag=$2; backend= ;;
        '') ;;
        *) fail "Usage: sh install.sh [--v1]" ;;
    esac
    printf '%s\n' "$tag" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$' || fail "Invalid release."
    for tool in git curl tar sha256sum; do
        command -v "$tool" >/dev/null || fail "Install $tool first."
    done
    # Hooks and shell integrations can point Git and uv at an unrelated project.
    unset GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_CONFIG GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT \
        GIT_OBJECT_DIRECTORY GIT_DIR GIT_WORK_TREE GIT_IMPLICIT_WORK_TREE GIT_GRAFT_FILE \
        GIT_INDEX_FILE GIT_NO_REPLACE_OBJECTS GIT_REPLACE_REF_BASE GIT_PREFIX \
        GIT_SHALLOW_FILE GIT_COMMON_DIR GIT_NAMESPACE GIT_TEMPLATE_DIR \
        UV_PROJECT UV_PROJECT_ENVIRONMENT UV_WORKING_DIRECTORY UV_CONFIG_FILE VIRTUAL_ENV
    export UV_NO_CONFIG=1
    for dir in "$HOME/.local" "$HOME/.local/bin" "$HOME/.local/opt" "$HOME/.local/opt/lore"; do
        [ ! -L "$dir" ] || fail "Refusing symlinked directory $dir."
    done
    prefix="$HOME/.local/opt/lore"
    link="$HOME/.local/bin/lore"
    if [ "$action" = install ] && [ -L "$prefix/current" ]; then
        [ -f "$prefix/current/install.sh" ] || fail "Older installation detected. Use the managed update command in the guide."
    fi
    if [ -L "$link" ] || [ -e "$link" ]; then
        [ "$(readlink "$link")" = "$prefix/current/lore" ] || fail "$link already exists."
    fi
    tmp=$(mktemp -d /tmp/lore-install.XXXXXXXX)
    trap 'rm -rf -- "$tmp"' EXIT
    trap 'exit 1' HUP INT TERM
    cd "$tmp"
    if ! command -v uv >/dev/null || [ "$(uv --version | cut -d' ' -f2)" != 0.10.9 ]; then
        curl -qfsSL --proto '=https' --proto-redir '=https' \
            https://github.com/astral-sh/uv/releases/download/0.10.9/uv-x86_64-unknown-linux-gnu.tar.gz -o uv.tar.gz
        echo '20d79708222611fa540b5c9ed84f352bcd3937740e51aacc0f8b15b271c57594  uv.tar.gz' | sha256sum -c -
        tar -xzf uv.tar.gz uv-x86_64-unknown-linux-gnu/uv
        export PATH="$tmp/uv-x86_64-unknown-linux-gnu:$PATH"
    fi
    echo "Preparing Lore $tag..."
    git init -q source
    git -C source fetch --quiet --depth=1 https://github.com/paulohrodrigues/Lore.git "refs/tags/$tag"
    git -C source checkout -q --detach FETCH_HEAD
    cd source
    uv python install --no-bin 3.12
    python=$(uv python find --managed-python --no-project 3.12)
    "$python" -I scripts/manage.py "$action" --prefix "$prefix" $backend || fail "Check the build log. For v2 use a C++ compiler and CMake, or try --v1 for a new installation."
    mkdir -p "$HOME/.local/bin"
    if [ ! -L "$link" ]; then ln -sT "$prefix/current/lore" "$link"; fi
    [ "$(readlink "$link")" = "$prefix/current/lore" ] || fail "Launcher changed."
    "$link" --version
    if [ "$(command -v lore || true)" != "$link" ]; then
        echo 'To use Lore, add this line to your shell profile and run it now:'
        echo 'export PATH="$HOME/.local/bin:$PATH"'
    fi
    echo "Run lore setup to configure models and Codex."
}
install_lore "$@"

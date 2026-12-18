#!/usr/bin/env bash
set -e
ROOT="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
SETUP_TERMINAL=0
PYTHON_PROBE='import sys, tkinter, venv, ensurepip; assert sys.version_info[:2] == (3, 12); ensurepip.version()'

python_ready() {
    command -v python3.12 >/dev/null 2>&1 &&
        python3.12 -c "$PYTHON_PROBE" >/dev/null 2>&1
}

fail() {
    printf '%s\n' "$1" "See START HERE.txt for manual setup." >&2
    if [[ "$SETUP_TERMINAL" == 1 && -t 0 ]]; then
        read -r -p "Press Enter to close." _ || true
    elif [[ ! -t 0 ]] && command -v zenity >/dev/null 2>&1; then
        zenity --error --text="$1"$'\n'"See START HERE.txt." 2>/dev/null || true
    fi
    return 1
}

open_setup_terminal() {
    # A desktop file manager may launch the script without a terminal.
    # Open a terminal only for setup, where consent and sudo can be entered.
    local launcher="$ROOT/Djinn Bin.sh"
    if command -v gnome-terminal >/dev/null 2>&1; then
        gnome-terminal -- bash "$launcher" --setup-terminal "$@" && return 0
    fi
    if command -v konsole >/dev/null 2>&1; then
        konsole -e bash "$launcher" --setup-terminal "$@" && return 0
    fi
    if command -v xfce4-terminal >/dev/null 2>&1; then
        xfce4-terminal --execute bash "$launcher" --setup-terminal "$@" && return 0
    fi
    if command -v xterm >/dev/null 2>&1; then
        xterm -e bash "$launcher" --setup-terminal "$@" && return 0
    fi
    if command -v x-terminal-emulator >/dev/null 2>&1; then
        x-terminal-emulator -e bash "$launcher" --setup-terminal "$@" && return 0
    fi
    return 1
}

select_packages() {
    # Only use configured repositories. Never install a PPA or switch system Python.
    local ID="" VERSION_ID="" UBUNTU_CODENAME="" VERSION_CODENAME=""
    [[ -r /etc/os-release ]] || return 1
    # shellcheck disable=SC1091
    . /etc/os-release
    command -v apt-get >/dev/null 2>&1 || return 1
    if [[ "$ID" == ubuntu && "$VERSION_ID" == 24.04 ]] ||
       [[ "$UBUNTU_CODENAME" == noble ]]; then
        PACKAGES=(python3.12 python3-tk python3.12-venv)
        return 0
    fi
    # Other apt-based systems can work if all versioned packages exist.
    if command -v apt-cache >/dev/null 2>&1 &&
       apt-cache show python3.12 >/dev/null 2>&1 &&
       apt-cache show python3.12-venv >/dev/null 2>&1 &&
       apt-cache show python3.12-tk >/dev/null 2>&1; then
        PACKAGES=(python3.12 python3.12-tk python3.12-venv)
        return 0
    fi
    return 1
}

install_system_python() {
    local answer
    local -a elevate=()
    if ! select_packages; then
        fail "Automatic Python setup is not available for this Linux distribution."
        return 1
    fi
    if [[ "$(id -u)" != 0 ]]; then
        if ! command -v sudo >/dev/null 2>&1; then
            fail "Administrator permission (sudo) is needed to install system packages."
            return 1
        fi
        elevate=(sudo)
    fi
    printf 'Djinn Bin needs Python 3.12, Tkinter and venv (which provides pip).\n'
    printf 'Install using the system package manager: %s\n' "${PACKAGES[*]}"
    printf 'Internet access and administrator permission may be required.\n'
    if ! read -r -p "Install the required packages now? [y/N] " answer; then
        answer=""
    fi
    case "$answer" in
        y|Y|yes|YES|Yes) ;;
        *) fail "Setup cancelled. No system packages were installed by Djinn Bin."; return 1 ;;
    esac
    if ! "${elevate[@]}" apt-get update ||
       ! "${elevate[@]}" apt-get install -y --no-remove "${PACKAGES[@]}"; then
        fail "System package installation failed or was cancelled."
        return 1
    fi
    hash -r
    if ! python_ready; then
        fail "Python 3.12 or a required module is still missing. Check your Python installation."
        return 1
    fi
}

main() {
    cd -- "$ROOT"
    if [[ "${1:-}" == --setup-terminal ]]; then
        SETUP_TERMINAL=1
        shift
    fi
    if ! python_ready; then
        if [[ ! -t 0 ]]; then
            if [[ "$SETUP_TERMINAL" == 0 ]] &&
               [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] &&
               open_setup_terminal "$@"; then
                return 0
            fi
            fail 'Please open a terminal in Djinn Bin and run: bash "Djinn Bin.sh"'
            return 1
        fi
        install_system_python || return 1
    fi
    exec python3.12 "$ROOT/Files/AIO/System/bootstrap.py" "$@"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi

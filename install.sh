#!/usr/bin/env bash
set -euo pipefail

# Simple installer for md2p into ~/.local/bin (or $XDG_BIN_HOME)

DEST_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_FILE="$SCRIPT_DIR/md2p.py"

usage() {
  cat <<EOF
Usage: $0 [--dest DIR] [--uninstall]

Installs md2p to the local user binary directory (default: ~/.local/bin).
Options:
  --dest DIR   Install destination directory (overrides XDG_BIN_HOME)
  --uninstall  Remove the installed md2p binary (add --dest DIR for a custom install)
  -h, --help   Show this help
EOF
}

UNINSTALL=0
CUSTOM_DEST=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --uninstall)
      UNINSTALL=1
      shift
      ;;
    --dest)
      if [[ -z ${2:-} ]]; then
        echo "--dest requires an argument" >&2
        exit 2
      fi
      DEST_DIR="$2"
      CUSTOM_DEST=1
      shift 2
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ $UNINSTALL -eq 1 ]]; then
  if [[ ! -e "$DEST_DIR/md2p" ]]; then
    echo "md2p not found in $DEST_DIR (use --dest DIR if installed elsewhere)" >&2
    exit 1
  fi
  rm -f "$DEST_DIR/md2p"
  echo "md2p removed from $DEST_DIR"
  exit 0
fi

if [[ ! -f "$SRC_FILE" ]]; then
  echo "Could not find md2p.py in $SCRIPT_DIR" >&2
  exit 1
fi

mkdir -p "$DEST_DIR"
install_path="$DEST_DIR/md2p"
cp "$SRC_FILE" "$install_path"
chmod +x "$install_path"

if [[ $CUSTOM_DEST -eq 1 ]]; then
  uninstall_cmd="$0 --uninstall --dest \"$DEST_DIR\""
else
  uninstall_cmd="$0 --uninstall"
fi

cat <<EOF
Installed md2p to: $install_path

Make sure '$DEST_DIR' is in your PATH, for example add this to your shell profile:

  export PATH="$DEST_DIR:\$PATH"

You can uninstall with:

  $uninstall_cmd

EOF

exit 0

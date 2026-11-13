#!/bin/bash
# ==============================================================================
# XORAZMIY AI ROBOT - AUTOSTART SETUP ENTRYPOINT
# ==============================================================================
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
bash "$DIR/scripts/setup_autostart.sh" "$@"


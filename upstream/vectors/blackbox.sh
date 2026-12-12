#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Run one command as a black box. Usage:
#
#   blackbox.sh LOGDIR COMMAND [ARGUMENT ...]
#
# LOGDIR must not exist; it is created and receives stdout.txt, stderr.txt and status.txt. The command runs with
# PYTHONWARNINGS=ignore. This script prints one line, "status N", and a second line only when the last non-empty
# line of standard error is a Python exception line ("SomethingError: ...") or an argparse error line
# ("prog: error: ..."). It never prints anything else from standard error, so no traceback or warning reaches the
# terminal. Read stdout.txt freely; do not read stderr.txt (it can hold source lines of the command).
set -u
if [ "$#" -lt 2 ]; then
    echo "usage: blackbox.sh LOGDIR COMMAND [ARGUMENT ...]" >&2
    exit 2
fi
logdir=$1
shift
if [ -e "$logdir" ]; then
    echo "blackbox.sh: $logdir exists" >&2
    exit 2
fi
mkdir -p "$logdir" || exit 2
PYTHONWARNINGS=ignore "$@" >"$logdir/stdout.txt" 2>"$logdir/stderr.txt"
status=$?
echo "$status" >"$logdir/status.txt"
echo "status $status"
last=$(grep -v '^[[:space:]]*$' "$logdir/stderr.txt" | tail -n 1)
if printf '%s\n' "$last" | grep -Eq '^[A-Za-z_][A-Za-z0-9_.]*(Error|Exception|Exit|Interrupt)(: .*)?$'; then
    printf '%s\n' "$last" | cut -c1-300
elif printf '%s\n' "$last" | grep -Eq '^[A-Za-z0-9_.-]+: error: '; then
    printf '%s\n' "$last" | cut -c1-300
fi
exit 0

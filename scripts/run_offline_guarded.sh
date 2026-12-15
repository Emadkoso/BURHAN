#!/usr/bin/env bash
# Run a command with outbound networking disabled and syscall attempts audited.
# Requires Linux, sudo, unshare, and strace. Missing prerequisites fail closed.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "usage: $0 COMMAND [ARG ...]" >&2
  exit 64
fi
for tool in sudo unshare strace; do
  command -v "$tool" >/dev/null 2>&1 || {
    echo "required offline-audit tool missing: $tool" >&2
    exit 69
  }
done

trace_file="$(mktemp)"
cleanup() { rm -f "$trace_file"; }
trap cleanup EXIT

set +e
sudo unshare --net -- strace -f -qq -e trace=network -o "$trace_file" "$@"
command_status=$?
set -e

# AF_INET/AF_INET6 socket creation and all connect/send/receive/bind/listen/accept
# calls are treated as attempts, even if the network namespace makes them fail.
if grep -E 'socket\(AF_INET6?|connect\(|connect6\(|sendto\(|sendmsg\(|recvfrom\(|recvmsg\(|bind\(|listen\(|accept\(|accept4\(' "$trace_file" >/dev/null; then
  echo "offline audit failed: network syscall attempt detected" >&2
  grep -E 'socket\(AF_INET6?|connect\(|connect6\(|sendto\(|sendmsg\(|recvfrom\(|recvmsg\(|bind\(|listen\(|accept\(|accept4\(' "$trace_file" >&2 || true
  exit 97
fi

if [[ $command_status -ne 0 ]]; then
  echo "offline command failed with status $command_status" >&2
  exit "$command_status"
fi

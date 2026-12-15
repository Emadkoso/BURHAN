#!/usr/bin/env bash
# Offline execution: loopback DOWN, no TCP listeners, Internet-socket syscall audit.
set -euo pipefail
[[ $# -gt 0 ]] || { echo "usage: $0 COMMAND [ARG ...]" >&2; exit 64; }
for tool in sudo unshare strace ip ss; do
  command -v "$tool" >/dev/null 2>&1 || { echo "required tool missing: $tool" >&2; exit 69; }
done
trace_file="$(mktemp)"; probe_file="$(mktemp)"
trap 'rm -f "$trace_file" "$probe_file"' EXIT
set +e
sudo --preserve-env=PATH unshare --net -- strace -f -qq -e trace=network,openat,execve,execveat \
  python -c 'import ctypes; libc=ctypes.CDLL(None); fd=libc.socket(2, 1, 0); libc.close(fd) if fd >= 0 else None' 2>"$probe_file"
probe_status=$?
set -e
grep -E 'socket\(AF_INET6?' "$probe_file" >/dev/null || { echo "strace ctypes self-test failed" >&2; cat "$probe_file" >&2; exit 98; }
echo "strace ctypes self-test passed (status=$probe_status)"
set +e
sudo --preserve-env=PATH unshare --net -- bash -c '
  set -euo pipefail
  ip link set lo down
  if ip -brief link show lo | grep -q "UP"; then echo "loopback still UP" >&2; exit 96; fi
  listeners="$(ss -H -ltnp)"
  if [[ -n "$listeners" ]]; then echo "localhost TCP listener(s) found:" >&2; printf "%s\\n" "$listeners" >&2; exit 95; fi
  exec strace -f -qq -e trace=network,openat,execve,execveat "$@"
' offline-guard "$@" 2>"$trace_file"
status=$?
set -e
if grep -E 'socket\(AF_INET6?[,)]|((connect|connect6|sendto|sendmsg|recvfrom|recvmsg|bind|listen|accept|accept4)\(.*sa_family=AF_INET6?[,}])' "$trace_file" >/dev/null; then
  echo "Internet network syscall attempt detected:" >&2
  grep -E 'socket\(AF_INET6?[,)]|((connect|connect6|sendto|sendmsg|recvfrom|recvmsg|bind|listen|accept|accept4)\(.*sa_family=AF_INET6?[,}])' "$trace_file" >&2 || true
  exit 97
fi
model_file_pattern='openat\\(.*"[^"]+\\.(gguf|onnx|safetensors|pth|h5|tflite|pt|bin)"'
# Python .pth files inside site/dist-packages are startup path configuration,
# not model weights. Keep rejecting .pth weights everywhere else.
model_openings="$(grep -Ei "$model_file_pattern" "$trace_file" | grep -Eiv '/(site|dist)-packages/[^"]+\\.pth"' || true)"
if [[ -n "$model_openings" ]]; then
  echo "local model file opened:" >&2
  printf '%s\\n' "$model_openings" >&2
  exit 93
fi
exec_count="$(grep -Ec 'execve(at)?\(' "$trace_file" || true)"
if [[ "$exec_count" -gt 1 ]]; then
  echo "unexpected child process exec detected:" >&2
  grep -E 'execve(at)?\(' "$trace_file" >&2 || true
  exit 92
fi
[[ $status -eq 0 ]] || { echo "offline command failed: $status" >&2; cat "$trace_file" >&2; exit "$status"; }
echo "offline audit passed: lo DOWN; no TCP listeners; zero network syscalls; no model files opened; no child exec"


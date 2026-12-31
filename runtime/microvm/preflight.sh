#!/bin/sh
set -eu
mkdir -p /run/netns
failed=0
check() { label="$1"; shift; if "$@"; then echo "PASS $label"; else echo "FAIL $label"; failed=1; fi; }
check "Linux host" test "$(uname -s)" = Linux
check "KVM device accessible" sh -c 'test -c /dev/kvm && test -r /dev/kvm && test -w /dev/kvm'
check "CPU virtualization exposed" sh -c 'grep -Eqw "(vmx|svm)" /proc/cpuinfo'
check "cgroup v2 mounted" sh -c 'grep -q cgroup2 /proc/mounts'
check "cgroup controllers available" sh -c 'grep -qw cpu /sys/fs/cgroup/cgroup.controllers && grep -qw memory /sys/fs/cgroup/cgroup.controllers && grep -qw pids /sys/fs/cgroup/cgroup.controllers'
check "Firecracker executable" test -x /usr/local/bin/firecracker
check "Jailer executable" test -x /usr/local/bin/jailer
check "iproute2 network namespace tool" sh -c "command -v ip >/dev/null"
check "Guest kernel image present" test -r /var/lib/shanz-microvm/vmlinux
check "Guest rootfs image present" test -r /var/lib/shanz-microvm/guest-rootfs.ext4
check "At least 2 GiB host RAM" sh -c '[ "$(awk "/MemTotal/ {print int(\$2/1024)}" /proc/meminfo)" -ge 2048 ]'
check "Host cgroup memory limit at least 2 GiB" sh -c 'm=$(cat /sys/fs/cgroup/memory.max); [ "$m" = max ] || [ "$m" -ge 2147483648 ]'
check "Host cgroup CPU quota at least 1 CPU" sh -c 'read q p < /sys/fs/cgroup/cpu.max; [ "$q" = max ] || [ "$q" -ge "$p" ]'
check "At least 2 GiB free image/jail disk" sh -c '[ "$(df -Pk /var/lib/shanz-microvm | awk "NR==2 {print int(\$4/1024/1024)}")" -ge 2 ]'
if [ "$failed" -ne 0 ]; then
  echo "Host is NOT ready for Firecracker. Do not substitute privileged Docker or ordinary containers."
  exit 1
fi
echo "Host preflight passed. Run the full microVM acceptance suite before production use."

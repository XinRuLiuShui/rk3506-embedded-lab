#!/usr/bin/env bash
# 记录 SDK 子项目当前的改动，输出到 patches/<时间戳>/
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SDK="$ROOT/sdk/rk3506_linux6.1_sdk_v1.2.0_evb"
OUT="$ROOT/patches/$(date +%Y%m%d-%H%M%S)"

mkdir -p "$OUT"

for repo in kernel-6.1 u-boot buildroot; do
    dir="$SDK/$repo"
    [ -d "$dir/.git" ] || continue

    git -C "$dir" status --short > "$OUT/$repo.status"
    git -C "$dir" diff > "$OUT/$repo.patch"
    git -C "$dir" diff --stat > "$OUT/$repo.diffstat"
    git -C "$dir" log --oneline -5 > "$OUT/$repo.log" 2>/dev/null || true

    echo "== $repo =="
    cat "$OUT/$repo.diffstat"
done

echo
echo "已保存到：$OUT"

#!/bin/sh
# Rebuild the checked-in SBF program with Anza's compiler, C headers and linker script.
set -eu
cd "$(dirname "$0")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

case "$(uname -s)-$(uname -m)" in
    Darwin-x86_64)
        target=osx-x86_64
        sha=fddde09332032e778806ce515050772d6d596a79914e793cf9665ed7da7b8289 ;;
    Darwin-arm64)
        target=osx-aarch64
        sha=4554691a2c92295f439e3e08f1b98b8df04023083792a959db9c02e7d18fa781 ;;
    Linux-x86_64)
        target=linux-x86_64
        sha=ae4e51c3fc2ad6638dfad54f8eed4c6854e36ff81b3ff7015a5eb9ce1a045f06 ;;
    Linux-aarch64)
        target=linux-aarch64
        sha=c0f76c8732a300bc1092ca3c6d68d362d4b0166c0321ede00d27a0e3467569fc ;;
    *) echo "Unsupported architecture" >&2; exit 1 ;;
esac

if [ -z "${PLATFORM_ARCHIVE:-}" ]; then
    PLATFORM_ARCHIVE="$work/platform.tar.bz2"
    curl -fsSL --retry 2 "https://github.com/anza-xyz/platform-tools/releases/download/v1.42.1/platform-tools-$target.tar.bz2" -o "$PLATFORM_ARCHIVE"
fi
echo "$sha  $PLATFORM_ARCHIVE" | shasum -a 256 -c -
tar -xjf "$PLATFORM_ARCHIVE" -C "$work" ./llvm

if [ -z "${AGAVE_ARCHIVE:-}" ]; then
    AGAVE_ARCHIVE="$work/agave.tar.gz"
    curl -fsSL --retry 2 https://codeload.github.com/anza-xyz/agave/tar.gz/refs/tags/v2.2.20 -o "$AGAVE_ARCHIVE"
fi
echo "05509f12fb3005a45b808a595e3806496441429c7e97d4614921e9a907a13a10  $AGAVE_ARCHIVE" | shasum -a 256 -c -
sdk=agave-2.2.20/platform-tools-sdk/sbf/c
tar -xzf "$AGAVE_ARCHIVE" -C "$work" "$sdk/inc" "$sdk/sbf.ld"

"$work/llvm/bin/clang" -target sbf -fPIC -fno-builtin -Wall -Werror -std=c17 -O2 \
    -isystem "$work/$sdk/inc" -c datacentre.c -o "$work/datacentre.o"
"$work/llvm/bin/ld.lld" -z notext -shared --Bdynamic "$work/$sdk/sbf.ld" \
    --entry entrypoint -z max-page-size=4096 --strip-all -o "$work/datacentre.so" "$work/datacentre.o"
shasum -a 256 "$work/datacentre.so"
mv "$work/datacentre.so" datacentre.so

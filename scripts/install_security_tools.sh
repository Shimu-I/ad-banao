#!/usr/bin/env sh
# Download the security scanners that are single binaries (P1-17) into .tools/bin (git-ignored):
#   osv-scanner (Apache-2.0), gitleaks (MIT), Trivy (Apache-2.0), Hadolint (GPL-3.0; run as a separate program, never
#   linked or shipped). Semgrep and pip-audit come from backend/requirements-dev.txt instead.
#
#   sh scripts/install_security_tools.sh        (make security-tools)
#
# Versions and SHA-256 sums are pinned here; a download whose sum differs is deleted and the script fails. The sums come
# from each project's published checksum file, except Hadolint, which publishes none (sums taken from the release
# binaries on 2026-12-17). Linux x86_64 and macOS arm64 only; on Windows use WSL. scripts/verify.py looks in .tools/bin
# before PATH. To update: change a version, download the new checksum file, replace the sums.
set -eu

OSV_VERSION=2.7.1
GITLEAKS_VERSION=8.30.1
TRIVY_VERSION=0.77.0
HADOLINT_VERSION=2.16.1

ROOT=$(cd "$(dirname "$0")/.." && pwd)
BIN="$ROOT/.tools/bin"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$BIN"

case "$(uname -s)-$(uname -m)" in
  Linux-x86_64)
    PLATFORM=linux
    OSV_ASSET=osv-scanner_linux_amd64
    OSV_SUM=fb7dab19a8bd9bbe5c3189f09d4b7ee1820c9553a23bac202648a56efd2f6ee8
    GITLEAKS_ASSET="gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
    GITLEAKS_SUM=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
    TRIVY_ASSET="trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz"
    TRIVY_SUM=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6
    HADOLINT_ASSET=hadolint-linux-x86_64
    HADOLINT_SUM=a61d39d96e6567f80066a978f37374116392ebae7024f1e09130eb1c96402244
    ;;
  Darwin-arm64)
    PLATFORM=macos
    OSV_ASSET=osv-scanner_darwin_arm64
    OSV_SUM=b22c02877a811c8f78956e8643efa554932b7378f590d13f8e97d4e9448a29f3
    GITLEAKS_ASSET="gitleaks_${GITLEAKS_VERSION}_darwin_arm64.tar.gz"
    GITLEAKS_SUM=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5
    TRIVY_ASSET="trivy_${TRIVY_VERSION}_macOS-ARM64.tar.gz"
    TRIVY_SUM=83a0ed9b360e31c07b9bdfed3dadea01136f83fbe3b7f6f57112b2aa033783c5
    HADOLINT_ASSET=hadolint-macos-arm64
    HADOLINT_SUM=9c04539bd0eb6306b07bb42431013ddc2099f3d3e2363449df11709008d61712
    ;;
  *)
    echo "No pinned scanner builds for $(uname -s) $(uname -m); use Linux x86_64, macOS arm64 or WSL." >&2
    exit 1
    ;;
esac

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# fetch <url> <file> <sha256>: download, then refuse the file unless its sum matches.
fetch() {
  curl -fsSL --retry 3 -o "$2" "$1"
  actual=$(sha256 "$2")
  if [ "$actual" != "$3" ]; then
    rm -f "$2"
    echo "SHA-256 mismatch for $1: expected $3, got $actual" >&2
    exit 1
  fi
}

GH=https://github.com
fetch "$GH/google/osv-scanner/releases/download/v$OSV_VERSION/$OSV_ASSET" "$WORK/osv-scanner" "$OSV_SUM"
install -m 0755 "$WORK/osv-scanner" "$BIN/osv-scanner"

fetch "$GH/gitleaks/gitleaks/releases/download/v$GITLEAKS_VERSION/$GITLEAKS_ASSET" "$WORK/gitleaks.tar.gz" "$GITLEAKS_SUM"
tar -xzf "$WORK/gitleaks.tar.gz" -C "$WORK" gitleaks
install -m 0755 "$WORK/gitleaks" "$BIN/gitleaks"

fetch "$GH/aquasecurity/trivy/releases/download/v$TRIVY_VERSION/$TRIVY_ASSET" "$WORK/trivy.tar.gz" "$TRIVY_SUM"
tar -xzf "$WORK/trivy.tar.gz" -C "$WORK" trivy
install -m 0755 "$WORK/trivy" "$BIN/trivy"

fetch "$GH/hadolint/hadolint/releases/download/v$HADOLINT_VERSION/$HADOLINT_ASSET" "$WORK/hadolint" "$HADOLINT_SUM"
install -m 0755 "$WORK/hadolint" "$BIN/hadolint"

echo "Installed in .tools/bin ($PLATFORM): osv-scanner $OSV_VERSION, gitleaks $GITLEAKS_VERSION, trivy $TRIVY_VERSION," \
  "hadolint $HADOLINT_VERSION"

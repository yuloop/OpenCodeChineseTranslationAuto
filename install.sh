#!/usr/bin/env bash
set -euo pipefail

REPO="${OPENCODE_I18N_REPO:-yuloop/OpenCodeChineseTranslationAuto}"
[[ "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || {
  echo "OPENCODE_I18N_REPO must use owner/repository format." >&2
  exit 1
}
VERSION=""
PREVIEW=""
REQUESTED_VERSION=""

while (($#)); do
  case "$1" in
    --version) VERSION="${2:?--version requires a value}"; shift 2 ;;
    --version=*) VERSION="${1#*=}"; shift ;;
    --preview) PREVIEW=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -n "$VERSION" ]]; then
  REQUESTED_VERSION="$VERSION"
fi

case "$(uname -s):$(uname -m)" in
  Linux:x86_64|Linux:amd64) ;;
  *) echo "Current automatic releases support Linux x64 only." >&2; exit 1 ;;
esac

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required to read GitHub Release metadata." >&2
  exit 1
fi

if [[ -n "$VERSION" ]]; then
  if [[ -n "$PREVIEW" ]]; then
    [[ "$VERSION" == "v2-cn-nightly" ]] || { echo "Preview tag must be v2-cn-nightly." >&2; exit 1; }
  else
    [[ "$VERSION" =~ ^v2-cn-2\.[0-9]+\.[0-9]+$ ]] || { echo "Stable tag must be v2-cn-2.x.y." >&2; exit 1; }
  fi
  API_URL="https://api.github.com/repos/$REPO/releases/tags/$VERSION"
elif [[ -n "$PREVIEW" ]]; then
  API_URL="https://api.github.com/repos/$REPO/releases/tags/v2-cn-nightly"
else
  API_URL="https://api.github.com/repos/$REPO/releases/latest"
fi

TMP_DIR="$(mktemp -d)"
STAGED=""
cleanup() {
  [[ -z "$STAGED" ]] || rm -f -- "$STAGED"
  rm -rf -- "$TMP_DIR"
}
trap cleanup EXIT

download() {
  local url="$1" output="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 -H 'User-Agent: opencode-i18n-installer' --output "$output" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget --header='User-Agent: opencode-i18n-installer' -O "$output" "$url"
  else
    echo "curl or wget is required." >&2
    exit 1
  fi
}

api_download() {
  local url="$1" output="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fL --retry 3 -H 'Accept: application/vnd.github+json' -H 'User-Agent: opencode-i18n-installer' --output "$output" "$url"
  elif command -v wget >/dev/null 2>&1; then
    wget --header='Accept: application/vnd.github+json' --header='User-Agent: opencode-i18n-installer' -O "$output" "$url"
  else
    echo "curl or wget is required." >&2
    exit 1
  fi
}

api_download "$API_URL" "$TMP_DIR/release.json"
VERSION="$(jq -er '.tag_name | select(type == "string")' "$TMP_DIR/release.json")"
if [[ -n "$REQUESTED_VERSION" && "$VERSION" != "$REQUESTED_VERSION" ]]; then
  echo "Requested $REQUESTED_VERSION but GitHub returned $VERSION." >&2
  exit 1
fi
if [[ -n "$PREVIEW" ]]; then
  [[ "$VERSION" == "v2-cn-nightly" ]] && jq -e '.prerelease == true and .draft == false and (.body | contains("linux serve 冒烟通过"))' "$TMP_DIR/release.json" >/dev/null || {
    echo "Expected the published v2-cn-nightly prerelease." >&2; exit 1;
  }
  INSTALL_DIR="$HOME/.opencode-i18n-preview"
else
  [[ "$VERSION" =~ ^v2-cn-2\.[0-9]+\.[0-9]+$ ]] && jq -e '.prerelease == false and .draft == false and (.body | contains("linux serve 冒烟通过"))' "$TMP_DIR/release.json" >/dev/null || {
    echo "Expected a published V2 stable release (v2-cn-2.x.y)." >&2; exit 1;
  }
  INSTALL_DIR="$HOME/.opencode-i18n"
fi

ASSET="$(jq -er '[.assets[] | .name | select(type == "string" and test("^opencode-v2-[A-Za-z0-9._-]+-linux-x64$"))] | if length == 1 then .[0] else error("expected exactly one Linux x64 V2 asset") end' "$TMP_DIR/release.json")"
BIN_DIR="$INSTALL_DIR/bin"
TARGET="$BIN_DIR/opencode"
BASE_URL="https://github.com/$REPO/releases/download/$VERSION"

echo "Downloading $REPO $VERSION ($ASSET)..."
download "$BASE_URL/$ASSET" "$TMP_DIR/$ASSET"
download "$BASE_URL/SHA256SUMS" "$TMP_DIR/SHA256SUMS"

EXPECTED="$(awk -v name="$ASSET" '$2 == name || $2 == "*" name { if (NF != 2) exit 1; print $1; count++ } END { if (count != 1) exit 1 }' "$TMP_DIR/SHA256SUMS")" || {
  echo "SHA256SUMS must contain exactly one valid checksum for $ASSET." >&2
  exit 1
}
if [[ ! "$EXPECTED" =~ ^[0-9a-fA-F]{64}$ ]]; then
  echo "SHA256SUMS must contain exactly one valid checksum for $ASSET." >&2
  exit 1
fi
if command -v sha256sum >/dev/null 2>&1; then
  ACTUAL="$(sha256sum "$TMP_DIR/$ASSET" | awk '{print $1}')"
elif command -v shasum >/dev/null 2>&1; then
  ACTUAL="$(shasum -a 256 "$TMP_DIR/$ASSET" | awk '{print $1}')"
else
  echo "sha256sum or shasum is required." >&2
  exit 1
fi
[[ "${ACTUAL,,}" == "${EXPECTED,,}" ]] || { echo "SHA-256 verification failed." >&2; exit 1; }

mkdir -p "$BIN_DIR"
STAGED="$(mktemp "$BIN_DIR/.opencode-install.XXXXXXXX")"
install -m 0755 "$TMP_DIR/$ASSET" "$STAGED"
if [[ -e "$TARGET" ]]; then
  rm -f -- "$TARGET.old"
  cp -p -- "$TARGET" "$TARGET.old"
fi
mv -f -- "$STAGED" "$TARGET"
STAGED=""

if [[ -n "$PREVIEW" ]]; then
  MARK="# OpenCode Chinese Preview"
  PATH_LINE='export PATH="$HOME/.opencode-i18n-preview/bin:$PATH"'
else
  MARK="# OpenCode Chinese CLI"
  PATH_LINE='export PATH="$HOME/.opencode-i18n/bin:$PATH"'
fi
case "$(basename "${SHELL:-bash}")" in
  zsh) RC_FILES=("$HOME/.zshrc" "$HOME/.zprofile") ;;
  bash) RC_FILES=("$HOME/.bashrc" "$HOME/.profile" "$HOME/.bash_profile") ;;
  *) RC_FILES=("$HOME/.profile") ;;
esac
for RC_FILE in "${RC_FILES[@]}"; do
  if ! grep -Fqx "$PATH_LINE" "$RC_FILE" 2>/dev/null; then
    printf '\n%s\n%s\n' "$MARK" "$PATH_LINE" >>"$RC_FILE"
  fi
done

echo "Installed: $TARGET"
echo "Restart the terminal, then run: opencode"
echo "Stable and preview use separate directories; PATH order determines which opencode runs."
echo "To run this installation directly: $TARGET"

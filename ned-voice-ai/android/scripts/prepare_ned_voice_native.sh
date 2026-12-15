#!/usr/bin/env bash
set -euo pipefail

# Fetch the pinned ARM64 ONNX Runtime binary and matching headers.
ANDROID_PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="1.20.0"
AAR_SHA256="07a8f71ef890afed8c6087a56220e6d558a492804276ee2dd7cb7f6262242027"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$ANDROID_PROJECT_ROOT/app/src/main/jniLibs/arm64-v8a"
mkdir -p "$ANDROID_PROJECT_ROOT/app/src/main/third_party"

AAR_PATH="com/microsoft/onnxruntime/onnxruntime-android/$VERSION/onnxruntime-android-$VERSION.aar"
AAR_URLS=(
  "https://repo.maven.apache.org/maven2/$AAR_PATH"
  "https://maven-central.storage-download.googleapis.com/maven2/$AAR_PATH"
  "https://repo1.maven.org/maven2/$AAR_PATH"
)
DOWNLOADED=0
for AAR_URL in "${AAR_URLS[@]}"; do
  if curl --fail --location --retry 2 --retry-all-errors --retry-delay 2 "$AAR_URL" -o "$TMP/ort.aar"; then
    DOWNLOADED=1
    break
  fi
  rm -f "$TMP/ort.aar"
done
if [ "$DOWNLOADED" -ne 1 ]; then
  echo "Unable to download pinned ONNX Runtime AAR from configured Maven mirrors." >&2
  exit 1
fi

echo "$AAR_SHA256  $TMP/ort.aar" | sha256sum --check --status
unzip -p "$TMP/ort.aar" jni/arm64-v8a/libonnxruntime.so \
  > "$ANDROID_PROJECT_ROOT/app/src/main/jniLibs/arm64-v8a/libonnxruntime.so"
unzip -q "$TMP/ort.aar" 'headers/*' -d "$TMP"
HEADER_DIR="$ANDROID_PROJECT_ROOT/app/src/main/third_party/onnxruntime/include/onnxruntime/core/session"
rm -rf "$ANDROID_PROJECT_ROOT/app/src/main/third_party/onnxruntime"
mkdir -p "$HEADER_DIR"
while IFS= read -r header; do cp "$header" "$HEADER_DIR/"; done < <(find "$TMP/headers" -type f -name "*.h")
echo "Pinned ONNX Runtime $VERSION ARM64 library and headers prepared."

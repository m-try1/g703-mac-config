#!/bin/bash
# 下载并构建依赖到 .deps/（不进 git）；删掉 .deps/ 后重跑即可重装
set -euo pipefail
cd "$(dirname "$0")"
SOLAAR=e7304c4c451cc9bb4f206a914844525e67856a28   # Solaar 1.1.20
HIDAPI=hidapi-0.15.0
rm -rf .deps && mkdir .deps
git init -q .deps/solaar
git -C .deps/solaar fetch -q --depth 1 https://github.com/pwr-Solaar/Solaar.git "$SOLAAR"
git -C .deps/solaar -c advice.detachedHead=false checkout -q FETCH_HEAD
git -c advice.detachedHead=false clone -q --depth 1 --branch "$HIDAPI" https://github.com/libusb/hidapi.git .deps/hidapi
clang -dynamiclib -O2 -I.deps/hidapi/hidapi .deps/hidapi/mac/hid.c -o .deps/libhidapi.dylib \
  -framework IOKit -framework CoreFoundation -framework AppKit
python3 -m venv .deps/venv
.deps/venv/bin/pip -q --disable-pip-version-check install PyYAML psutil typing_extensions
echo "OK"

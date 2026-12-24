#!/bin/zsh
# Run this on the Mac with npm registry access, once, to build the supplied React Bits renderer.
set -eu
cd "${0:A:h}"
npm install --include=dev --ignore-scripts --no-audit --no-fund
npm run build:aero-webgpu
test -s core/static/core/aero-webgpu.min.js
test -s core/static/core/aero-webgpu.min.css
printf '\nAero Shards built. Restart Halcan if it is already running.\n'

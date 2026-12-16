#!/bin/sh
# Install the application in the checkout, preserving user-installed files.
set -eu
cd "$(dirname "$0")/.."
mise exec -- elide build ImageJ2 "$@"
mkdir -p ImageJ2.app
cp -R .dev/artifacts/install/ImageJ2/. ImageJ2.app/

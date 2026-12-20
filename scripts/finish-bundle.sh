#!/usr/bin/env bash
# Finalize the offline release from staged build products and their metadata.
set -euo pipefail
cd "$(dirname "$0")/.."
stage=$(realpath "${1:?Pass the staging directory}")
bundle="$stage/bundle"
echo "fbbbcfef55318de350562559b671360de6d597112ecc5c73881b05092db89602  $stage/ofl" | sha256sum --check
# The pinned UI includes two unused JSON error responses with font extensions.
for font in hack-regular dejavu-sans-mono; do
    path="$bundle/web/fonts/$font.woff2"
    if [[ -f "$path" ]] && grep -q '"status":404' "$path"; then
        rm -- "$path"
    fi
done
{
    cat <<'NOTICES'
Tabularis Web 0.37.0 and PostgreSQL driver 1.0.0-rc.17 · Apache-2.0
See plib/LICENSE and driver/LICENSE. The Rust package metadata for the core
omits the license field. The source repository supplies the license.
https://github.com/TabularisDB/tabularis/tree/4d8121126d1aeadce12ad5f4125ecae1dbbfe2d1
https://github.com/TabularisDB/tabularis-postgresql-plugin/tree/ee0ef0f7c42699a7914cb8e3154fc5e2b166b1a2

Python package notices are included under python/*.dist-info.
Original source archives for unmodified MPL-2.0 dependencies in the inventory
https://crates.io/api/v1/crates/option-ext/0.2.0/download
https://crates.io/api/v1/crates/progenitor-client/0.10.0/download
https://registry.npmjs.org/lightningcss/-/lightningcss-1.32.0.tgz
https://github.com/parcel-bundler/lightningcss/tree/v1.32.0

Roboto · Apache-2.0 (see plib/LICENSE)
Copyright 2011 Google Inc. All Rights Reserved.

JetBrains Mono and Open Sans · SIL Open Font License 1.1
Copyright 2020 The JetBrains Mono Project Authors (https://github.com/JetBrains/JetBrainsMono)
NOTICES
    cat "$stage/ofl"
    python3 scripts/notices.py "$stage/metadata.json" "$stage/pgmeta.json" "$stage/production.json"
} > "$bundle/NOTICES.txt"
python3 scripts/package.py
python3 scripts/standalone.py --bundle "$bundle" --wheels "$stage/wheels"
(cd dist && for file in tabularis-0.2.0{,-linux-x86_64}.zip; do sha256sum "$file" > "$file.sha256"; done)

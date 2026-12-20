#!/usr/bin/env bash
# Run in a clean Linux build environment with pinned sources and pnpm dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
core=$(realpath "${1:?Pass the core checkout}")
plugin=$(realpath "${2:?Pass the PostgreSQL driver checkout}")
for checkout in "$core" "$plugin"; do
    if [[ -n "$(git -C "$checkout" status --porcelain)" ]]; then
        echo "Expected a clean checkout in $checkout" >&2
        exit 1
    fi
done
test "$(git -C "$core" rev-parse HEAD)" = 4d8121126d1aeadce12ad5f4125ecae1dbbfe2d1
test "$(git -C "$plugin" rev-parse HEAD)" = ee0ef0f7c42699a7914cb8e3154fc5e2b166b1a2
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/bundle/driver" "$stage/wheels"
export CARGO_PROFILE_RELEASE_OPT_LEVEL=1 CARGO_PROFILE_RELEASE_LTO=false
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=128 CARGO_PROFILE_RELEASE_DEBUG=0
(
    cd "$core"
    pnpm licenses list --prod --json > "$stage/production.json"
    (cd packages/web-ui && pnpm exec vite build --outDir "$stage/bundle/web")
    cd src-tauri
    export CARGO_TARGET_DIR="$stage/core-target"
    cargo build --no-default-features --locked --release
    cargo metadata --format-version 1 --no-default-features --locked --filter-platform x86_64-unknown-linux-gnu > "$stage/metadata.json"
    strip -o "$stage/bundle/tabularis" "$CARGO_TARGET_DIR/release/tabularis"
)
(
    cd "$plugin"
    export CARGO_TARGET_DIR="$stage/pg-target"
    cargo build --locked --release
    cargo metadata --format-version 1 --locked --filter-platform x86_64-unknown-linux-gnu > "$stage/pgmeta.json"
    cp .tabularium LICENSE "$stage/bundle/driver/"
    strip -o "$stage/bundle/driver/postgresql-plugin" "$CARGO_TARGET_DIR/release/postgresql-plugin"
)
python3 -m pip download --only-binary=:all: --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 \
    --implementation cp --python-version 3.12 --abi cp312 --dest "$stage/wheels" --no-deps --require-hashes -r scripts/runtime-requirements.txt
curl --fail -LsS https://raw.githubusercontent.com/google/fonts/main/ofl/opensans/OFL.txt -o "$stage/ofl"
bash scripts/finish-bundle.sh "$stage"

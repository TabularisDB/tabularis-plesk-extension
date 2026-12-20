# Building the standalone 0.2.0 ZIP

Use a clean Linux x86-64 builder compatible with Ubuntu 24.04, Rust, a C
toolchain, OpenSSL development files, binutils, Node, pnpm, curl and Python
with pip. Prepare fresh, separate source checkouts at the following revisions.

| Repository | Revision |
| --- | --- |
| [Tabularis Web and UI](https://github.com/TabularisDB/tabularis/tree/4d8121126d1aeadce12ad5f4125ecae1dbbfe2d1) | `4d8121126d1aeadce12ad5f4125ecae1dbbfe2d1` |
| [PostgreSQL 1.0.0-rc.17](https://github.com/TabularisDB/tabularis-postgresql-plugin/tree/ee0ef0f7c42699a7914cb8e3154fc5e2b166b1a2) | `ee0ef0f7c42699a7914cb8e3154fc5e2b166b1a2` |

From the extension checkout, adjust paths and run the following.

```sh
(cd ../tabularis && pnpm install --frozen-lockfile)
CARGO_BUILD_JOBS=5 bash scripts/build-release.sh ../tabularis ../tabularis-postgresql-plugin
(cd dist && sha256sum --check tabularis-0.2.0-linux-x86_64.zip.sha256)
```

Only the builder downloads dependencies. Cargo uses locked dependencies and
the Web build excludes the desktop transport. Python wheels target CPython
3.12 x86-64 and must match [the pinned hashes](../scripts/runtime-requirements.txt).
The build collects notices, archives the UI, driver and runtime, adds a
per-file digest manifest and creates both editions in `dist/`. The standalone
archive is `tabularis-0.2.0-linux-x86_64.zip`. Use the smaller
`tabularis-0.2.0.zip` only with a separately provisioned runtime.

Verify source provenance and review [redistribution](legal.md) before publishing
artifacts. Archive assembly is deterministic for fixed inputs. Compiler,
dependency paths and toolchain differences can change the input binaries.

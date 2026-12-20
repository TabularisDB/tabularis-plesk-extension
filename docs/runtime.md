# Runtime installation and upgrades

SQL assistance is optional and disabled on new installations. With a compatible
core build, an administrator can supply `--ai-config-file` for a protected provider
and explicit database/schema allowlist. See [AI configuration and rotation](ai.md).

## Standalone installation

Install the [complete ZIP](build.md) using the Plesk extension manager on
Plesk 18.0.83, Ubuntu 24.04 x86-64, systemd and CPython 3.12. The post-install
helper validates the bundled files, configures the services and waits for the
gateway. No separate Tabularis, driver, Python packages or outbound download
is required on the host. Verify the archive using a trusted distribution
channel before installing. The embedded manifest only checks file integrity.

The default origin is the host FQDN on HTTPS port 8443. For an alias, reverse
proxy or nonstandard port, update `public_origin` and `trusted_panel_proxies`
in the root-only `/etc/tabularis-plesk/config.json` and run the following.
An existing `setup.json` takes precedence and selects operator-managed inputs.
Keep it only if that is intentional.

```sh
python3 -I /usr/local/psa/admin/plib/modules/tabularis/install.py --prepared
systemctl is-active tabularis-broker tabularis-gateway
```

Reconfiguration and upgrades close active workspaces. Standalone upgrades
replace bundled files and preserve origin, proxy list, capacity and retention.

## Query history

Set `history_days` in the active configuration above and reapply it. The
default is 30 days, with an allowed range of 0–365. Zero clears persisted
entries at startup and disables subsequent storage. The broker excludes
expired entries on restore and sweeps them at startup and hourly while running.
The root-only directory `/var/lib/tabularis-plesk/history` contains
`entries.sqlite` with at most 100 records per identity and database scope.
History can contain sensitive SQL literals. It is not encrypted by the app.
SQL over 16 KiB, raw errors and results are excluded. Deletion or clearing
affects subsequent launches. Already open workspaces are not synchronized.
Uninstall deletes this database. Operators manage any additional backups.
Saved queries, notebooks and other workspace state remain temporary.

## Slim package and prepared upgrades

On Linux with systemd, install Python 3.10+ and the distribution's aiohttp package.
Stage the verified Web executable and UI tree under a versioned root-owned path.
All parents and files must be protected against group and other writes. The Web
process needs read and execute access. Check the checksums against trusted build
outputs. Do not copy a checksum from an unverified download.

For modern Web builds with PostgreSQL databases, also stage the reviewed
[PostgreSQL plugin](https://github.com/TabularisDB/tabularis-postgresql-plugin).
The directory must contain the original `.tabularium` and Linux executable
`postgresql-plugin`. The current minimum is 1.0.0-rc.16. Supply the executable's
SHA-256, not the archive checksum. The broker verifies the driver identity, version,
permissions and binary digest, then copies the two files into each new PostgreSQL
workspace before launch. The child disables automatic plugin installation.
The signed panel catalogue continues to use `postgres`. Only provisioning uses
`postgresql` when this driver is configured. Without a driver on a plugin-only
build, a mixed catalogue fails as a whole. MySQL-only installations and older
builds with the built-in PostgreSQL driver can omit both plugin settings.

For automatic setup, create `/etc/tabularis-plesk` owned by root with mode
0755. Before installing the extension, place a root-owned, mode 0600
`setup.json` there. Replace the illustrative paths, digests and panel origin.

```json
{
  "binary": "/opt/tabularis/version/tabularis",
  "sha256": "<verified Web binary SHA-256>",
  "web_root": "/opt/tabularis/version/web",
  "public_origin": "https://panel.example.test:8443",
  "postgresql_plugin_dir": "/opt/tabularis/postgresql",
  "postgresql_sha256": "<verified driver binary SHA-256>",
  "max_workspaces": 8,
  "idle_seconds": 900,
  "history_days": 30,
  "upload_mib": 64,
  "max_uploads": 2,
  "trusted_panel_proxies": []
}
```

Install the ZIP through Plesk. The post-install script invokes a fixed privileged
helper when the file is present. If setup is absent on a configured upgrade,
the helper reuses the saved runtime, limits and proxy list. Existing AI settings
and plugin pins are retained. The installer restarts the services, ending live
workspaces. Schedule upgrades accordingly. A fresh install without setup waits
for manual configuration. To apply changes after installation, run as root:

```sh
python3 -I /usr/local/psa/admin/plib/modules/tabularis/install.py --prepared
systemctl is-active tabularis-broker tabularis-gateway
```

Alternatively use the [manual installer flags](../README.md#installation).
Resupply trusted proxies on manual runs. Keep any prepared configuration in
sync, since it is read again on the next upgrade. Keep a protected copy of the
previous runtime, driver, configuration and working ZIP. To roll back, restore
the compatible set together and check both services and a fresh Plesk login.

## Capacity and transfers

| Installer option | Default | Accepted values |
| --- | --- | --- |
| `--max-workspaces` | 8 | 1–256 |
| `--idle-seconds` | 900 | 60–86400 |
| `--upload-mib` | 64 | 1–512 |
| `--max-uploads` | 2 | 1–8 |

Each workspace consumes a process, Unix identity and scoped database accounts.
The installer ceiling is not a measured concurrency guarantee. Test CPU, memory,
database connections and panel authorization throughput on the target server.
A live WebSocket keeps its session active. Separate WebSocket and HTTP pools
keep idle event streams from exhausting all 64 ordinary request slots.

Only POST requests to `/api/v1/uploads` and `/api/v1/uploads/blobs` within the
workspace use the higher transfer limit. BLOBs are capped at 100 MiB. RPC and
WebSocket messages remain limited to 1 MiB. The gateway stages files in its
private temporary directory, monitors authorization and checks again before
forwarding. Allow at least `upload_mib × max_uploads` MiB for staging, plus space
for runtime transfers. HTTP 413 indicates a size limit and 429 means all upload
slots are busy. Check outer proxy limits too. Uploading a file does not run SQL.

## Panel origin and services

Use the exact browser origin, including a non-default port. If the panel is behind a reverse proxy, configure Plesk `panel.ini` `realIpFrom` narrowly and pass the matching exact proxy IP using `--trusted-panel-proxy`. That proxy must discard client-supplied forwarding headers and set a single authenticated source IP. The default trusts no forwarded IP. The gateway map and private callback preserve the same effective client IP that Plesk used at login. The HTTPS certificate remains the panel's certificate. The installer checks ownership, the binary hash, required CLI flags, frontend presence and Python dependencies before configuring its own services. It preserves existing signing keys and retains the previous configuration when settings change. Existing extension data is not overwritten by a ZIP upgrade. Restarting the broker closes active workspaces and revokes their temporary database accounts; users can reopen them from Plesk.

The panel web server includes two extension-owned configuration files: `tabularis.conf` creates a private callback Unix listener and `tabularis_plesk.inc` adds the workspace route to the existing panel. No additional public port or nested Docker daemon is used. The root broker and unprivileged gateway are supervised by systemd. Tabularis child processes run as separate `tbw_...` system users, never as root.

## Provisioning contract

The November 16 evaluation used core commit `0d2a6a098f8369653b918d1e78d7f4eeeac65d8a` ([PR #1579](https://github.com/TabularisDB/tabularis/pull/1579)), including runtime base paths from #1575, mandatory proxy credentials on every protected request from #1576, provisioning hardening from #1578 and browser-only community welcome dismissal from #1579. Its verified binary SHA-256 is `4f9cd68bfeeaa0dab0c293760c1e7a812528aa9c23f0c0e2c2489506b93d109a`. Those prerequisites were unmerged at the time of that evaluation; a maintainer merged core PRs #1573–#1579 on November 17. They are included in core `main` at `78ff5565514f1b48bbbf6ee48faf134c6bb61df4`.

The November 16 final gateway deployment used extension commit `ee39af503a15391cc299933f428ad8540a8cb0db` ([PR #12](https://github.com/TabularisDB/tabularis-plesk-extension/pull/12)), including permission rechecks during request-body uploads. Its ZIP SHA-256 is `3db149d7163cc4e2d1382657df13be0649871432b346b6b4384e695002d7b298`. [The dated lab report](../lab/VALIDATION.md) distinguishes this deployment from the unchanged UI capture revision. The optional AI evaluation uses the additional pinned build in [AI configuration](ai.md), with separate [November 17 integration evidence](../lab/AI_VALIDATION.md).

The provisioning contract is pinned to core [PR #1574](https://github.com/TabularisDB/tabularis/pull/1574), commit `6cbca5bcd583c4cc591880b087a3a624d103321e`, stacked on #1573 and #1528. Provisioning requests preserve the configured public Host and never send an Origin header.

Each child receives independent `TABULARIS_WEB_PROXY_SECRET` and `TABULARIS_PROVISIONING_TOKEN` environment values. The broker uses:

- `GET /api/v1/provisioning/connections` to obtain existing managed resources.
- `DELETE /api/v1/provisioning/connections/{external_ref}` to revoke obsolete resources before exposing changes.
- `PUT /api/v1/provisioning/connections/{external_ref}` with `{ "name": "...", "params": { "driver": "postgres", "host": "...", "port": 5432, "database": "...", "username": "...", "password": "...", "read_only": false } }`.
- `Authorization: Bearer <per-runtime-token>` for each provisioning request. Responses must contain the stable connection `id` and redact secrets.

External references are `plesk-db-<Plesk database ID>`. The gateway receives only connection IDs and its runtime proxy secret; it never receives database passwords or the provisioning token. Any partial provisioning failure denies the workspace and triggers cleanup. The broker does not write Tabularis connection persistence files.

The child uses `--auth proxy --connection-mode managed-only --base-path /tabularis/w/<opaque-id>`. The gateway removes that external prefix before forwarding; the runtime applies it to asset URLs, frontend navigation and cookie paths. The current connection deep link is `/connections/<id>/editor` under that prefix.

PostgreSQL workspaces can read/write tables, use sequences and create objects inside existing permitted schemas. They cannot create new schemas or ALTER/DROP existing application-owned objects. After an administrator adds new schemas or external creator roles, sign out of Plesk and sign in again to create a fresh workspace and recompute grants. A new browser tab in the same panel session reuses the current workspace.

## Diagnosis and removal

Use `systemctl status tabularis-broker tabularis-gateway` for service status. Access logs are disabled on the workspace and private callback routes. Service errors intentionally omit credential-helper exception details. Do not publish environment values, panel cookies or private JSON files in bug reports.

`/etc/tabularis-plesk/config.json`, signing keys and `/var/lib/tabularis-plesk/journals` require protected backups if recovery is needed. Workspaces themselves are ephemeral. On a failed cleanup, inspect the generated username in the root-only journal and use the installed credential helper's `revoke` operation to retry; do not delete application users or database objects.

Uninstalling the Plesk extension stops extension-owned processes and removes its service units, query history and panel route files. Configuration and failed-cleanup journals remain for explicit operator review. Never remove the shared Plesk panel configuration or the PostgreSQL HBA file as a cleanup shortcut.

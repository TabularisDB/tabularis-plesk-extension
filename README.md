<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TabularisDB/tabularis/main/.github/assets/banner-dark.png" />
    <img src="https://raw.githubusercontent.com/TabularisDB/tabularis/main/.github/assets/banner-light.png" alt="Tabularis — the database client your AI agent can actually use" width="600" />
  </picture>
</div>

# tabularis-plesk-extension

<p align="center">
  <a href="https://github.com/TabularisDB/tabularis-plesk-extension/actions/workflows/check.yml"><img src="https://github.com/TabularisDB/tabularis-plesk-extension/actions/workflows/check.yml/badge.svg" alt="Check extension" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="Apache 2.0 license" /></a>
</p>

A native [Plesk](https://www.plesk.com/) Linux extension for [Tabularis](https://github.com/TabularisDB/tabularis), the open-source database client. Open a permitted **MySQL, MariaDB or PostgreSQL** database from Plesk and start working in the browser, using your existing panel session.

The extension resolves database access from Plesk, starts a separate unprivileged Tabularis Web workspace for each session and effective catalogue, and provisions dedicated database accounts without changing application passwords.

> **0.2.0 beta candidate.** See the [catalog checklist and submission draft](docs/catalog.md) and [validation record](docs/validation.md). The [standalone ZIP](docs/runtime.md) installs Web, UI, PostgreSQL and gateway dependencies offline on Ubuntu 24.04 x86-64. The slim ZIP supports operator-managed runtimes. Optional SQL assistance requires a compatible build with [scoped AI support](docs/ai.md).

## Table of Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Video](#video)
- [Requirements and Configuration](#requirements-and-configuration)
- [Installation](#installation)
- [How It Works](#how-it-works)
- [Supported Operations](#supported-operations)
- [Building from Source](#building-from-source)
- [Development](#development)
- [Compatibility and Limitations](#compatibility-and-limitations)
- [Maintainers](#maintainers)
- [License](#license)

## Features

- **Native database actions** — “Open in Tabularis” appears in each authorized database card’s expanded actions and opens a new browser tab, keeping Plesk available. A responsive Tabularis panel page also lists accessible databases.
- **Plesk sign-in** — The current panel session controls every request; no second password form or credentials in launch URLs.
- **MySQL, MariaDB and PostgreSQL** — Browse schemas, tables and views, run queries and edit data with dedicated scoped accounts.
- **Separate workspaces** — Different panel sessions or effective permissions get separate Unix users, processes, connection stores and secrets. Tabularis never runs as root.
- **Managed connections** — Plesk supplies the server-controlled catalogue through Tabularis’s protected provisioning API. Browser users cannot add arbitrary connections.
- **Optional SQL assistance** — An administrator can enable a fixed AI provider/model in the SQL Editor for explicit database/schema grants. Provider secrets stay in private runtime files. [Configuration and lifecycle](docs/ai.md).
- **Live revocation** — Fresh requests check current permissions; active HTTP and WebSocket streams are rechecked every two seconds. Failed authorization closes the stream before account cleanup.
- **Native services** — A small broker and gateway run under systemd. No nested Docker installation or Docker socket access is required.
- **Deliberate lifecycle** — Idle workspaces expire, generated accounts are revoked and failed cleanup remains in protected recovery journals. Application passwords are unchanged.

## Screenshots

Captured from the actual Plesk lab and live Tabularis editors, using sample data. Decorative framing follows the [Tabularis governance media tools](https://github.com/TabularisDB/governance/tree/main/scripts/release-media); application UI and results are real. See [capture notes](assets/README.md).

<table>
<tr>
<td><img src="assets/screenshots/plesk-database-action.png" alt="Open in Tabularis inside the expanded native Plesk database card" width="400" /><br />Native database card action</td>
<td><img src="assets/screenshots/plesk-extension.png" alt="The native Tabularis extension page with PostgreSQL and MySQL launch buttons" width="400" /><br />Authorized database catalogue</td>
</tr>
<tr>
<td><img src="assets/screenshots/postgresql-editor.png" alt="PostgreSQL schema browser and successful query results in Tabularis Web" width="400" /><br />PostgreSQL editor</td>
<td><img src="assets/screenshots/mysql-editor.png" alt="MySQL schema browser and successful query results in Tabularis Web" width="400" /><br />MySQL editor</td>
</tr>
</table>

## Video

[![25-second WooCommerce highlights in Plesk and Tabularis; click to watch the full video](assets/videos/woocommerce-workflow-preview.gif)](assets/videos/woocommerce-workflow.mp4)

[Watch the full 86-second video](assets/videos/woocommerce-workflow.mp4) · [View the 25-second GIF preview](assets/videos/woocommerce-workflow-preview.gif) · [View the full-length GIF](assets/videos/woocommerce-workflow.gif).

The preview shows selected highlights with waits removed and some actions accelerated. Click it to watch the complete workflow at normal speed. The full video shows how to open a real WooCommerce database from its Plesk card, close the initial empty Console, explore orders and stock, run saved queries, and chart best sellers. Generate SQL with administrator-enabled AI, run it manually, inspect daily order value and this session's history, then create and run a notebook with Markdown and SQL. See [the scoped AI policy](docs/ai.md).

The full video is one uninterrupted take at normal speed, including loading and query waits. Gentle close-ups preserve complete charts inside a fixed decorative Safari-style frame; the actual capture is a Linux browser. Public domain labels are replaced with `plesk.tabularis.local` and `test.tabularis.local`. The shop contains synthetic products, customers and orders created through WooCommerce's APIs; UI, provider responses and query results are real. See [capture notes](assets/README.md#continuous-woocommerce-workflow).

The [earlier 86-second Plesk overview](assets/videos/plesk-database-workflow.mp4) ([GIF](assets/videos/plesk-database-workflow.gif)) also covers PostgreSQL and MariaDB, the visual query builder, schema relationships and AI explanation. Its separate [capture notes](assets/README.md#earlier-plesk-overview-and-screenshots) describe that edited overview.

## Requirements and Configuration

| Requirement | Value |
| --- | --- |
| Plesk | Linux / Obsidian 18.0.83 minimum and tested |
| Validated operating system | Ubuntu 24.04 |
| Panel PHP | 8.1+ |
| Python | CPython 3.12 for standalone, 3.10+ with `python3-aiohttp` for slim |
| Services | systemd and Plesk’s panel web server |
| Tabularis | Included in standalone, supplied by the administrator for slim |
| Database servers | Plesk-managed MySQL/MariaDB and local PostgreSQL |
| Public origin | Exact HTTPS panel origin, including a non-default port |
| Reverse proxy | Optional; trust only explicit proxy IPs and discard client-supplied forwarding headers |

The installer accepts `--binary`, `--sha256`, `--web-root`, `--public-origin` and optional repeated `--trusted-panel-proxy` addresses. It checks the supplied binary and retains existing signing keys. Nothing downloads or executes an arbitrary latest release.

## Installation

On a supported server using the hostname on HTTPS port 8443, install the [standalone build](docs/build.md) in Plesk or run the following as root.

```sh
plesk bin extension --install /path/to/tabularis-0.2.0-linux-x86_64.zip
```

Open a database card in Plesk and choose **Open in Tabularis**. Review the [privacy notice](plib/PRIVACY.txt). Recent SQL persists locally per identity and database for 30 days by default. See [settings](docs/runtime.md) for retention, custom panel URLs and removal.

### Slim package

The following steps describe manual setup for the slim package. On a [prepared host](docs/runtime.md), step 2 also runs step 3. Plan an interruption for active workspaces during upgrades.

1. Build the extension ZIP from the reviewed branch:

   ```sh
   python3 scripts/package.py
   ```

2. On the Plesk host as root, install the ZIP and Python dependency:

   ```sh
   apt-get install --no-install-recommends python3-aiohttp
   plesk bin extension --install /path/to/tabularis-0.2.0.zip
   ```

3. Place the verified Tabularis binary, frontend and PostgreSQL driver in root-owned directories. Run the included installer. Omit both PostgreSQL flags for MySQL-only hosts or builds with the built-in driver.

   ```sh
   python3 /usr/local/psa/admin/plib/modules/tabularis/install.py \
     --binary /opt/tabularis/<commit>/tabularis \
     --sha256 <verified-binary-sha256> \
     --web-root /opt/tabularis/<commit>/web-ui \
     --postgresql-plugin-dir /opt/tabularis/postgresql \
     --postgresql-sha256 <verified-plugin-binary-sha256> \
     --public-origin https://panel.example.test:8443
   ```

4. In Plesk, open **Databases**, expand a database card and choose **Open in Tabularis**. Review the license and privacy notice before continuing. The native **Tabularis** page provides the same authorized launches in new tabs.

See [runtime installation and upgrades](docs/runtime.md) for reverse proxies, the provisioning contract, diagnostics and removal. Stopping the broker closes workspaces and revokes their temporary database accounts. Uninstall retains configuration and failed-cleanup journals for operator review; it does not delete application databases or users.

## How It Works

1. Plesk resolves the effective user, active subscription and `databasesManagement` permission.
2. An unprivileged gateway validates the panel session through a private Unix-socket callback, preserving the authenticated client IP.
3. A root broker verifies the signed catalogue and creates a dedicated Unix user, scoped database accounts and a managed-only Tabularis Web process.
4. The broker provisions connections through the protected API. Before sending secrets, new upstream sockets are checked against the expected live runtime user.
5. The gateway opens the selected connection and revalidates access throughout the session. It strips browser-supplied identity headers and never forwards panel cookies to Tabularis.

A database ID in a URL is only a selection: it never grants access. See [architecture and security](docs/architecture.md) for the complete boundaries, revocation timing and PostgreSQL isolation design.

## Supported Operations

| Operation | MySQL / MariaDB | Local PostgreSQL |
| --- | --- | --- |
| Browse schemas, tables and views | Supported | Supported |
| SELECT / INSERT / UPDATE / DELETE | Scoped database grants | Scoped schema/table grants |
| Generated IDs and sequences | Auto-increment | Identity/sequence grants |
| Create and drop own objects | Inside permitted database | Inside existing permitted schemas |
| Create a new PostgreSQL schema | Not applicable | Restricted; no database-level CREATE |
| ALTER / DROP application-owned objects | Subject to scoped grants | Ownership operations remain restricted |
| Open unrelated databases | Denied | Denied by generated-role HBA rules |
| Remote registered server | Requires deployment-specific validation | Rejected until a remote isolation adapter exists |

Local MySQL without TLS is supported only on literal loopback addresses. Remote MySQL runtime connections require verified TLS identity. After an administrator adds PostgreSQL schemas or external creator roles, sign out of Plesk and sign in again to create a fresh workspace and recompute grants. Opening another tab in the same panel session reuses its workspace.

## Building from Source

```sh
python3 scripts/package.py
```

See [standalone build instructions](docs/build.md) for the complete package. The deterministic slim package is written to `dist/tabularis-0.2.0.zip`. It includes the native Plesk files and broker/gateway source; the separately pinned Tabularis executable and frontend are supplied by the administrator.

## Development

```sh
python3 -m unittest discover -s tests -v
find plib htdocs _meta -type f \( -name '*.php' -o -name '*.phtml' \) \
  -print0 | xargs -0 -n1 php -l
python3 scripts/package.py
```

The security suite covers signed assertions, session isolation, forged headers, cookie separation, revocation during live streams, selected-database links and replacement runtime ports receiving no secret bytes. The cross-UID socket proof runs as root in CI and in the real lab.

[Lab setup and verification](lab/README.md) reproduces the official outer Docker evaluation environment. Docker is used only for that lab. [Observed validation](docs/validation.md) records real browser, SQL and permission tests. Follow [AGENTS.md](AGENTS.md) and keep secrets out of Git.

## Compatibility and Limitations

The default configuration supports eight active workspaces, a 15-minute idle lifetime and two concurrent uploads of up to 64 MiB each. See [capacity and transfer settings](docs/runtime.md#capacity-and-transfers). A signed catalogue currently accepts up to 64 databases per effective scope. Large hosting deployments need capacity testing.

Database-only Plesk subusers need internal session permission APIs in addition to the public SDK. The adapter is tested on Plesk 18.0.83 and fails closed if identity or permissions cannot be verified. Other distributions and Plesk versions need validation.

Plesk 18.0.82 displays custom actions in expanded database cards. Its compact ellipsis contains fixed built-in actions and offers no supported insertion hook. The extension uses Plesk’s ContentInclude hook to add new-tab attributes only to its own launch links because modern cards omit the action’s `newWindow` property. Plesk’s built-in actions are unchanged.

The lab’s bundled license permits one customer and one domain. Real second-tenant transfers, reseller impersonation, additional domains and remote servers need further licensed integration coverage. History is restored on launch. Other workspace files are temporary. PostgreSQL objects created by a workspace are retained under an unprivileged NOLOGIN owner during cleanup; ownership is never transferred to an administrator.

## Maintainers

[TabularisDB](https://github.com/TabularisDB). See the [support policy](SUPPORT.md) and [private reporting instructions](SECURITY.md). Report reproducible problems through the [issue tracker](https://github.com/TabularisDB/tabularis-plesk-extension/issues), without credentials, session cookies or private runtime files.

## License

[Apache-2.0](LICENSE).

# Tabularis 0.2.0 candidate for the Plesk Extensions Catalog

This is a draft for vendor review. No submission or approval is implied.
See the [Plesk developer guide](https://docs.plesk.com/en/developer-guide/developing-extensions-for-plesk/create-your-first-extension/),
[extension structure](https://docs.plesk.com/en/developer-guide/developing-extensions-for-plesk/plesk-extensions-basics/extension-structure/)
and [publication process](https://support.plesk.com/hc/en-us/articles/39205836677143-Plesk-extension-development-and-publication-questions).

## Application draft

**Subject** — Tabularis 0.2.0 for Linux · Free beta review

Hello Plesk Certification team,

We would like to submit Tabularis for consideration in the Beta and Client Tools
categories. Tabularis is an Apache-2.0 database client for administrators, hosting
providers, agencies and customers who manage databases through Plesk.

Users open an authorized MySQL, MariaDB or local PostgreSQL database directly
from its Plesk card. They can explore schemas, edit rows, query data and chart
results. The existing panel session controls access. A separate Web workspace
uses temporary database accounts without changing application passwords.

We propose a free beta with community support. We tested the installation,
upgrade, removal, database operations and live permission revocation in the
official Linux lab. Shared hosting across independent customers and resellers
still needs broader validation.

The extension uses an unprivileged gateway and a privileged broker. Our
standalone package includes the Web runtime, UI, PostgreSQL driver and gateway
dependencies for Ubuntu 24.04 x86-64 with CPython 3.12. It installs offline.
The operator can disable or adjust local SQL history retention. Could you
confirm eligibility for a free beta and the certification and package delivery
process for this platform?

[Project and demo](https://github.com/TabularisDB/tabularis-plesk-extension/tree/release/0.2.0) ·
[Runtime](https://github.com/TabularisDB/tabularis-plesk-extension/blob/release/0.2.0/docs/runtime.md) ·
[Validation](https://github.com/TabularisDB/tabularis-plesk-extension/blob/release/0.2.0/docs/validation.md)

Thank you,
TabularisDB

## Review before sending

- Use the supplied vendor contact privately. Review the [support scope](../SUPPORT.md),
  [private reporting](../SECURITY.md) and [legal checklist](legal.md). Confirm
  category, free beta eligibility and vendor terms with Plesk.
- Verify public release links and archive authenticity. Review the pinned
  [build inputs](build.md) and [validation record](validation.md).
- Test independent subscriptions, reseller impersonation, ownership transfer,
  multiple domains and failed upgrade recovery with a suitable license.
  Remote PostgreSQL remains unsupported. Avoid claims of production readiness.
- Recheck screenshots and first-use accessibility. Rebuild catalog images
  from synthetic captures using ImageMagick 7 and `bash scripts/catalog-assets.sh`.

## Reviewer walkthrough

1. On a disposable Ubuntu 24.04 x86-64 host, install the [standalone ZIP](runtime.md) and open the Tabularis panel page as a customer with database access.
2. Launch from a database card, read the license and privacy notice and continue.
   Query a fixture table. Verify both engines. Inspect the active Web process UID.
3. Try the workspace URL in an unrelated panel session. Revoke the original role
   and observe the open event stream close. Restore the role and launch again.
4. Confirm service shutdown and removal of the extension-owned routes on uninstall.
   Inspect retained configuration and recovery journals as root. Confirm that the history database was removed and application data remains.

# Support for the Tabularis Plesk beta

TabularisDB provides community support for the latest beta on a best-effort
basis. There is no guaranteed response time, resolution deadline or 24/7 service.

- **Panel users** should contact their hosting provider for access, permissions,
  private data requests, backups and recovery. Closing a tab does not cancel
  committed SQL changes.
- **Administrators** should check [runtime diagnostics](docs/runtime.md) and
  [known limits](docs/validation.md). Report reproducible defects in the
  [extension tracker](https://github.com/TabularisDB/tabularis-plesk-extension/issues).
  Include the package edition, versions, OS, CPU architecture, engine, expected
  behavior and sanitized reproduction steps. Use fictional databases.
- **Security and cross-account exposure** require a private report. Use the
  [Tabularis security channels](https://github.com/TabularisDB/tabularis/blob/main/.github/SECURITY.md)
  and identify the Plesk extension. Never post credentials, cookies, database
  names, query text, dumps, panel links or recovery journals in public.

Maintainers first triage suspected access violations privately, followed by
data loss, installation failures, regressions and usability reports. Record the
affected release, reproduction, workarounds and verification in the appropriate
channel. Route core and driver defects to their respective maintainers after
removing customer information. Confirm resolution with the reporter where
possible. The hosting provider controls its incident response and data recovery.

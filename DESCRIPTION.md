Open a database from its Plesk card and work in a browser using your existing
panel session. Explore tables, write SQL, edit rows and chart query results.
Each session uses a separate Tabularis Web workspace with temporary database
accounts. Application passwords stay unchanged.

**Free beta for Linux.** The standalone package for Ubuntu 24.04 x86-64
with CPython 3.12 includes Tabularis Web, the PostgreSQL driver and gateway
dependencies. It configures the panel hostname on HTTPS port 8443 by default.
The slim package requires a separate verified runtime.

Recent SQL history persists locally for 30 days by default. Administrators can
change or disable retention. Review the privacy notice before using sensitive SQL.

Use local MySQL, MariaDB or PostgreSQL. Remote PostgreSQL is unsupported.
Remote MySQL requires verified TLS and deployment-specific testing. Workspaces
expire after inactivity. Export work you want to keep. Test on a staging server
before deploying to shared hosting.

[Setup and troubleshooting](https://github.com/TabularisDB/tabularis-plesk-extension/blob/release/0.2.0/docs/runtime.md)

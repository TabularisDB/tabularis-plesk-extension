# Distribution and privacy review for the 0.2.0 beta

This engineering review records evidence and outstanding decisions. It does
not constitute a legal opinion, vendor agreement or certification.

## Distribution

- The extension and pinned Tabularis and PostgreSQL sources carry Apache-2.0.
  The ZIP includes the [license](../LICENSE), driver license in the standalone
  edition and a first-use acknowledgement. Review attribution, existing notices
  and change markings under [Apache 2.0 section 4](https://www.apache.org/licenses/LICENSE-2.0).
  Confirm that Plesk accepts the acknowledgement and proposed vendor identity.
- The standalone build assembles `plib/runtime/NOTICES.txt` from Cargo and pnpm
  metadata, available license texts and font credits. Wheel notices stay with
  their packages. The core Cargo manifest lacks a license identifier. Its
  repository license is referenced separately in the inventory.
- The inventory covers more than the linked binaries. Check actual distributed
  code, missing texts, native libraries and UI assets against the final build.
  Source links for option-ext, progenitor-client and Lightning CSS are included.
  Check continued availability of corresponding sources and any modifications
  under [MPL 2.0 sections 3.1–3.3](https://www.mozilla.org/en-US/MPL/2.0/).
  Retain notices for Open Sans, JetBrains Mono and Roboto. Confirm rights to
  icons, screenshots, marks and demo assets before public distribution.

## Data handling and support

The [privacy notice](../plib/PRIVACY.txt) covers session checks, browser cookies,
temporary credentials, SQL history, recovery data and optional external AI.
History can contain personal data and passwords. Operators should disable it
where inappropriate, control privileged access and set backup deletion periods.
The first-use action accepts a license. It does not establish a legal basis
for personal data processing.

For deployments subject to the [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng),
review roles, legal basis, minimization, notices, rights handling, security,
processor contracts and transfers as applicable (Articles 5, 6, 12–22, 28,
32 and 44–49). The operator must supply its own identity, contacts, retention,
recipients, complaint route and any AI provider details. Verify local cookie
requirements and procedures for backups, deletion and incident response.

The proposed free beta offers [community support](../SUPPORT.md) and
[private security reporting](../SECURITY.md). Check the Plesk agreement,
support obligations and vendor authority before accepting binding terms.

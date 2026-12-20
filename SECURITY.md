# Security policy

This project is under development. The main branch is the reference for fixes. No supported stable binary has been announced.

Please use the repository’s private vulnerability reporting option if enabled. Otherwise ask the maintainer for a private channel without disclosing sensitive details. Include the commit, Windows and Python versions, impact and minimal steps using synthetic files. Never post credentials, screenshots with identifying paths, course materials or unredacted logs.

Keep the data directory and exports private. Any process able to read noor_api.json while access is enabled can issue local requests. Disable Noor to revoke access. Remove exposed provider credentials in Settings and rotate them at the provider. Review the full payload before approving a paid request. Stopping an in-flight request cannot recall transmitted content.

Back up data before upgrades. See [Windows package checks](installer/PACKAGE.md) and [the Noor protocol](docs/integrations/noor.md).

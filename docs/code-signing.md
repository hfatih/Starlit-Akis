# Code signing policy

**Release status** — v0.10.1 is unsigned. No code signing provider has been approved for this project yet. SHA-256 checksums are published with the [release](https://github.com/hfatih/Starlit-Akis/releases) so that users can compare downloads.

## Scope and review

- The repository owner [@hfatih](https://github.com/hfatih) is the release authority. External contributions require maintainer review. Each signing request requires explicit maintainer approval.
- When signing is enabled, the build signs the `Akis.exe` launcher, the `Akis.Defaults.exe` and `Akis.Update.exe` helpers and `Starlit-Akis-Setup-x64.msi`. Both the MSI and portable ZIP use the same staged executables.
- Upstream mpv executables remain unmodified. [package.ps1](../package.ps1) verifies the pinned archive before extraction. See [third-party notices](../THIRD-PARTY.md).
- A signed release must identify its provider and publisher in the release notes. A matching checksum alone cannot authenticate the publisher.

## Windows signing with a certificate in the current user's store

Use a trusted code signing certificate with a Windows-compatible private key provider, such as a hardware token or a cloud KSP. Install Windows SDK SignTool. Keep signing keys, credentials and approval codes outside the repository.

```powershell
Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert |
    Select-Object Subject, NotAfter, Thumbprint
pwsh -File .\package.ps1 -SigningThumbprint '<40-character certificate thumbprint>'
```

The thumbprint selects the certificate. SignTool uses SHA-256 for file signatures and RFC 3161 timestamps. The script signs the staged launcher and helpers before packaging and the MSI after linking. Windows must accept all signatures with timestamps and the selected signer. A missing certificate or failed signature stops the build. Only consume `dist/signed/` after a successful run. Running without the parameter produces unsigned development packages in `dist/`.

```powershell
Get-AuthenticodeSignature .\dist\signed\Starlit-Akis-Setup-x64.msi |
    Format-List Status, SignerCertificate, TimeStamperCertificate
```

[Microsoft's SmartScreen guidance](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) explains why new downloads may still show a warning.

## Privacy

The player stores preferences, playback positions, bookmarks and screenshots locally. It has no project analytics or automatic media uploads. Automatic update checks contact the GitHub Releases API at startup and every six hours. They can be disabled under **Ayarlar → Güncellemeler**. Downloads require a click and are checked against the size and digest in GitHub's release metadata. Neither check sends media paths or playback history. User-requested network playback can contact media hosts through mpv. Build-time downloads and timestamp requests are separate from playback. See [local data and removal](../README.en.md#remove-or-update).

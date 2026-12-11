# Tailcat, EarTrumpet and Kakoune icons

These three IDs are present in the catalog. The upstream sources are pinned in `site/icons.json`; its `sha256` values hash the downloaded source bytes, not the rendered PNGs.

- Tailcat: [README](https://github.com/tailscale/tailcat/blob/46d5d0656e42a4a46ce9779c8ed298ce877a9b00/README.md) labels its cat image Tailcat. Source SHA-256 `2ae0cb2b6bd138f1c386dcb3ed19a71411c965e7e3af42853d0b6e7719d88a6c`; PNG SHA-256 `9a3b765bec7a158f51db4d15c702a85f1471e7263438780d279d079f5122d10f`.
- EarTrumpet: [package metadata](https://github.com/File-New-Project/EarTrumpet/blob/00aaa164e9a2c7c3dffbabe7c6dfc2d286f23c39/.chocolatey/eartrumpet.nuspec) identifies `.chocolatey/logo.png` as its icon. Source SHA-256 `18e2adb6b9d119821156294695067c35db159c552c9dd3f14ada489eab204d35`; PNG SHA-256 `43e55074176b2b53e8bbf6b72b1a7397c3e5440a44df09cef948aa93c9ba8142`.
- Kakoune: [README](https://github.com/mawww/kakoune/blob/45992271e91a4ba7b1b1826953259327c782ff6c/README.asciidoc) identifies its logo. Source SVG SHA-256 `2718481268e21ab8ac69aac0d6c5f501fccd8c73489bdc63c8fb3f9c6d6e2ff5`; PNG SHA-256 `f21dc7a7c7f56ef52dab91fff4700975ffbacb5e74d2423ea0b57f0f9bd8ae35`.

On 2026-12-11, fresh fetches of the pinned sources matched these source hashes. `site/fetch_icons.py` rendered each inside its network-isolated sandbox; SVG decoding uses librsvg and ffmpeg scales and pads to 48px RGBA PNG. Each result matched the committed PNG byte for byte. The icons were inspected on white. The site build and verification passed.

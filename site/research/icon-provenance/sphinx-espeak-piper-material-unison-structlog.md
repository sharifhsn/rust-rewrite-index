# Project icon provenance

All six IDs occur in the catalog. `site/icons.json` records SHA-256 of the downloaded source bytes. Pinned source URLs and the PNG hashes are below. On 2026-12-11 each source was fetched again and the result of `site/fetch_icons.py` matched the committed PNG byte for byte. The network-isolated renderer uses librsvg for SVG input and ffmpeg to scale and pad 48px RGBA PNGs. The rendered marks were inspected on white.

| ID | Source | Source SHA-256 | PNG SHA-256 |
|---|---|---|---|
| sphinx-doc | https://raw.githubusercontent.com/sphinx-doc/sphinx/456bf308c6fdf530a7f3e03098462470381bca93/doc/_static/favicon.svg | `89694efc24baaf313b6df817eef70d9b0588f562c4a44997c0542b4f5d1a04d2` | `407f69f0469491fe5f97b1bb34ee1fe603e16c19412aabf5e3d3b1e3fa29f7e7` |
| espeak-ng | https://raw.githubusercontent.com/espeak-ng/espeak-ng/5790a03d44774e3dcc7f6c4bff81ed2e663cece4/android/icons/launcher.svg | `191a712a8b0348e875daf7a860555960446f0281363beef5f98d75ebc6483d9a` | `390dded3fc36935683142b0d94f9c66fcea4749934724626c5de8aef01b1c20f` |
| piper-tts | https://raw.githubusercontent.com/OHF-Voice/piper1-gpl/f75591b90419460f8ae6414389ebe313b6cfbe73/etc/logo.png | `4e19189de654bd9652527ac198e4c050feba94731d1f45b9eb77c826302baf53` | `2f119209b7babe14235ea51d3c93e2c807180c77fb606ae6a1dce5c55554bd30` |
| material-maker | https://raw.githubusercontent.com/RodZill4/material-maker/8ab66fa760e241a125cfcacf54a204778d349f51/icon.png | `72ee1a0fc59b798b8849eb9bd0cb7b67fd9ee3ff41645f90c2ca98168f3619ef` | `979210a5f0f9d15cffb673e2415dcbbc95e6569425288f25e6910ac9dcde22f8` |
| unison-sync | https://raw.githubusercontent.com/bcpierce00/unison/db03512085ca3b36b744fea741be80988631e402/icons/U.svg | `8bd95ac503da245b5db78c265d9d8da24e004da96f357fa40fb7008066260d26` | `b2d70da5ef0cf4af49ad6fb3b7669290236445430a0c688e398653b1561ddb72` |
| structlog | https://raw.githubusercontent.com/hynek/structlog/41cbe4d57059553215429c03c0b879a4a1c0cdef/docs/_static/structlog_logo.svg | `d2a2760e9b2bc66a5c96acc8b63952e85334d1f04e0bfa81923513d1fceb017c` | `8ee4de099720aeff843802d46be88d213cb3833f3b63d65a31f1c80207da92d4` |

Sphinx documentation links its favicon. eSpeak NG supplies its Android launcher artwork. Piper’s README labels its logo. Material Maker supplies its application icon. Unison supplies its application icon; structlog’s README displays its logo. These marks are project-specific sources, not organization avatars.

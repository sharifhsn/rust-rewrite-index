# Birday and BRL-CAD icons

Both IDs occur in the catalog. On 2026-12-11 pinned source hashes matched the index and fresh sandboxed `site/fetch_icons.py` outputs matched the committed 48px PNGs byte for byte. The renderer uses ffmpeg to scale and pad RGBA PNGs. Both marks were inspected on white.

| ID | Pinned source | Source SHA-256 | PNG SHA-256 |
|---|---|---|---|
| birday | https://raw.githubusercontent.com/m-i-n-a-r/birday/7b7f8df0c4bf0618d54bca20527445b79be839af/app/src/main/ic_launcher-playstore.png | `1e4b2f52570621ea66e8ce24891817c702bf9e5c8f9e55f6c6dc22be511d14e4` | `8ab8fcbb66cbc2a5020d498793ecd4a842f84b04f9c8965af0eeecc0351f92d6` |
| brl-cad | https://raw.githubusercontent.com/BRL-CAD/brlcad/e3b08f7475d84d0f92869e2f25f7593336e8220a/misc/debian/icons/128x128/brlcad.png | `17b57b58d858dc633bec2421a78f95b026ab807c6129b9f65de63cda1dbbd04b` | `5b8e6b71e2f4b7e1231ec7def6a53a483c0e55389c48d664cf7b31dd418503f5` |

Birday provides its Android Play Store launcher artwork in its application source. BRL-CAD provides its project icon in its Debian packaging assets.

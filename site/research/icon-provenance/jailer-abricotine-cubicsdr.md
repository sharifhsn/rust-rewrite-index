# Jailer, Abricotine and CubicSDR icons

All three IDs occur in the catalog. On 2026-12-11, pinned sources were fetched again: source SHA-256 values matched `site/icons.json`, and sandboxed `site/fetch_icons.py` output matched the committed 48px PNGs byte for byte. SVG is decoded by librsvg; ffmpeg scales and pads images to RGBA PNG. All three were inspected on white.

| ID | Pinned source | Source SHA-256 | PNG SHA-256 |
|---|---|---|---|
| jailer-db | https://raw.githubusercontent.com/Wisser/Jailer/c05e49c3b44eca8dfdb77ee8a82644f8a09af1c8/docs/favicon.ico | `dbafdb12e388121c6b5d625dd00d5871b9aeef8990fd74007cdfbcf06d42add6` | `32c383018f55ceadb3d439e556e13f8813398a766db56d4dad166bf597e2bf50` |
| abricotine | https://raw.githubusercontent.com/brrd/abricotine/c0afd7a01c2d49582a4fd4a33fd21f7162c4af17/icons/abricotine.svg | `e52b989c0cd62d6d9563d031600d1c8e9d60597de11f61d140f0bf288f8df739` | `f5881920e0d429af6570b790fe7d4b9120853b8ba18d66daef5659bf0a80146e` |
| cubicsdr | https://raw.githubusercontent.com/cjcliffe/CubicSDR/7fc2fbe586e0508405cfd8325aa69b70b3cbe033/icon/CubicSDR.ico | `5f9ddf74aa6d5b8059e194bc58937dbf94d1e338b401b17be656f9ea1e0d066c` | `ce9ad19c0529f9862f1144dd31681c3e9da39528c365804daa8709548e1ea1bc` |

[Jailer’s documentation](https://wisser.github.io/Jailer/) links its favicon and displays the matching logo. [Abricotine’s package metadata](https://github.com/brrd/abricotine/blob/c0afd7a01c2d49582a4fd4a33fd21f7162c4af17/package.json) identifies its project icon directory. CubicSDR provides its application icon in its own repository.

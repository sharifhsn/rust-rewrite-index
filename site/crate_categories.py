"""Crate groups for the statistics page, after the categories on blessed.rs.

Each entry is (label, crates): a rewrite counts for the label when it depends
on any of the crates. The first crate names the entry's page.
"""
CATEGORIES = [
    ('GUI', [
        ('egui', ['egui', 'eframe']), ('iced', ['iced']), ('slint', ['slint']),
        ('gtk-rs', ['gtk4', 'gtk']), ('relm4', ['relm4']), ('tauri', ['tauri']),
        ('dioxus', ['dioxus']), ('leptos', ['leptos']), ('druid', ['druid']),
        ('xilem', ['xilem']), ('fltk', ['fltk']), ('makepad', ['makepad-widgets']),
        ('gpui', ['gpui']), ('floem', ['floem']), ('vizia', ['vizia']), ('cosmic', ['libcosmic']),
    ]),
    ('Windowing and graphics', [
        ('winit', ['winit']), ('wgpu', ['wgpu']), ('glow', ['glow']), ('sdl2', ['sdl2']),
        ('minifb', ['minifb']), ('softbuffer', ['softbuffer']), ('bevy', ['bevy']),
        ('macroquad', ['macroquad']), ('image', ['image']), ('tiny-skia', ['tiny-skia']),
    ]),
    ('TUI', [
        ('ratatui', ['ratatui']), ('tui', ['tui']), ('crossterm', ['crossterm']),
        ('termion', ['termion']), ('cursive', ['cursive']),
    ]),
    ('Terminal output', [
        ('indicatif', ['indicatif']), ('colored', ['colored']), ('owo-colors', ['owo-colors']),
        ('console', ['console']), ('termcolor', ['termcolor']), ('nu-ansi-term', ['nu-ansi-term']),
    ]),
    ('Web servers', [
        ('axum', ['axum']), ('actix-web', ['actix-web']), ('rocket', ['rocket']), ('warp', ['warp']),
        ('poem', ['poem']), ('salvo', ['salvo']), ('tide', ['tide']), ('hyper', ['hyper']),
    ]),
    ('Async runtimes', [
        ('tokio', ['tokio']), ('async-std', ['async-std']), ('smol', ['smol']),
        ('glommio', ['glommio']), ('monoio', ['monoio']), ('futures', ['futures']),
    ]),
    ('HTTP clients', [
        ('reqwest', ['reqwest']), ('ureq', ['ureq']), ('hyper-util', ['hyper-util']),
        ('isahc', ['isahc']), ('surf', ['surf']), ('curl', ['curl']), ('attohttpc', ['attohttpc']),
    ]),
    ('CLI parsing', [
        ('clap', ['clap']), ('structopt', ['structopt']), ('argh', ['argh']),
        ('pico-args', ['pico-args']), ('lexopt', ['lexopt']), ('bpaf', ['bpaf']), ('gumdrop', ['gumdrop']),
    ]),
    ('Serialization', [
        ('serde', ['serde']), ('serde_json', ['serde_json']), ('toml', ['toml']),
        ('serde_yaml', ['serde_yaml', 'serde_yml', 'serde_norway']), ('bincode', ['bincode']),
        ('postcard', ['postcard']), ('rmp-serde', ['rmp-serde']), ('ciborium', ['ciborium']),
        ('quick-xml', ['quick-xml']), ('prost', ['prost']),
    ]),
    ('Error handling', [
        ('anyhow', ['anyhow']), ('thiserror', ['thiserror']), ('eyre', ['eyre']),
        ('color-eyre', ['color-eyre']), ('snafu', ['snafu']), ('miette', ['miette']),
        ('error-stack', ['error-stack']),
    ]),
    ('Logging', [
        ('log', ['log']), ('tracing', ['tracing']), ('env_logger', ['env_logger']),
        ('tracing-subscriber', ['tracing-subscriber']), ('simplelog', ['simplelog']),
        ('fern', ['fern']), ('slog', ['slog']), ('flexi_logger', ['flexi_logger']),
    ]),
    ('Databases', [
        ('sqlx', ['sqlx']), ('diesel', ['diesel']), ('rusqlite', ['rusqlite']),
        ('sea-orm', ['sea-orm']), ('redb', ['redb']), ('sled', ['sled']), ('rocksdb', ['rocksdb']),
        ('postgres', ['postgres', 'tokio-postgres']), ('redis', ['redis']),
    ]),
    ('Date and time', [('chrono', ['chrono']), ('time', ['time']), ('jiff', ['jiff'])]),
    ('Text and regex', [
        ('regex', ['regex']), ('fancy-regex', ['fancy-regex']), ('aho-corasick', ['aho-corasick']),
        ('memchr', ['memchr']), ('unicode-width', ['unicode-width']),
    ]),
    ('Concurrency', [
        ('rayon', ['rayon']), ('crossbeam', ['crossbeam', 'crossbeam-channel']),
        ('parking_lot', ['parking_lot']), ('dashmap', ['dashmap']), ('flume', ['flume']),
        ('once_cell', ['once_cell']),
    ]),
    ('Random numbers', [('rand', ['rand']), ('fastrand', ['fastrand'])]),
    ('Cryptography and TLS', [
        ('rustls', ['rustls']), ('openssl', ['openssl']), ('native-tls', ['native-tls']),
        ('ring', ['ring']), ('aws-lc-rs', ['aws-lc-rs']), ('sha2', ['sha2']),
    ]),
    ('Compression and archives', [
        ('flate2', ['flate2']), ('zstd', ['zstd']), ('zip', ['zip']), ('tar', ['tar']),
        ('brotli', ['brotli']), ('lz4_flex', ['lz4_flex']), ('xz2', ['xz2']),
    ]),
    ('Testing and benchmarks', [
        ('tempfile', ['tempfile']), ('criterion', ['criterion']), ('proptest', ['proptest']),
        ('insta', ['insta']), ('pretty_assertions', ['pretty_assertions']), ('quickcheck', ['quickcheck']),
        ('rstest', ['rstest']), ('divan', ['divan']),
    ]),
    ('System and FFI', [
        ('libc', ['libc']), ('nix', ['nix']), ('rustix', ['rustix']),
        ('windows-sys', ['windows-sys']), ('windows', ['windows']), ('cc', ['cc']), ('bindgen', ['bindgen']),
    ]),
]

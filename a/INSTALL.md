# Obscura 0.2.7 — local install

Obscura is a lightweight headless browser (JS/V8 + CSS rendering) with a CLI
(`fetch`, `scrape`, `serve` CDP server, `mcp` server).

## Why this layout

The shipped binaries are **glibc/aarch64** ELF files, but this machine is
Alpine/musl (glibc 2.41 runtime is not installed system-wide). Running them
through the musl loader fails with:

    Error relocating obscura: __res_init: symbol not found
    Error relocating obscura: mallopt: symbol not found

So a private glibc runtime is bundled next to the binaries and each binary's
ELF interpreter is repointed at it (no system-wide glibc, no `/lib` changes).

## Layout

    /opt/obscura/bin/obscura          CLI (bullt from crates/obscura-cli)
    /opt/obscura/bin/obscura-worker   per-worker process used by `serve --workers N`
    /opt/obscura/lib/ld-linux-aarch64.so.1   glibc 2.41 loader
    /opt/obscura/lib/libc.so.6, libm.so.6, libpthread.so.0, libdl.so.2,
    /opt/obscura/lib/libresolv.so.2, librt.so.1, libmvec.so.1, libgcc_s.so.1

Both binaries were patched with:

    patchelf --set-interpreter /opt/obscura/lib/ld-linux-aarch64.so.1 \
             --set-rpath '$ORIGIN/../lib'

`/usr/local/bin/obscura` -> `/opt/obscura/bin/obscura`.

The interpreter/rpath patch is what makes `obscura serve --workers N` work:
obscura re-executes its own `/proc/self/exe` for workers, so the binary must
run natively (wrapping it in a `ld.so --library-path ...` shell wrapper breaks
worker startup with `serve: error while loading shared libraries: serve`).

## Verified

    obscura --version                              -> obscura 0.2.7
    obscura fetch https://example.com --dump text   -> page text
    obscura scrape https://example.com              -> JSON result
    obscura fetch <url> --screenshot shot.png       -> PNG
    obscura serve --port 9334 --workers 2           -> CDP /json/version = Chrome/145.0.0.0, Protocol 1.3
    obscura mcp (stdio)                             -> initialize + tools/list OK

## Notes / limits

* `--allow-private-network` (or `OBSCURA_ALLOW_PRIVATE_NETWORK=1`) is required
  for `http://localhost` / RFC1918 targets.
* Rendering is self-contained: fonts are embedded in the build and system
  fonts are **not** scanned, so CJK text in screenshots renders as tofu.
  `--font-dir` exists only on `obscura mcp`.
* `serve` exposes CDP; set `OBSCURA_CDP_TOKEN` (>=32 bytes) when binding
  anywhere other than loopback. Same for `OBSCURA_MCP_TOKEN` with `mcp --http`.
* Original, unpatched binaries + tarball remain in /workspace for reference.

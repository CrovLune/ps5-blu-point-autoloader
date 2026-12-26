# Third-party notices and provenance

This repository combines the PS5 DHCPv6 blu-point research exploit with a
boot-time autoloader wrapper. Upstream research code and binaries retain their
own authorship and licenses; nothing here grants rights to third-party
components beyond what their owners provide.

## Components

- **PS5 blu-point exploit chain** — based on the public
  [`Gl0ttis/ps5-blu-point`](https://github.com/Gl0ttis/ps5-blu-point) research
  project by Gl0ttis and contributors (DHCPv6 OOB read, DNS stack overflow,
  NetPool unsafe unlink, KASLR leak and ROP chain). The upstream repository did
  not declare an SPDX license at the time this notice was written; treat that
  code as research material and respect the upstream authors' terms. No Sony
  firmware binaries are included in this repository.
- **Relapse / AIO multi-wait UAF, kernel R/W and workarea techniques** —
  ufm42 (`wobkot` and `kexp` projects, MIT licensed where declared) and
  additional Relapse fixes/offsets from Singh2996 and testing/domain knowledge
  from Dr.Yenyen.
- **`ps5-blu-point/external/wobkot-elfldr.elf`** — ELF loader binary derived
  from the PS5 payload-dev elfldr / wobkot ecosystem. Upstream elfldr is
  GPL-3.0; source and license are available at
  <https://github.com/ps5-payload-dev/elfldr> and
  <https://github.com/ufm42/wobkot>.
- **`ps5-blu-point/external/wobkot-kexp.bin`** — kexp payload from ufm42's
  kexp project (MIT). Source: <https://github.com/ufm42/kexp>.
- **`autoloader.elf`** — unified autoloader from itsPLK's
  `ps5-unified-autoloader` project (GPL-3.0). Source:
  <https://github.com/itsPLK/ps5-unified-autoloader>.
- **`ps5-blu-point/external/post_esc.bin` and
  `post_return_repair.bin`** — compiled from the C sources in the same
  directory (`post_esc.c`, `post_return_repair.c`) as part of this repository.
- **Autoloader projects by itsPLK** — [`ps5-unified-autoloader`](https://github.com/itsPLK/ps5-unified-autoloader)
  (GPL-3.0, source of `autoloader.elf`) and
  [`ps5-y2jb-autoloader`](https://github.com/itsPLK/ps5-y2jb-autoloader)
  (GPL-3.0, autoload workflow and `autoload.txt` format convention).
- **Diagnostic collector / wrapper scripts** (`blu_autoload.py`,
  `scripts/collect_logs.py`, Docker files, tests) — added for this autoloader
  repository by Darkatek7.
- **Configuration hardening ideas** — environment-first defaults, EUI-64
  link-local derivation from `PS5_MAC`, and exit-code-2 configuration
  validation were contributed/inspired by NotUncleBob (MergeConflict) in
  [PR #2](https://github.com/Darkatek7/ps5-blu-point-autoloader/pull/2)
  (`refactor/env-driven-config`) and adapted to the current tree.

## Firmware binaries

`libSceNet.sprx`, `libSceLibcInternal.sprx`, `libkernel.sprx` and memory dumps
are Sony proprietary binaries. They are **not shipped** in this repository.
Place your own legally obtained dumps under
`ps5-blu-point/firmware/<version>/` if you want to run the NID/byte/emulator
verification tiers locally; that directory is git-ignored.

## License

No single license is asserted over all files because upstream components carry
different or no explicit licenses. Third-party binaries remain under their
respective upstream licenses; see the links above. If you redistribute this
repository or a Docker image built from it, review those upstream terms and
provide corresponding source where required (notably GPL-3.0 components).

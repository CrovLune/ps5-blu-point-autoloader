# Security policy

This repository is a security research / homebrew tool for PlayStation 5
consoles. It is intended for **consoles you own or are explicitly authorized to
test**. Do not use it against devices or networks without permission.

## Supported versions

The exploit chain is patched in PS5 system software 14.42 and later. The offset
tables cover 2.00–13.60 (full chain) plus 14.00 SCENET-only userland offsets.
13.00 is the configuration end-to-end verified with this autoloader wrapper.

## Reporting issues

- **Exploit / compatibility bugs:** use the GitHub issue templates and attach the
  anonymized report from `python3 scripts/collect_logs.py --iface <iface>
  --target-ip <ip> --firmware <version>`. The collector replaces IPs, MACs and
  obvious secrets with placeholders by default; do not post `--raw` reports
  publicly.
- **Accidental secret exposure:** if you find credentials or private data in
  the repository history, contact the maintainer privately instead of opening
  a public issue.

## Scope / legal

Sony firmware files and third-party payload binaries remain subject to their
own copyright/licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
No warranty is provided; use at your own risk and keep a way to power-cycle
your console.

# Contributing

Thanks for testing and improving the autoloader.

## Quick checks before opening a PR

```bash
python3 -m compileall -q blu_autoload.py webui.py ps5-blu-point scripts tests
python3 -m unittest discover -s tests -v
python3 ps5-blu-point/tools/verify.py -t chain
```

The last command validates chain construction and size budgets for all 56 full
firmware versions without needing proprietary firmware dumps.

## Bug reports and firmware results

1. Run the diagnostic collector on the host:

   ```bash
   python3 scripts/collect_logs.py --iface <iface> --target-ip <ps5-ip> --firmware <fw>
   ```

2. Attach the generated `ps5-autoload-report-*.md` to the issue. It anonymizes
   IPv4/IPv6 addresses, MAC addresses and obvious secrets by default.
3. Mention whether the failing boot was a cold boot, rest-mode wake, or manual
   run, and how many boots failed.

## Firmware support

Full offset tables live in `ps5-blu-point/offsets.py` and
`ps5-blu-point/chains/relapse_offsets.py`. If you add or correct a firmware
version:

- keep the existing table structure;
- run `tools/verify.py -t chain` (and NID/byte/emu locally with your own dumps
  if available);
- open a firmware-support issue with your hardware result (works/fails + stage).

## Pull requests

- Keep changes focused; do not commit firmware dumps, personal logs, `.env`
  files, or generated diagnostic reports.
- Update README/tests when behavior or configuration changes.

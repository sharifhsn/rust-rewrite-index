# The merger

`merge.py` runs on the owner's machine every two minutes (`riir-bot.timer`). It checks, merges and deploys pull requests, so the repository needs no CI. See the docstring in `merge.py` for the three lanes.

Install:

```bash
git clone https://github.com/sharifhsn/rust-rewrite-index ~/.cache/riir-bot/main
cp bot/riir-bot.service bot/riir-bot.timer ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now riir-bot.timer
```

Run once by hand with `python3 bot/merge.py --dry-run`, or `--pr N` for one pull request. Each run appends to `~/.local/state/riir-bot/runs.jsonl`.

It needs `gh` signed in with merge rights, `bwrap` for the sandbox, `claude` for reviews and `deploy-site` for the deploy.

Test of the owner lane.

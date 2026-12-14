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

Effort reports from the site's report form arrive as issues labelled `effort`, filed by the feedback Worker as `sharifhsn`. Test that lane offline with a fixture and a scratch checkout: `RIIR_BOT_CLONE=DIR RIIR_BOT_STATE=DIR RIIR_BOT_INDEX=site/dist/report-index.json python3 bot/merge.py --dry-run --issues issues.json`.

### Site reports

The owner process checks the reporter, label, public repository, canonical name and existing relationships. It saves a bounded evidence packet under the merger state directory in `intake/pending/`. The existing isolated Luna review timer consumes one packet per eligible slot, alternating with package discovery. The issue stays open until a result arrives. The reviewer has no repository tools or GitHub credentials. The reviewer sees text from public sources and the reporter's optional hint.

Results in `intake/results/` must identify a supported relationship. An automatic match must point to a candidate in the catalog and a literal passage in the original evidence. Rust-native requires explicit selection. Conflicting, incomplete and unsupported reports go to `needs-review`. An unavailable reviewer leaves the report pending for up to a day. The sandbox checks the generated contribution files, repository snapshots and optional matching organization icon. A racing push requires a fresh check. Closing the issue follows a successful deploy.

Run `python3 bot/test_intake.py` for synthetic checks without external requests. A dry run on a new issue can read public GitHub data but never queues a review.

### Finding a missing original

An Automatic issue can omit the original repository. The intake checks first-party attribution, including Markdown links and references. A linked public repository can become a new project after review. A name alone cannot create one.

For an unindexed name the resolver may read one root commit and its README, search up to ten matching repositories including forks, and compare top-level Git object IDs in one batched request. This fallback is limited to histories of at most 10,000 commits. A single match must share a source directory and independent supporting content. Ambiguous or unsupported identities go to a maintainer. No submitted code is executed.

The queue stores the historical passage and revision when they establish the original. The processor rechecks the repository identity and current catalog before committing. The reviewer still has to establish the relationship and scope. Matching historical source does not prove present-day compatibility.

Run `python3 -m unittest discover -s bot` for the offline issue intake and upstream resolver checks.

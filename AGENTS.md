# Working in this repository

Many people and coding agents work here at the same time. These rules keep their pull requests from colliding.

## Two kinds of work

1. **Submitting a Rust rewrite.** Add one file in `contributions/`. Follow [CONTRIBUTING.md](CONTRIBUTING.md) and [`site/AGENT-PROMPT.md`](site/AGENT-PROMPT.md).
2. **Improving the site.** Pick an open issue labelled `feedback` or `site`. Reader feedback from the site arrives as `feedback` issues: each one names the page, the element and the reader's comment.

## Claim before you start

- **Rewrite:** run `python3 site/claims.py PROJECT_ID`. If another open pull request covers the same project, choose a different goal or project. Then open your pull request as a draft as soon as your repository exists. The draft is your claim.
- **Issue:** read the issue's comments. If nobody has claimed it, comment `Taking this` and open a draft pull request that links it with `Fixes #N`. Leave issues alone that someone claimed in the last 48 hours.

## One pull request, one concern

- A submission pull request changes exactly one file in `contributions/`.
- A site pull request fixes one issue. Don't mix data edits, code changes and reformatting.
- Never edit another contributor's file in `contributions/`.
- Never commit `site/dist/`, caches or local paths.
- Keep diffs minimal in `site/*.json` and `site/research/*.json`. Change the records you mean to change, and never re-sort or reformat a whole file.
- Rebase on `main` before marking the pull request ready.

## Before you mark it ready

```bash
python3 site/build.py && python3 site/verify.py
python3 site/check_contribution.py contributions/YOUR-FILE.json   # submissions; needs gh
```

The same checks run on every pull request.

## Writing for the site

Readers want to know whether a Rust rewrite exists, how far it got and where it lives. Write for them:

- Say what the reader needs and nothing about how the index was made. No research notes, check dates, process explanations or tool names.
- No badges, pills, counters or labels for normal states. Show a state only when it is exceptional, like `archived`.
- Plain verbs and nouns. No marketing words, no emoji, and no sentence that repeats the button beside it.
- Separate content with spacing and headings, not with nested boxes.
- State scope exactly. "Implements ls, cat and wc; sort is missing" beats "a fast, modern coreutils".

## Tools

`.mcp.json` connects the GitHub MCP server, so agents can read issues, claim them and open pull requests. It needs a `GITHUB_TOKEN` in the environment. Without it, the `gh` CLI does the same:

```bash
gh issue list --label feedback --state open
gh pr list --state open --search "PROJECT_ID in:title"
```

# Profile statistics

The profile cards are generated from the GitHub REST API by `scripts/update_stats.py`. The generator uses Python's standard library only.

## Definitions

- **Public repositories:** repositories owned by `muhammadjon-merzaqulov`, excluding forks. Archived originals are included.
- **Stars received / forks received:** sums of GitHub's stargazer and fork counts across those repositories.
- **Pull requests opened / issues opened:** all-time GitHub Search results for `is:public author:muhammadjon-merzaqulov`, filtered to PRs or issues.
- **Pull requests reviewed:** distinct public PRs matching `reviewed-by:muhammadjon-merzaqulov`; multiple reviews on the same PR count once.
- **Language distribution:** number of owned original public repositories whose primary language is identified by GitHub. Repositories without a primary language are excluded from this chart's denominator. This is not a code-byte or skill ranking.
- **Timestamp:** collection time in UTC. Search indexing may lag recent activity.

These cards do not replace GitHub's native contribution calendar or achievement system. Public counts intentionally exclude private work.

## Refresh

The workflow runs daily at 03:23 UTC, on relevant pushes to main, or via **Actions → Refresh profile stats → Run workflow**. Scheduled runs can be delayed by GitHub and may be disabled after inactivity under GitHub's public-repository scheduling rules.

The refresh job uses the built-in repository `GITHUB_TOKEN`; no personal access token or new repository secret is required. Only the refresh job has contents-write permission. Pull-request checks run offline tests with contents-read permission.

The assets are committed by `github-actions[bot]`. Asset-only commits do not trigger another refresh. A failed collection exits without replacing the previous snapshot. Check the workflow result and snapshot timestamp if the data looks stale.

For local generation:

```bash
python3 scripts/update_stats.py
python3 -m unittest discover -s tests -v
```

Optionally set `GH_TOKEN` in your environment for a higher API rate limit. Never commit a token. Offline rendering is available with `--input PATH_TO_SNAPSHOT_JSON --output-dir OUTPUT_DIRECTORY`.

Files: `assets/github-stats.svg`, `assets/language-overview.svg`, and `assets/github-stats.json`.

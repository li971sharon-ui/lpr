# Platewise 2.1 | Safety operations

## Workstation access

Single-user mode opens directly without a password. Anyone who can reach the running local service can use the workspace. Use a dedicated workstation, lock the OS when away and stop Platewise when finished. Closing the browser alone leaves the service running. Old launch codes are inert.

Shared deployments use company directory authentication. Test permitted and denied roles, logout, TLS trust, duplicate user names and storage isolation before granting access.

## Handle a watchlist alert

Check pending alerts in the application at every shift change. Desktop notifications require browser and OS permission. A generic notification can be delayed, suppressed or repeated across devices. Failed attempts back off from 15 seconds to five minutes. Test the actual workstation with approved examples. A browser display event cannot prove that someone read the alert.

Inspect the original frame, country, visible characters and alternatives before recording a decision. Escalate ambiguous cases for a second review. A 70% match describes character coverage. It does not establish identity.

## Verify audit history

Use an approved Python 3.11 environment in the extracted Platewise source folder. Run against a consistent copy of the history.

```sh
python safety.py "/path/to/data/.jobs/audit.jsonl"
```

Store the resulting chain head, timestamp and record count in an independently protected location on a regular schedule. Compare the corresponding prefix against that trusted history during review. Investigate missing files, changed prefixes or verification errors. The local chain records selected actions and can be rewritten or truncated by someone with filesystem access. Keep independent platform logs.

## Preview retention offline

Set distinct periods with the data owner. Stop all processes that can access the data, including every web and worker replica. Coordinate with GitOps operators to prevent automatic restarts. Make an approved recoverable backup. These examples only preview eligibility. The 90-day value is illustrative.

```sh
python retention.py "/path/to/data" jobs --days 90
python retention.py "/path/to/data" training --days 90
python retention.py "/path/to/data" watchlist --days 90
```

Eligibility uses modification time. Jobs must be finished, stopped or failed with no pending alert decisions. Removing a job leaves the alphabet and watchlist in place. Training targets individual PNG examples. Watchlist maintenance empties an eligible list and clears alerts and review records across saved jobs. Preserve required evidence separately before authorizing that step.

Only after explicit approval, repeat the selected command with `--apply-offline` followed by its printed plan digest. This deletes data. The digest checks the selected location, settings, names, sizes and timestamps. It provides no signature or content guarantee. Review a fresh plan after changes. Recheck eligibility and inspect pending cleanup before restarting. Interrupted deletion can leave deleted.json markers or .trash- directories. Inspect uploads interrupted before the first checkpoint separately. Handle exported reports, audit history and backups under separate policies.

## Release approval

Review the [engineering assessment](Review.pdf). Obtain signed digests, software and model licensing review, dependency scanning and site acceptance. Verify native Windows installation, notifications, directory integration, shared storage failover and the private Jenkins, JFrog and Argo CD handoff in the target network.

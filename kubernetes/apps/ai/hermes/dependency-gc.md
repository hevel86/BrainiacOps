# Daily Hermes dependency collection

Plugin updates leave superseded Python environments on the 10 GiB claim. Hermes cron job `9d29dce27aa4` runs `scripts/dependency-gc.sh` at 04:15 America/New_York using the gateway's own UID, without inference or external delivery. `hermes pm gc` uses native reference and lease checks and the default 24-hour grace for finished dependency environments. This is not a general cache purge. Plugin updates and PVC size are unchanged.

This is application state on /opt/data, not an Argo-managed CronJob. On a fresh volume only, install the accompanying script as `/opt/data/scripts/dependency-gc.sh` owned by hermes and check `hermes cron list` for duplicates before recreating as the hermes user with HOME and HERMES_HOME set to /opt/data:

    hermes cron create '15 4 * * *' --name 'Daily Hermes dependency GC' --timezone America/New_York --script dependency-gc.sh --no-agent --deliver local --catch-up on --jitter-seconds 0

Verify with `hermes cron run ID`, `hermes cron runs ID` and `df -h /opt/data`. Zero eligible generations is a successful no-op. To stop, use `hermes cron pause ID`; resume with `hermes cron resume ID`. Use the new ID after recreation. Collection cannot undelete old builds; dependencies can be rebuilt from the installed plugins.

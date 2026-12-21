# RomM 3DS pilot

Keep standalone Azahar and `azahar-config` intact. Webstation starts with a separate profile, not a copy of existing saves. Its upstream image uses the LinuxServer Selkies base by exception.

1. After approval and publication, sync only `default/romm-streaming` (BitwardenSecret). Require `SuccessfulSync=True` for the updated mapping. Never log secret values. RomM imports `STREAMING_BROKER_SECRET` via an explicit key reference (not the shared MariaDB Secret); Webstation references just that key as `BROKER_SECRET`.
2. With rollout approval, sync the Webstation PVC, Deployment, Service and Tailscale Ingress. Verify the actual HTTPS hostname matches the configured host, tailnet-only access, no unauthenticated desktop, and Intel rendering and encoding. Check for software fallback. Do not expose the broker publicly.
3. Back up the current RomM config before syncing the initial config map and performing an approved RomM rollout. Its init container overwrites config.yml on pod creation. Both processes must restart after a broker key rotation.
4. Test a 3DS game through RomM with controller input. Save in game, exit and reopen under the same account. Verify existing progress separately before considering standalone retirement. Never mount the standalone profile as the broker workspace.

Rollback: end active sessions, restore previous RomM config and restart RomM under approval, remove pilot ingress and workload, then remove only the added mapping. Retain both config PVCs and all saves. Use standalone Azahar while troubleshooting.

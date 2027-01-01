# Hermes storage layout

The PVC root belongs to Kubernetes permission management. Only the first init
container sees it. Setup and the gateway mount `hermes-home` at `/opt/data`.
Do not relax app permissions or remove fsGroup. `OnRootMismatch` can still
recurse on restore or if the root loses GID 1000, setgid, or owner/group rwx.
A one-time sign-in may be needed after the first transition. Root matching
prevents one source of rotation; it does not prevent deliberate sign-out.

## First rollout from the flat layout

Use a separate trusted admin session, not the Hermes process being stopped.
Keep the Argo application manual, Recreate, one replica and a single writer.
Do not sync just the Deployment. Review the diff at the merged revision:
only the scripts ConfigMap and Deployment should differ. Block competing syncs.

1. Record the prior Git revision, PVC/PV binding, healthy replicas, latest
   completed backup, active profile, and a known conversation. Preserve the PVC.
2. Stop new work. Scale default/hermes to zero and wait for the old pod to exit.
   Confirm no other pod uses hermes-data-pvc-lh. Take a Longhorn recovery point
   while quiescent; record its ID and verify readiness against this volume.
   If unavailable, restore the old replica count before proceeding further.
3. Sync the scripts ConfigMap then the Deployment from the same approved
   revision without pruning. The rendered replica count is one. Fresh claims
   create a private directory. A recognized flat home moves by same-filesystem
   renames, including dotfiles and SQLite sidecars. Only lost+found stays at root.
   The initializer creates `.hermes-migration-v1` before `.hermes-migrating`
   and removes it after publishing `hermes-home`. Retries check the marker
   against the original top-level names and inodes. Preserve both paths.
4. Verify both init containers exit successfully, rollout and Argo health, private
   home mode 0700, expected config and database, existing conversations, skills,
   integration mounts and authenticated Webapp access. Inspect only metadata for
   credentials. Log in once if required. Record session-token inode and mtime.
5. With approval, replace the pod twice, one at a time. Wait for readiness and
   successful authenticated Desktop requests each time. Compare inode/mtime and
   audit events; verify no renewed sign-in prompt. Do not log cookie values.

## Gitea administration credential

Keep administrative access separate from the routine issues client. Only the main
Hermes container mounts the optional read-only token file at
`/var/run/secrets/hermes-gitea-admin/token`. This is standing administrative
access for processes in that container; file permissions do not limit API scope.
Never log the token, copy it to consumers, or use it in scheduled sync jobs.

Sync only `BitwardenSecret/hermes-gitea-admin` first and verify a fresh
`SuccessfulSync=True`. After separate rollout approval, sync the Deployment,
verify readiness, then check the expected `hermes-admin` identity and an
admin-only read over verified HTTPS without logging credentials or user lists.
If identity or rights differ, stop. For emergency revocation invalidate the token
in Gitea first. To retire access, remove the mount and volume, verify rollout,
then remove the dedicated mapping and confirm cleanup. Preserve the issues client.

## Minecraft launcher version check

`hermes-minecraft` maps one Bitwarden item to `id_ed25519`. Sync the
BitwardenSecret alone first and confirm `SuccessfulSync=True`. The optional
read-only directory `/var/run/secrets/hermes-minecraft` keeps the gateway
available if the key is missing. The projected key is root-owned, mode 0440,
readable via fsGroup 1000. Do not copy it to the persistent home.

All profiles share this runtime. Enforce version-only access on the client
using a dedicated restricted key and forced Prism version command, no shell
or forwarding. Verify the pinned host and public fingerprint before use.
After separate approval for the single-pod Recreate rollout, confirm both
an inventory request and an unrelated identity request return only the Prism
version. If either fails, stop. Rotate through Bitwarden and verify projection
and the new public fingerprint. Revoke the client authorization first, then
remove the mount and volume, roll out, and retire the mapping and item.

## Recovery

If the scripts or initializer fail, stop and inspect before retrying. A failed
mount or unexpected layout is not a reason to create a blank home. **Never
roll back the manifest alone after any move.** Stop all writers first. If
needed preserve a recovery copy of post-cutover changes. With an exclusive
maintenance mount, reverse the renames from either `hermes-home` or a verified
partial `.hermes-migrating` directory to the PVC root, including hidden entries.
Never merge an unmarked stage or fabricate a missing or damaged marker. Refuse
symlinks as source directories and any destination collisions; never overwrite.
Remove the empty directory and any verified migration marker only after
checking the restored flat layout. If integrity is uncertain,
restore the verified pre-cutover backup to a separate claim and verify it before
changing bindings. Restore the matching pre-change manifests via Git and sync
without pruning. Check the original state and login before resuming traffic.

Run `python3 tests/test_volume.py -v` here for disposable filesystem tests.

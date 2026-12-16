# Bootstrap and recover Argo CD

Run from the repo root with an administrator's kubeconfig. Select and check the intended context before any write. For the existing BrainiacOps cluster, verify the `kube-system` UID against your trusted record; a rebuilt cluster will have a new UID.

```bash
kubectl config current-context
kubectl get namespace kube-system -o jsonpath='{.metadata.uid}{"\n"}'
```

## Fresh cluster only

```bash
kubectl apply -f kubernetes/bootstrap/argocd-namespace.yaml
kubectl apply --server-side -k kubernetes/bootstrap/argocd-install
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=5m
kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=5m
kubectl -n argocd rollout status deployment/argocd-server --timeout=5m
```

The overlay downloads a version-pinned upstream HA manifest and applies the local Redis HAProxy rolling-update patch. Keep server-side apply for the large CRDs. Do not add `--force-conflicts` without reviewing ownership. Bootstrap the self-management Application below, then seed `infrastructure-app.yaml` and the desired `apps-app.yaml`, `apps-external-app.yaml`, `apps-ai-app.yaml` and `games-app.yaml` individually with `kubectl apply -f kubernetes/bootstrap/<file>`.

## One-time adoption (existing or fresh installation)

After merge, use a reviewed checkout of `master`. **On an existing cluster skip the fresh install.** Ensure you have working independent administrator access, a known-good installation revision, and a protected backup of live configuration and credentials outside Git. Never paste Secret diffs into chat or CI.

```bash
kubectl apply --dry-run=server -f kubernetes/bootstrap/argocd-app.yaml
kubectl apply -f kubernetes/bootstrap/argocd-app.yaml
kubectl -n argocd get application argocd
```

This root is outside all parent discovery paths and outside its own source directory. Creating it starts comparison, not installation or an upgrade. Changes to `argocd-app.yaml` itself require a separate admin apply. It has no cascade finalizer; do not request cascading deletion. Do not include it in automatic post-merge sync jobs.

**Security:** the default project permits cluster-scoped resources. Treat writes to this Application, its Git source and the controller namespace as administrative access. Kubernetes Application patch rights are not restricted to requesting syncs. Review existing writers (including Hermes) before adoption. Manual sync and the shared-resource guard are operational safeguards, not access controls.

## First sync and future upgrades

1. Review the pinned upstream release, bundled Helm compatibility, and the local overlay. From a clean checkout record `git rev-parse HEAD`. Compare it to the Application revision. A merged Renovate update does not upgrade running components.
2. Review the complete diff privately in Argo CD, including CRDs, RBAC, live-only settings, controller-generated Secret fields, and HAProxy `maxUnavailable: 1`. Confirm the manifests render in the repo-server. From the reviewed checkout run `kubectl apply --server-side --dry-run=server -k kubernetes/bootstrap/argocd-install` as an additional admission check. It does not simulate Argo's field ownership. Stop for conflicts, unexpected deletions or changes to credentials. Server-side sync may take field ownership.
3. **Only after approval**, sync the full application at the reviewed SHA from an authenticated Argo CD CLI: `argocd app sync argocd --revision "$(git rev-parse HEAD)"`. Leave prune, force and replace off. The first sync can also upgrade the installed version. The UI/API may briefly disconnect; check the operation before retrying.
4. Verify the applied revision, pod images, HAProxy strategy, UI/API access and application health, comparing against the pre-upgrade baseline:

```bash
kubectl -n argocd get application argocd -o jsonpath='{.status.operationState.phase}{" "}{.status.operationState.syncResult.revision}{"\n"}'
kubectl -n argocd get deployments,statefulsets -o wide
kubectl -n argocd get pods -o wide
kubectl -n argocd get deployment argocd-redis-ha-haproxy -o jsonpath='{.spec.strategy.rollingUpdate.maxUnavailable}{"\n"}'
kubectl -n argocd get applications
```

## Recovery without a working controller

Stop any ongoing sync if possible. From an independent admin terminal verify the context again. Check upstream downgrade and CRD compatibility first; a Git revert cannot reverse stored-data migrations. If safe, use a separate checkout at the last known-good revision (including its HA patch) and run the following from that checkout:

```bash
kubectl apply --server-side --dry-run=server -k kubernetes/bootstrap/argocd-install
kubectl apply --server-side -k kubernetes/bootstrap/argocd-install
```

Review any field ownership conflict before proceeding. Never delete the namespace or CRDs to resolve it. Verify rollouts as above and revert the bad pin in Git before another sync. Restore separately backed-up configuration if necessary.

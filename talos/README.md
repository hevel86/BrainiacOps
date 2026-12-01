# Talos node management

[TOPF](TOPF.md) is the supported BrainiacOps machine-config generator. It does not deploy workloads or roll node versions. Argo CD manages Kubernetes manifests, and [Tuppr](../docs/tuppr-deployment.md) manages approved Talos and Kubernetes upgrades.

## Where things live

| Path | Purpose |
| --- | --- |
| `topf.yaml` | Cluster endpoint, node inventory, and Talos/Kubernetes render targets |
| `schematic.yaml` | Image Factory system extensions |
| `control-plane/`, `node/` | Shared and host-specific machine patches |
| `talsecret.sops.yaml`, `talenv.sops.yaml` | Existing encrypted cluster identity and registry inputs |
| `render-topf.py`, `test-render-topf.py` | Local renderer and offline regression suite; see [TOPF.md](TOPF.md) |

`talconfig.yaml` and `clusterconfig/` are retired Talhelper inputs/output locations, not the active config source. Historical Talhelper procedures are in Git history and [UPDATES.md](UPDATES.md); do not follow them for current renders. Never commit generated machine configs, decrypted bundles, recovery artifacts, or private keys.

## Read-only health checks

From a trusted admin machine with the existing authenticated Talos context:

```sh
export TALOSCONFIG="$HOME/.talos/talosconfig"  # current path on the trusted Pi
kubectl get nodes -o wide
talosctl --nodes 10.0.0.34 services
talosctl --nodes 10.0.0.34 etcd members
talosctl --nodes 10.0.0.34,10.0.0.35,10.0.0.36 get extensions
```

If `talosctl` reports no endpoints, check that it is using the intended config and context before troubleshooting the nodes. Do not print or upload the config file.

## Before any live Talos change

1. Review the intended behavior change and the redacted machine-config diff, target nodes, reboot impact, and recovery plan. Run the offline tests and render checks in [TOPF.md](TOPF.md).
2. Verify an off-cluster recovery kit under the operator's control: current etcd snapshot and machine configs, existing encrypted identity bundle and independently retrievable age key, known-good Talos recovery media and matching installer schematic. Check critical Longhorn backups separately; etcd snapshots do not contain volume data.
3. Get explicit approval for the exact live operation. A Git merge, renderer success, or access grant is not approval. Keep quorum by working one control-plane node at a time for separately approved live operations. Verify node readiness, etcd membership, extensions, Longhorn, and relevant workloads before continuing.

## Adding or replacing a node

- Update the `topf.yaml` inventory, host patches and API SANs as needed. Review the renderer's explicit expected-inventory check and update the tests intentionally when the fleet changes.
- Verify the Image Factory schematic, the install image and the target disk on the actual node. The NVMe selector and `wipe: true` are install/recovery settings; never assume the correct disk from size alone. Preserve Longhorn data disks explicitly.
- Render and review before using any machine config. Enrollment is a separate approved live operation, not part of rendering. If extensions are missing after boot, check whether the board was installed with the intended factory image before changing the schematic. Use the historical notes for context, not old install commands.

For version changes, keep the TOPF targets aligned with the corresponding Tuppr manifests and follow the [Tuppr runbook](../docs/tuppr-deployment.md) for maintenance windows, health gates, and recovery.

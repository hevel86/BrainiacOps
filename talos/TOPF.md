# TOPF rendering and validation

TOPF is the active BrainiacOps config generator. It renders node machine configs from the checked-in topology and patches, reusing the existing encrypted identity and registry inputs. Rendering is not an apply, upgrade, or install. [Talos node management](README.md) covers recovery and the approval required for live changes.

| Script | Use it for |
| --- | --- |
| `talos/render-topf.py` | Generate and strictly validate all node configs; optionally compare selected settings with running nodes using `--compare-live`. |
| `talos/test-render-topf.py` | Regression-test the renderer on synthetic SOPS inputs without contacting any cluster. |

## Render offline on the trusted admin workstation

Use the existing SOPS age identity; do not copy it or any generated configuration to CI, a shared shell, or Git. From the repository root, install the pinned tools while network is available:

```sh
mise install aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops
```

Then, from a trusted interactive terminal (Python 3.9+ and PyYAML), with network disconnected if possible:

```sh
MISE_ACTIVATE_AGGRESSIVE=1 mise exec aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops -- python3 talos/render-topf.py
```

Enter the NUT monitor credential only at the hidden prompt. Use the value stored in your password manager, not a copy from Git. If rotating it, coordinate the NUT server and clients separately. The renderer reuses `talsecret.sops.yaml` for cluster identity and the existing encrypted Docker settings from `talenv.sops.yaml`. It fails if SOPS cannot decrypt either file and does not generate replacement secrets. It writes temporary inputs outside the repository with restrictive permissions, removes temporary inputs on exit, and retains only the three strict-validated configs in a private directory. Those files contain secrets; delete them after private review. The expected success message is `Three configs passed strict validation:` with a private path.

## Review before any live change

1. On the authorized Pi, from an unlocked trusted terminal, use `--compare-live` with the authenticated config explicitly selected (network required for the three read-only Talos API calls):

   ```sh
   env TALOSCONFIG="$HOME/.talos/talosconfig" MISE_ACTIVATE_AGGRESSIVE=1 \
     mise exec aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops -- \
     python3 talos/render-topf.py --compare-live
   ```

   Enter the existing NUT password only at the hidden prompt. The gate reads `machineconfig v1alpha1` with the existing authenticated `talosctl` context, reports only per-node equality or blocker labels, deletes private artifacts on exit, and exits nonzero if any check is different, unverified, or blocked. It checks identity, encryption, and the parity fields below; it is not an exhaustive configuration or runtime audit. Do not print secrets or share raw diffs.
2. Verify the VIP, DHCP interface, pod/service networks, Flannel, control-plane scheduling and MetalLB label, API SANs, metrics endpoints, PodSecurity, discovery and DNS, storage mounts, extensions and Tuppr access. Confirm `nct6775` is present on all three nodes. TOPF v0.6.2 embeds Talos v1.14.4 machinery. The renderer omits its new workload isolation, EPHEMERAL secure-mount and periodic trim defaults. It disables anonymous API authentication and the unauthenticated API server probes that require it. It checks the generated Secretbox scope, key ID and key against the decrypted bundle, then restores the legacy trailing identity provider in the private rendered output before strict validation. No encryption key belongs in a TOPF patch.
3. Check that the factory schematic digest and installer match the current version. `UnattendedInstallConfig` retains the existing NVMe selection and **wipe** behavior for install/recovery; do not use it to install or reset a node without a separate disk and recovery review.

`KubeletConfig` is deliberately deleted before the legacy kubelet section is added because the Longhorn `rw,rshared` mount cannot be represented by the standalone document. Keep the node checks and the validation gate when modernizing that patch later. The kubelet image follows `kubernetesVersion` rather than being a second independent pin.

## Verify kube-proxy metrics at runtime

`--compare-live` checks the declared machine settings, not the running process. `proxy-metrics-runtime=unverified` is expected even if every compared field is `equal`. For current BrainiacOps, the pinned legacy argument is `--metrics-bind-address=0.0.0.0` with no `--metrics-port` override or config-file argument. The expected metrics port is `10249`.

From a trusted admin shell, verify the arguments on all three running Pods and the Talos host listeners:

```sh
kubectl -n kube-system get pods -l k8s-app=kube-proxy \
  -o custom-columns='NODE:.spec.nodeName,PHASE:.status.phase,ARGS:.spec.containers[*].args,COMMAND:.spec.containers[*].command'
env TALOSCONFIG="$HOME/.talos/talosconfig" \
  talosctl --nodes 10.0.0.34,10.0.0.35,10.0.0.36 netstat --listening --tcp --programs \
  | awk 'NR == 1 || /:10249([[:space:]]|$)/'
```

Expect one Running kube-proxy per node and one `kube-proxy` listener on port `10249` per node. In Prometheus, confirm all three active kube-proxy targets on port `10249` are **UP** and return kube-proxy metrics. A listener alone does not establish scrape health. If declarations are equal and this runtime check passes, record both results; the wrapper deliberately does not change its exit status or claim runtime coverage.

## Run the offline regression tests

Use Python 3.11+ with PyYAML and the pinned tools on `PATH`:

```sh
mise install aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops aqua:FiloSottile/age
MISE_ACTIVATE_AGGRESSIVE=1 mise exec aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops aqua:FiloSottile/age -- python3 talos/test-render-topf.py
```

Expect 11 passing tests. The suite uses disposable credentials and generated configs; it does not use the production SOPS identity or contact nodes.

Do not treat a successful render, comparison, or Git merge as authorization for `topf apply`, reinstall, reset, or upgrades. Keep the per-cluster TOPF and Tuppr version targets aligned in future reviewed updates.

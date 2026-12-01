# TOPF migration review

This changes how BrainiacOps renders machine configuration, not how it deploys Kubernetes apps or upgrades nodes. Do not apply this draft to running nodes. The old Talhelper inputs and [node runbook](README.md) remain as historical references; the Talos 1.14 Talhelper render is known to fail. Tuppr upgrade targets are unchanged.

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

1. On the authorized Pi, from an unlocked trusted terminal, use the same command above with `--compare-live` appended (network required for the three read-only Talos API calls). Enter the existing NUT password only at the hidden prompt. The gate reads `machineconfig v1alpha1` with the existing authenticated `talosctl` context, reports only per-node equality or blocker labels, deletes private artifacts on exit, and exits nonzero if any check is different, unverified, or blocked. It checks identity, encryption, and the parity fields below; it is not an exhaustive configuration or runtime audit. Do not print secrets or share raw diffs.
2. Verify the VIP, DHCP interface, pod/service networks, Flannel, control-plane scheduling and MetalLB label, API SANs, metrics endpoints, PodSecurity, discovery and DNS, storage mounts, extensions and Tuppr access. Confirm `nct6775` is present on all three nodes. TOPF v0.6.2 embeds Talos v1.14.4 machinery. The renderer omits its new workload isolation, EPHEMERAL secure-mount and periodic trim defaults. It disables anonymous API authentication and the unauthenticated API server probes that require it. It checks the generated Secretbox scope, key ID and key against the decrypted bundle, then restores the legacy trailing identity provider in the private rendered output before strict validation. No encryption key belongs in a TOPF patch.
3. Check that the factory schematic digest and installer match the current version. `UnattendedInstallConfig` retains the existing NVMe selection and **wipe** behavior for install/recovery; do not use it to install or reset a node without a separate disk and recovery review.

`KubeletConfig` is deliberately deleted before the legacy kubelet section is added because the Longhorn `rw,rshared` mount cannot be represented by the standalone document. Keep the node checks and the validation gate when modernizing that patch later. The kubelet image follows `kubernetesVersion` rather than being a second independent pin.

The kube-proxy patch preserves legacy argument mode: `--metrics-bind-address=0.0.0.0`, no `--metrics-port` override, and no config-file path. In Kubernetes v1.37.3, `NewOptions` sets the metrics port to `ports.ProxyStatusPort` (10249), and `addressFromDeprecatedFlags` appends it to the bare IP. `--compare-live` compares the declared metrics settings but always reports `proxy-metrics-runtime=unverified`. Before declaring parity, the authorized operator must verify the running effective kube-proxy args/config and observe the actual listener and scrape behavior, then compare that evidence with the candidate's expected behavior. A missing observed listener does not establish intent to disable metrics. The operator's verification method remains to be chosen; the candidate invocation does not.

Run `python3 talos/test-render-topf.py` with the pinned `topf`, `talosctl`, `sops`, and `age-keygen` on PATH (Python 3.11+ and PyYAML). This uses disposable synthetic inputs and never contacts nodes.

Do not treat a successful offline render or this review patch as authorization for `topf apply`, reinstall, reset, or upgrades. Keep the per-cluster TOPF and Tuppr version targets aligned in future reviewed updates.

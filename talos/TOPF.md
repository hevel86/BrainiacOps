# TOPF migration review

This changes how BrainiacOps renders machine configuration, not how it deploys Kubernetes apps or upgrades nodes. Do not apply this draft to running nodes. The old Talhelper inputs and [node runbook](README.md) remain as historical references; the Talos 1.14 Talhelper render is known to fail. Tuppr upgrade targets are unchanged.

## Render offline on the trusted admin workstation

Use the existing SOPS age identity; do not copy it or any generated configuration to CI, a shared shell, or Git. From the repository root, install the pinned tools while network is available:

```sh
mise install aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops
```

Then, from a trusted interactive terminal (Python 3.9+), with network disconnected if possible:

```sh
MISE_ACTIVATE_AGGRESSIVE=1 mise exec aqua:postfinance/topf aqua:siderolabs/talos aqua:getsops/sops -- python3 talos/render-topf.py
```

Enter the NUT monitor credential only at the hidden prompt. Use the value stored in your password manager, not a copy from Git. If rotating it, coordinate the NUT server and clients separately. The renderer reuses `talsecret.sops.yaml` for cluster identity and the existing encrypted Docker settings from `talenv.sops.yaml`. It fails if SOPS cannot decrypt either file and does not generate replacement secrets. It writes temporary inputs outside the repository with restrictive permissions, removes temporary inputs on exit, and retains only the three strict-validated configs in a private directory. Those files contain secrets; delete them after private review. The expected success message is `Three configs passed strict validation:` with a private path.

## Review before any live change

1. Compare each output against an authorized, securely held baseline from the running node. Do not print secrets or share raw diffs. Verify identity/CA and encryption-key equality privately. The supplied tooling was tested with synthetic credentials only.
2. Verify the VIP, DHCP interface, pod/service networks, Flannel, control-plane scheduling and MetalLB label, API SANs, metrics endpoints, PodSecurity, discovery and DNS, storage mounts, extensions and Tuppr access. Confirm `nct6775` is present on all three nodes. TOPF v0.6.2 embeds Talos v1.14.4 machinery; review new generated defaults such as workload isolation and EPHEMERAL mount options against the real baseline.
3. Check that the factory schematic digest and installer match the current version. `UnattendedInstallConfig` retains the existing NVMe selection and **wipe** behavior for install/recovery; do not use it to install or reset a node without a separate disk and recovery review.

`KubeletConfig` is deliberately deleted before the legacy kubelet section is added because the Longhorn `rw,rshared` mount cannot be represented by the standalone document. Keep the node checks and the validation gate when modernizing that patch later. The kubelet image follows `kubernetesVersion` rather than being a second independent pin.

Do not treat a successful offline render or this review patch as authorization for `topf apply`, reinstall, reset, or upgrades. Keep the per-cluster TOPF and Tuppr version targets aligned in future reviewed updates.

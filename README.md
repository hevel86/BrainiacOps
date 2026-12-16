<div align="center">
  <img src="resources/assets/escaping_ship.png" align="center" width="200" alt="BrainiacOps Logo">

  <h3>BrainiacOps</h3>

  <p><em>GitOps home lab running Argo CD and self-hosted infrastructure on Talos Kubernetes</em></p>
</div>

<div align="center">

[![Talos](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/talos_version&style=for-the-badge&logo=talos&logoColor=white&color=blue&label=%20)](https://talos.dev)&nbsp;&nbsp;
[![Kubernetes](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/kubernetes_version&style=for-the-badge&logo=kubernetes&logoColor=white&color=blue&label=%20)](https://kubernetes.io)&nbsp;&nbsp;
[![CI](https://img.shields.io/github/actions/workflow/status/hevel86/BrainiacOps/kubeconform.yml?branch=master&label=&logo=github&style=for-the-badge&color=blue)](https://github.com/hevel86/BrainiacOps/actions/workflows/kubeconform.yml)

</div>

<div align="center">

[![Age](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_age_days&style=flat-square&label=Age)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![Uptime](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_uptime_days&style=flat-square&label=Uptime)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![Nodes](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_node_count&style=flat-square&label=Nodes)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![Pods](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_pod_count&style=flat-square&label=Pods)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![CPU](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_cpu_usage&style=flat-square&label=CPU)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![Memory](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_memory_usage&style=flat-square&label=Memory)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
[![Alerts](https://img.shields.io/endpoint?url=https://kromgo.torquasmvo.com/cluster_alert_count&style=flat-square&label=Alerts)](https://github.com/kashalls/kromgo)&nbsp;&nbsp;
![License](https://img.shields.io/github/license/hevel86/BrainiacOps?style=flat-square)

</div>

---

## Overview

BrainiacOps is the single source of truth for my homelab Kubernetes cluster. It uses a GitOps approach with Argo CD to declaratively manage the entire stack, from infrastructure and networking to a comprehensive suite of self-hosted applications. The repository follows an "app-of-apps" pattern with Kustomize to keep configurations DRY and maintainable.

Automation is a core principle, with Renovate for dependency updates, GitHub Actions for CI/CD, and pre-commit hooks for code quality and security.

**Cluster Configuration:**
- **Operating System**: Talos Linux v1.13.0
- **Kubernetes**: v1.36.0
- **Nodes**: 3 control plane nodes (brainiac-00, brainiac-01, brainiac-02)
- **GitOps Controller**: Argo CD

## Key Capabilities

- **GitOps-first Operations**: Argo CD bootstraps itself and then syncs all resources, including infrastructure, media applications, and self-hosted services, from declarative manifests in this repository.

- **Platform Infrastructure**: A robust set of platform services managed as first-class infrastructure:
    - **Ingress & Networking**: Traefik (ingress controller), MetalLB (load balancer), Tailscale Kubernetes Operator (tailnet ingress/egress + MagicDNS-aware cluster access)
    - **Storage**: Longhorn (distributed block storage), CSI snapshotter, media PersistentVolumes/Claims
    - **Security**: cert-manager (automated TLS with Cloudflare), Bitwarden Secrets Operator (runtime secret injection)
    - **Hardware Acceleration**: Intel GPU device plugins for video transcoding (Plex, Jellyfin, Tdarr)
    - **Monitoring**: Kube Prometheus Stack (Prometheus + Grafana), Gatus (health dashboard), metrics-server
    - **Management**: Portainer + Portainer Agent (GUI-based cluster management)
    - **Automation**: Renovate (automated dependency updates)

- **Security Guardrails**:
    - **Secret Management**: Bitwarden Secrets Operator injects credentials securely, keeping sensitive data out of Git
    - **Encrypted Secrets**: Talos cluster secrets encrypted with SOPS + age
    - **Supply Chain Security**: Pre-commit hooks enforce YAML formatting, kubeconform validates manifests in CI
    - **Automated Updates**: Renovate with 15+ custom regex managers tracks dependencies across Docker images, Helm charts, and CLI tools

- **High Availability Storage**:
    - Longhorn with 3-replica configuration across all nodes
    - Automatic pod failover on node failure (`delete-both-statefulset-and-deployment-pod` policy)
    - Data locality optimization for performance (`best-effort`)
    - Automatic disk provisioning (disks >= 1.5TB)

- **Testing & Experimentation**: The `kubernetes/testing` directory provides a space for temporary workloads, benchmarks, and experiments without affecting production namespaces.

## Repository Layout

- `kubernetes/bootstrap/`: Contains the minimal manifests to install Argo CD and seed the app-of-apps controller, kicking off the GitOps process.
- `kubernetes/infrastructure/`: Manages all cluster-level services, such as ingress, storage, monitoring, secrets management, and the Renovate bot itself.
  This now also includes shared Tailscale operator infrastructure such as the operator install, cluster `ts.net` DNS support, and shared egress targets.
- `kubernetes/apps/`: Contains all user-facing workloads. `default/` is the primary namespace for most applications, while `external/` is used for tracking remotely managed installs. `_shared/` holds common Kustomize bases to reduce duplication.
- `kubernetes/games/`: Holds configurations for game servers, such as Minecraft.
- `kubernetes/storage/`: Defines PersistentVolumes for the media stack, ensuring data persistence across pod restarts.
- `kubernetes/testing/`: A sandbox for temporary experiments, benchmark jobs, and validation manifests.
- `talos/`: Talos Linux cluster configuration. `topf.yaml` defines nodes and target versions; `schematic.yaml` and the patch directories define extensions and machine settings. See [Talos node management](talos/README.md) and the [TOPF runbook](talos/TOPF.md) for rendering, live comparison, and offline tests.
- `scripts/`: Helper scripts for cluster operations, Longhorn volume management, IP inventory generation, and DNS cluster management. See `scripts/README.md`.
- `docs/`: Operational documentation including the deployment guide, Longhorn PVC usage reports, IP address inventory, and runbooks.
- `.github/workflows/`: Contains CI pipelines, including a `kubeconform` workflow to validate all Kubernetes manifests against their schemas.
- `.githooks/`: Includes a custom Git hook that runs on pre-commit to enforce YAML linting rules.
- `renovate.json5`: The configuration for the Renovate bot, defining how dependencies are updated, grouped, and managed.

## GitOps Bootstrap

To bootstrap a new cluster with this GitOps setup, follow these steps:

```bash
# 1. Create the Argo CD namespace
kubectl apply -f kubernetes/bootstrap/argocd-namespace.yaml

# 2. Fresh install only. Wait for readiness before registering self-management.
kubectl apply --server-side -k kubernetes/bootstrap/argocd-install
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=5m
kubectl -n argocd rollout status deployment/argocd-repo-server --timeout=5m
kubectl -n argocd rollout status deployment/argocd-server --timeout=5m
kubectl apply -f kubernetes/bootstrap/argocd-app.yaml

# 3. Seed the infrastructure app-of-apps
kubectl apply -f kubernetes/bootstrap/infrastructure-app.yaml

# 4. (Optional) Enable application trees
kubectl apply -f kubernetes/bootstrap/apps-app.yaml
kubectl apply -f kubernetes/bootstrap/apps-external-app.yaml
```

For an existing installation, follow the [adoption and recovery runbook](kubernetes/bootstrap/README.md) instead. Argo CD's own Application uses manual sync, not automatic upgrades.

**For comprehensive deployment instructions, troubleshooting, and operational guidance, see [deployment.md](docs/deployment.md).**

For PHP runtime checks, temporary mitigations, and deployment verification for Nextcloud, see the [PHP security runbook](docs/php-security.md).

## Mise En Place Tooling

The repository ships with a [mise](https://mise.jdx.dev/) configuration (`.mise.toml`) that relies on the built-in [aquaproj/aqua](https://aquaproj.github.io/) backend for static CLI downloads—`kubectl`, `kustomize`, `helm`, `topf`, `talosctl`, `argocd`, `k9s`, `kubeconform`, `sops`, `age`, and `gh` (GitHub CLI). No manual plugin installs are required. It also wires environment variables for:

- `KUBECONFIG`: points to `~/.kube/config`.
- `TALOSCONFIG`: points to `~/.talos/config`.
- `SOPS_AGE_KEY_FILE`: defaults to `~/.config/sops/age/keys.txt`, matching the standard sops location.

1. Install mise (see the [mise docs](https://mise.jdx.dev/getting-started.html)).
2. Trust the repo configuration once so aqua-backed installs can run: `mise trust .mise.toml`.
3. Install the pinned toolchain: `mise install`.
4. Use `mise shell` or `mise exec` to run commands with the managed tools.

Tool versions in `.mise.toml` are tracked and updated automatically by Renovate via regex managers, so you’ll receive pull requests when new releases are available.

## Development Conventions

This project follows a set of conventions to maintain code quality and consistency:

- **Mise En Place**: Use `.mise.toml` to install and pin CLI dependencies (via aqua + pipx) and to provide consistent environment configuration for `KUBECONFIG`, `TALOSCONFIG`, and `SOPS_AGE_KEY_FILE`.
- **Kustomize:** Used extensively to manage Kubernetes configurations, with a preference for overlays and shared bases (`_shared` directory) to reduce duplication.
- **Pre-commit Hooks:** Before committing any changes, a pre-commit hook ensures YAML files have a trailing newline to comply with `yamllint` rules.
  Enable the hooks locally:
  ```bash
  git config core.hooksPath .githooks
  ```
- **Manifest Validation:** All Kubernetes manifests are validated against their schemas using `kubeconform`. This is enforced in the CI pipeline.
- **Linting:** `yamllint` is used to enforce YAML best practices, with a custom configuration defined in `.yamllint.yaml`.
- **Secrets Management:** Secrets are managed outside of the repository using the Bitwarden Secrets Operator.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

# Image packaging and stable-release tracking

The pinned Home Operations image packages a verified stable upstream release. Its packaging advertises `develop`; the `package_info` ConfigMap and update-branch environment variable preserve `master`.

Reviewed upstream release: `v3.1.0.5799`

Renovate watches upstream GitHub releases here and opens a documentation-only PR for a newer stable release. This marker is not the deployed version. Before merging a notification PR as an upgrade, verify a matching Home Operations image and digest, review migration and rollback requirements, and update the Deployment pin, `package_info` `PackageVersion`, and Renovate image allowlist together. The separate image rule still permits reviewed digest refreshes for the pinned version. A numeric image tag alone does not establish upstream stability.

Keep `Branch=master` and UID/GID 1000. For a database migration, verify a pre-upgrade `/config` recovery point before manually syncing the ConfigMap and Deployment in Argo CD. Rolling back the image alone does not roll back the database.

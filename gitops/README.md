# GitOps repository starter

Promote this folder to the separate `service-health-monitoring-gitops` repository.

Before use:
1. Replace image repositories and commit-SHA tags in Helm values.
2. Create the Kubernetes Secret named `service-health-monitoring-secrets` with key `DATABASE_URL`.
3. Never commit real database passwords. The internal Postgres password in values is a local placeholder only.
4. In a production-style deployment, prefer managed PostgreSQL (Supabase/RDS) and managed Redis rather than treating in-cluster stateful services as highly available.
5. Run `helm lint` and `helm template` before install.
6. CI updates Git desired state; Argo CD reconciles the cluster. Do not also deploy with `kubectl` from CI.

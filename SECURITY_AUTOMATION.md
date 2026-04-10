## Weekly Security Automation

This repository includes three GitHub Actions workflows for weekly security
maintenance:

- `.github/workflows/renovate.yml`
  - Runs every Monday at `05:00 UTC`
  - Uses a self-hosted Renovate run to open vulnerability-fix pull requests for:
    - Python dependencies declared in `pyproject.toml`
    - documentation dependencies in `docs/requirements.txt`
    - GitHub Actions versions referenced in `.github/workflows/*.yml`
- `.github/workflows/security-audit.yml`
  - Runs every Monday at `05:30 UTC`
  - Executes `pip-audit` and Bandit
  - Creates or updates a tracking issue titled `Weekly security audit findings`
    when findings remain
- `.github/workflows/codeql.yml`
  - Runs on pushes to `main`, pull requests targeting `main`, and every Monday
    at `06:00 UTC`
  - Uploads CodeQL code-scanning results to GitHub Security

### Required Repository Configuration

1. Add a `RENOVATE_TOKEN` repository secret.

   Recommended options:

   - A GitHub App installation token generated for this repository
   - A fine-grained personal access token with repository access that can read
     and write contents, pull requests, issues, and security metadata needed by
     Renovate

2. Enable the repository dependency graph and Dependabot alerts in GitHub.

   Renovate security PRs depend on vulnerability data being available from the
   repository's dependency metadata.

3. Ensure code scanning is available for the repository.

   Public repositories can use CodeQL directly. Private repositories may require
   GitHub Advanced Security, depending on the account plan.

4. Keep GitHub Actions enabled for scheduled workflows.

   The workflows above rely on `schedule` triggers and manual `workflow_dispatch`
   runs.

### Local Development Notes

- The `dev` extra now includes `bandit` and `pip-audit` only on Python `>=3.10`.
  Those tools no longer support Python `3.9`, while this library still tests
  against Python `3.9` in CI.
- For a local security run on a supported interpreter:

```bash
python -m venv .security-venv
.security-venv/bin/python -m pip install --upgrade pip
.security-venv/bin/python -m pip install -e ".[dev]"
.security-venv/bin/pip-audit --format json --output pip-audit-environment.json
.security-venv/bin/pip-audit -r docs/requirements.txt --format json --output pip-audit-docs.json
.security-venv/bin/bandit -c pyproject.toml -r vestaboard -f json -o bandit-report.json
.security-venv/bin/python scripts/security_audit_summary.py \
  --environment-report pip-audit-environment.json \
  --docs-report pip-audit-docs.json \
  --bandit-report bandit-report.json \
  --summary-path security-audit-summary.md
```

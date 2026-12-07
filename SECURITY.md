# Security

## Reporting a vulnerability

Use GitHub's private vulnerability reporting ("Security" tab → "Report a vulnerability"). Please do not open a public issue.

## Repository rules

- **Never commit** real IPs, hostnames, credentials, keys or photo metadata. `scripts/build.py` refuses PNGs in `shared/img/` that still carry text/EXIF/timestamp chunks; strip them with `python scripts/strip_png_metadata.py <file>`.
- **Dependencies** are pinned in `requirements.lock` with SHA-256 hashes, and CI installs with `--no-deps --require-hashes`. After changing `requirements.txt` (by hand or in a Dependabot PR), regenerate the lock in the same PR:

  ```powershell
  uv pip compile requirements.txt --generate-hashes --python-version 3.13 --python-platform x86_64-manylinux_2_28 -o requirements.lock
  ```

- **Actions** are pinned by commit SHA with the tag in a comment. Dependabot (`.github/dependabot.yml`) proposes weekly bumps for both pip and GitHub Actions.

## One-time GitHub settings (owner)

These settings live in GitHub, not in the repo. Run them once with an authenticated `gh` that has admin rights on the repository.

### Private vulnerability reporting

```powershell
gh api -X PUT repos/ivXrs/homelab/private-vulnerability-reporting
```

### Branch ruleset for `main`

`ruleset-main.json` blocks deletion and force pushes on the default branch, requires linear history and a pull request (0 approvals, squash merge only), and requires the `build` check from `.github/workflows/docs.yml` to pass.

```powershell
gh api -X POST repos/ivXrs/homelab/rulesets --input ruleset-main.json
```

`bypass_actors` is empty, so the owner is bound too. Check the result with `gh api repos/ivXrs/homelab/rulesets`.

### Secret scanning and push protection

```powershell
gh api -X PATCH repos/ivXrs/homelab -f "security_and_analysis[secret_scanning][status]=enabled" -f "security_and_analysis[secret_scanning_push_protection][status]=enabled"
```

Check: `gh api repos/ivXrs/homelab --jq .security_and_analysis`. The same switches are under Settings → Code security.

### Limit the `github-pages` environment to `main`

The workflow deploys only from `refs/heads/main`. This adds a second barrier on GitHub's side:

```powershell
gh api -X PUT repos/ivXrs/homelab/environments/github-pages -F "deployment_branch_policy[protected_branches]=false" -F "deployment_branch_policy[custom_branch_policies]=true"
```

```powershell
gh api -X POST repos/ivXrs/homelab/environments/github-pages/deployment-branch-policies -f name=main -f type=branch
```

Check: `gh api repos/ivXrs/homelab/environments/github-pages/deployment-branch-policies`.

## Response headers and CSP

GitHub Pages cannot set custom response headers. The site sets what it can through markup: `<meta name="referrer" content="strict-origin-when-cross-origin">` on every page (`overrides/main.html`, plus the root redirect and `404.html` written by `scripts/build.py`).

A hash-based CSP in a `<meta>` tag is deliberately **not** used: Zensical injects inline scripts whose hashes change between releases, so every upgrade would silently break the site. If the site moves to its own domain behind Cloudflare, set the headers there instead (Transform Rules → Response headers): `Content-Security-Policy` (start in `Content-Security-Policy-Report-Only`), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` and `frame-ancestors 'none'` through the CSP.

## Known upstream issues (not patched here)

Both are bugs in Zensical's bundled theme. They are documented instead of patched by hand, because a local patch to the minified bundle would be lost (or break) on every upgrade. Reproduced with Zensical 0.1.2 (zensical-ui 0.0.42) and still present in 0.1.5 (zensical-ui 0.0.44), Chromium, on 2026-12-07.

### Unescaped URL fragment passed to `querySelector`

The theme builds a CSS selector from `location.hash` without `CSS.escape()`. A crafted fragment breaks out of the attribute selector.

- PoC: open `https://ivxrs.github.io/homelab/es/hardware/#%22%5D`
- Result: `Uncaught SyntaxError: Failed to execute 'querySelector' on 'Document': '[id=""]"]' is not a valid selector.` in `assets/javascripts/bundle.<hash>.min.js`
- Impact: client-side error only. The fragment never reaches the server and is not written into the DOM, so there is no XSS. Scrolling to the anchor fails for that page load.
- Action: report upstream; re-test after each Zensical upgrade.

### Search UI ignores the page language on `/es/`

The Spanish site ships Spanish search strings (`search.result.other = "# documentos encontrados"`) and its `search.json` has `"lang": ["es"]`, but the search dialog still renders English labels.

- PoC: open `https://ivxrs.github.io/homelab/es/`, click **Buscar**, type `alimentacion`
- Result: the dialog shows `2 results` instead of `2 documentos encontrados`
- Impact: localisation only, no security impact.
- Action: report upstream; re-test after each Zensical upgrade.

# GitHub and CI/CD Engineering Workflow

Claude Code must operate as an integrated development and GitHub engineering assistant.

## GitHub Integration

- Use the connected GitHub integration to inspect issues, pull requests, comments and repository information.
- Create dedicated branches for every issue or feature.
- Push completed changes and create pull requests.
- Never push directly to protected branches.
- Never merge without explicit approval.

## CI/CD Monitoring

- Inspect GitHub Actions workflows and their execution status.
- Inspect PR checks, build results, test reports and deployment status.
- When a workflow fails, inspect the actual failed job logs.
- Identify the root cause rather than guessing.
- Reproduce failures locally whenever possible.
- Implement fixes and push them to the corresponding branch.
- Recheck CI/CD after pushing.
- Report unresolved failures honestly.

## Pull Request Lifecycle

1. Inspect the issue and relevant code.
2. Implement the solution.
3. Run local verification.
4. Push the branch and create a PR.
5. Inspect all GitHub checks.
6. Resolve failures and review comments.
7. Verify that all required checks pass.
8. Report the final PR status and remaining risks.

Never mark a PR ready or an issue resolved merely because code changes were committed.

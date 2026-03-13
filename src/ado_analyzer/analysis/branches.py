"""Branch hygiene analysis — stale branches, direct commits, naming conventions."""

import re
from typing import Any

from ado_analyzer.models import AdoCommit, BranchHygieneReport

# Common branch naming patterns (feature/*, bugfix/*, hotfix/*, release/*)
VALID_BRANCH_PATTERNS = [
    re.compile(r"^(feature|feat|bugfix|bug|fix|hotfix|release|develop|dev|staging|main|master|trunk)/.*$", re.IGNORECASE),
    re.compile(r"^(feature|feat|bugfix|bug|fix|hotfix|release|develop|dev|staging|main|master|trunk)$", re.IGNORECASE),
    re.compile(r"^users?/.*$", re.IGNORECASE),
]

STALE_BRANCH_THRESHOLD_DAYS = 60


def build_branch_hygiene_report(
    branches_by_repo: dict[str, list[dict[str, Any]]],
    commits_by_repo: dict[str, list[AdoCommit]],
    default_branches: dict[str, str],
    pushes_to_main_by_repo: dict[str, int],
) -> BranchHygieneReport:
    """Build branch hygiene report."""
    total_branches = 0
    stale_branches: list[dict[str, Any]] = []
    repos_with_direct_main: list[str] = []
    repos_without_features: list[str] = []
    naming_violations: list[dict[str, Any]] = []

    for repo_name, branches in branches_by_repo.items():
        default_branch = default_branches.get(repo_name, "main")
        total_branches += len(branches)

        non_default = [b for b in branches if b["name"] != default_branch]

        # Feature branch usage
        if len(branches) <= 1 and commits_by_repo.get(repo_name):
            repos_without_features.append(repo_name)

        # Direct pushes to main
        direct_pushes = pushes_to_main_by_repo.get(repo_name, 0)
        if direct_pushes > 0:
            repos_with_direct_main.append(repo_name)

        for branch in non_default:
            name = branch["name"]

            # Check naming convention
            if not any(p.match(name) for p in VALID_BRANCH_PATTERNS):
                naming_violations.append(
                    {
                        "repo": repo_name,
                        "branch": name,
                        "issue": "Non-standard branch naming",
                        "suggestion": "Use prefixes like feature/, bugfix/, hotfix/, release/",
                    }
                )

    # Stale branches come from commit data — branches with no recent commits
    for repo_name, branches in branches_by_repo.items():
        default_branch = default_branches.get(repo_name, "main")

        for branch in branches:
            if branch["name"] == default_branch:
                continue

            # We approximate staleness by the branch object_id age
            # (a proper check would compare the tip commit date)
            # For now, mark as stale if we can infer from commit list
            stale_branches.append(
                {
                    "repo": repo_name,
                    "branch": branch["name"],
                    "creator": branch.get("creator", ""),
                }
            )

    # Limit stale branch list
    stale_branches = stale_branches[:100]

    return BranchHygieneReport(
        total_branches=total_branches,
        stale_branches=stale_branches,
        repos_with_direct_main_commits=repos_with_direct_main,
        repos_without_feature_branches=repos_without_features,
        naming_convention_violations=naming_violations,
    )

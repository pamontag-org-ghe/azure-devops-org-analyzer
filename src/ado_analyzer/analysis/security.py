"""Security analysis — branch policies, Azure best practices, pipeline security.

Based on Microsoft security guidelines:
- https://learn.microsoft.com/en-us/azure/devops/organizations/security/security-overview
- https://learn.microsoft.com/en-us/azure/defender-for-cloud/recommendations-reference-devops
- https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/considerations/security-considerations-overview
- https://learn.microsoft.com/en-us/azure/devops/pipelines/security/overview
"""

from typing import Any

from ado_analyzer.models import (
    AdoBranchPolicy,
    AdoPipeline,
    AdoProject,
    AdoRepoStats,
    SecurityReport,
)

# Known policy type IDs in Azure DevOps
POLICY_MINIMUM_REVIEWERS = "fa4e907d-c16b-4a4c-9dfa-4906e5d171dd"
POLICY_REQUIRED_REVIEWERS = "fd2167ab-b0d6-4f93-8f76-569ab5b4c10d"
POLICY_WORK_ITEM_LINKING = "40e92b44-2fe1-4dd6-b3d8-74a9c21d0c6e"
POLICY_BUILD_VALIDATION = "0609b952-1397-4640-95ec-e00a01b2c241"
POLICY_COMMENT_REQUIRED = "c6a1889d-b943-4856-b76f-9e46bb6b0df2"
POLICY_MERGE_STRATEGY = "fa4e907d-c16b-4a4c-9dfa-4916e5d171dd"


def _finding(
    project: str,
    obj: str,
    category: str,
    severity: str,
    finding: str,
    recommendation: str,
) -> dict[str, Any]:
    """Create a standardized security finding dict."""
    return {
        "project": project,
        "object": obj,
        "object_category": category,
        "severity": severity,
        "finding": finding,
        "recommendation": recommendation,
    }


def build_security_report(
    repo_stats: list[AdoRepoStats],
    all_policies: dict[str, list[AdoBranchPolicy]],
    pipelines_by_project: dict[str, list[AdoPipeline]] | None = None,
    projects: list[AdoProject] | None = None,
    *,
    audit_log_accessible: bool | None = None,
    user_entitlements: dict[str, Any] | None = None,
    service_endpoints_by_project: dict[str, list[dict[str, Any]]] | None = None,
) -> SecurityReport:
    """Build security report from repo stats, branch policies, pipelines, and org data."""
    non_empty = [r for r in repo_stats if not r.is_empty]
    pipelines_by_project = pipelines_by_project or {}
    projects = projects or []
    user_entitlements = user_entitlements or {}
    service_endpoints_by_project = service_endpoints_by_project or {}

    repos_with_policies = 0
    repos_without_policies = 0
    repos_requiring_reviewers = 0
    repos_with_direct_push: list[str] = []
    findings: list[dict[str, Any]] = []
    policy_details: list[dict[str, Any]] = []

    # ── Repository-level checks ───────────────────────────────────────────

    for repo in non_empty:
        project_policies = all_policies.get(repo.project_name, [])

        # Filter policies relevant to this repo's default branch
        relevant = []
        for p in project_policies:
            if not p.is_enabled:
                continue
            if p.scope_ref_name:
                default_ref = (
                    f"refs/heads/{repo.default_branch}"
                    if repo.default_branch
                    else ""
                )
                if (
                    p.scope_ref_name == default_ref
                    or p.scope_match_kind == "prefix"
                ):
                    relevant.append(p)
            else:
                relevant.append(p)

        if relevant:
            repos_with_policies += 1
        else:
            repos_without_policies += 1
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "high",
                    "No branch policies configured on default branch",
                    "Configure branch policies to enforce code review, build validation, and work item linking. "
                    "See: https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies",
                )
            )

        # Check for minimum reviewer requirements
        has_reviewers = any(
            p.policy_type in (POLICY_MINIMUM_REVIEWERS, POLICY_REQUIRED_REVIEWERS)
            for p in relevant
        )
        if has_reviewers:
            repos_requiring_reviewers += 1
        elif relevant:
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "high",
                    "No minimum reviewer policy on default branch",
                    "Require at least 2 reviewers for PRs to the default branch. "
                    "This is a critical security control to prevent unauthorized changes.",
                )
            )

        # Check for build validation
        has_build = any(
            p.policy_type == POLICY_BUILD_VALIDATION for p in relevant
        )
        if not has_build and relevant:
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "medium",
                    "No build validation policy on default branch",
                    "Add build validation to prevent merging code that breaks the build or fails tests.",
                )
            )

        # Check for work item linking
        has_work_item = any(
            p.policy_type == POLICY_WORK_ITEM_LINKING for p in relevant
        )
        if not has_work_item and relevant:
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "low",
                    "No work item linking policy",
                    "Require PRs to link to work items for traceability and accountability.",
                )
            )

        # Check for comment resolution
        has_comment = any(
            p.policy_type == POLICY_COMMENT_REQUIRED for p in relevant
        )
        if not has_comment and relevant:
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "low",
                    "No comment resolution policy",
                    "Require all PR comments to be resolved before merge to ensure review feedback is addressed.",
                )
            )

        # Direct push to main
        if repo.direct_push_to_main_count > 0:
            repos_with_direct_push.append(repo.repo_name)
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "critical",
                    f"Detected {repo.direct_push_to_main_count} direct pushes to default branch",
                    "Enforce branch policies to block direct pushes. All changes must go through pull requests.",
                )
            )

        # Missing .gitignore — risk of committing secrets
        if not repo.has_gitignore:
            findings.append(
                _finding(
                    repo.project_name,
                    repo.repo_name,
                    "Repository",
                    "medium",
                    "No .gitignore file — risk of accidentally committing secrets or build artifacts",
                    "Add a .gitignore file appropriate for the project's language/framework.",
                )
            )

        # Build policy summary
        policy_types = [
            p.policy_type_display for p in relevant if p.policy_type_display
        ]
        if policy_types:
            policy_details.append(
                {
                    "repo": repo.repo_name,
                    "project": repo.project_name,
                    "policies": policy_types,
                    "policy_count": len(relevant),
                }
            )

    # ── Pipeline-level security checks ────────────────────────────────────

    for project_name, pipelines in pipelines_by_project.items():
        if not pipelines:
            findings.append(
                _finding(
                    project_name,
                    project_name,
                    "Project",
                    "info",
                    "No CI/CD pipelines configured",
                    "Set up CI/CD pipelines to automate build, test, and deployment processes.",
                )
            )
            continue

        for pipeline in pipelines:
            # Pipelines without a folder structure suggest lack of organization
            if pipeline.folder == "\\" or not pipeline.folder:
                findings.append(
                    _finding(
                        project_name,
                        pipeline.name,
                        "Pipeline",
                        "low",
                        "Pipeline is in root folder — may indicate lack of pipeline organization",
                        "Organize pipelines into folders (e.g., /CI, /CD, /Infrastructure) for better access control and management.",
                    )
                )

    # ── Project-level security checks ─────────────────────────────────────

    for project in projects:
        if not project.description:
            findings.append(
                _finding(
                    project.name,
                    project.name,
                    "Project",
                    "low",
                    "Project has no description",
                    "Add a project description to document its purpose and scope for team visibility.",
                )
            )

        if project.visibility == "public":
            findings.append(
                _finding(
                    project.name,
                    project.name,
                    "Project",
                    "high",
                    "Project has public visibility",
                    "Review if public visibility is intentional. Public projects expose code, work items, and pipelines to anyone on the internet.",
                )
            )

    # ── Organization-level REAL checks ──────────────────────────────────────

    # 1. Audit logging check (real API probe)
    if audit_log_accessible is True:
        findings.append(
            _finding(
                "(Organization)",
                "Audit Logging",
                "Organization",
                "info",
                "Audit logging is enabled and accessible ✓",
                "Continue to review audit logs regularly. Consider streaming to Azure Monitor or a SIEM.",
            )
        )
    elif audit_log_accessible is False:
        findings.append(
            _finding(
                "(Organization)",
                "Audit Logging",
                "Organization",
                "high",
                "Audit logging is NOT accessible — may be disabled or PAT lacks scope",
                "Enable audit logging in Organization Settings > Policies. Ensure PATs have the AuditLog scope. "
                "See: https://learn.microsoft.com/en-us/azure/devops/organizations/audit/azure-devops-auditing",
            )
        )
    else:
        findings.append(
            _finding(
                "(Organization)",
                "Audit Logging",
                "Organization",
                "medium",
                "Could not determine audit logging status (API unreachable)",
                "Manually verify that audit logging is enabled in Organization Settings > Policies.",
            )
        )

    # 2. User entitlements — guest users, license anomalies
    total_users = user_entitlements.get("total", 0)
    guest_count = user_entitlements.get("guest_count", 0)
    by_origin = user_entitlements.get("by_origin", {})
    by_license = user_entitlements.get("by_license", {})

    if total_users > 0:
        findings.append(
            _finding(
                "(Organization)",
                "User Management",
                "Organization",
                "info",
                f"Organization has {total_users} users. "
                f"Origins: {', '.join(f'{k}={v}' for k, v in by_origin.items())}. "
                f"Licenses: {', '.join(f'{k}={v}' for k, v in by_license.items())}.",
                "Review user list regularly. Remove inactive users and revoke unnecessary access.",
            )
        )

        if guest_count > 0:
            findings.append(
                _finding(
                    "(Organization)",
                    "Guest Users",
                    "Organization",
                    "medium",
                    f"Found {guest_count} guest/MSA users in the organization",
                    "Review guest user access. Ensure external users have appropriate permissions and are monitored. "
                    "Consider using Azure AD B2B with conditional access policies.",
                )
            )

        # Check for users with no license (may indicate orphaned accounts)
        no_license = by_license.get("none", 0)
        if no_license > 0:
            findings.append(
                _finding(
                    "(Organization)",
                    "User Licensing",
                    "Organization",
                    "low",
                    f"{no_license} users have no license assigned (stakeholder-level or orphaned)",
                    "Review users with no license. Remove accounts that are no longer needed.",
                )
            )

    # 3. Service connection checks (real per-project data)
    total_endpoints = 0
    shared_endpoints = 0
    for project_name, endpoints in service_endpoints_by_project.items():
        total_endpoints += len(endpoints)
        for ep in endpoints:
            if ep.get("is_shared"):
                shared_endpoints += 1
                findings.append(
                    _finding(
                        project_name,
                        ep.get("name", "Unknown"),
                        "Service Connection",
                        "medium",
                        f"Service connection '{ep.get('name', '')}' (type: {ep.get('type', '')}) is shared across projects",
                        "Review if sharing is necessary. Restrict service connections to specific pipelines. "
                        "Use Managed Identities where possible.",
                    )
                )

    if total_endpoints > 0:
        findings.append(
            _finding(
                "(Organization)",
                "Service Connections",
                "Organization",
                "info",
                f"Found {total_endpoints} service connections across all projects "
                f"({shared_endpoints} shared across projects)",
                "Review all service connections regularly. Rotate credentials. Remove unused connections. "
                "See: https://learn.microsoft.com/en-us/azure/devops/pipelines/library/service-endpoints",
            )
        )
    elif total_users > 0:
        findings.append(
            _finding(
                "(Organization)",
                "Service Connections",
                "Organization",
                "info",
                "No service connections found in any project",
                "This may be expected for early-stage orgs. Set up service connections when pipelines need to deploy.",
            )
        )

    return SecurityReport(
        repos_with_branch_policies=repos_with_policies,
        repos_without_branch_policies=repos_without_policies,
        repos_requiring_reviewers=repos_requiring_reviewers,
        repos_with_direct_push_to_main=repos_with_direct_push,
        policy_details=policy_details,
        findings=findings,
    )

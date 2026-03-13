"""Organization overview analysis — project, repo, pipeline counts."""

from ado_analyzer.models import AdoPipeline, AdoProject, AdoRepository, OrgOverview


def build_org_overview(
    org_name: str,
    projects: list[AdoProject],
    all_repos: list[AdoRepository],
    all_pipelines: list[AdoPipeline],
) -> OrgOverview:
    """Build the organization-level overview report."""
    active = [r for r in all_repos if not r.is_disabled]
    empty = [r for r in all_repos if r.size == 0 and not r.default_branch]
    disabled = [r for r in all_repos if r.is_disabled]
    forked = [r for r in all_repos if r.is_fork]

    return OrgOverview(
        org_name=org_name,
        total_projects=len(projects),
        total_repos=len(all_repos),
        total_pipelines=len(all_pipelines),
        total_active_repos=len(active) - len(empty),
        total_empty_repos=len(empty),
        total_disabled_repos=len(disabled),
        total_forked_repos=len(forked),
        projects=projects,
    )

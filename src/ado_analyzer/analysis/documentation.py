"""Documentation quality analysis — README presence, descriptions, wiki."""

from ado_analyzer.models import AdoProject, AdoRepoStats, DocumentationReport


def build_documentation_report(
    repo_stats: list[AdoRepoStats],
    projects: list[AdoProject],
) -> DocumentationReport:
    """Build documentation quality report."""
    non_empty = [r for r in repo_stats if not r.is_empty]
    total = len(non_empty)

    with_readme = [r for r in non_empty if r.has_readme]
    without_readme = [r for r in non_empty if not r.has_readme]

    # Check project descriptions
    repos_with_desc = []
    repos_without_desc = []
    project_desc_map = {p.name: bool(p.description) for p in projects}

    for r in non_empty:
        if project_desc_map.get(r.project_name, False):
            repos_with_desc.append(r)
        else:
            repos_without_desc.append(r)

    readme_pct = (len(with_readme) / total * 100) if total else 0.0
    desc_pct = (len(repos_with_desc) / total * 100) if total else 0.0

    return DocumentationReport(
        total_repos=total,
        repos_with_readme=len(with_readme),
        repos_without_readme=[r.repo_name for r in without_readme],
        repos_with_description=len(repos_with_desc),
        repos_without_description=[r.project_name for r in repos_without_desc],
        readme_percentage=round(readme_pct, 1),
        description_percentage=round(desc_pct, 1),
    )

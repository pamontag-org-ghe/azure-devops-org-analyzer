"""Activity analysis — commit frequency, PR activity, stale repos."""

from datetime import UTC, datetime

from ado_analyzer.models import ActivityReport, AdoRepoStats


def build_activity_report(
    repo_stats: list[AdoRepoStats],
    stale_threshold_days: int = 90,
) -> ActivityReport:
    """Build the activity report from per-repo stats."""
    total_commits = sum(r.commit_count for r in repo_stats)
    total_prs = sum(r.total_pr_count for r in repo_stats)
    total_open_prs = sum(r.open_pr_count for r in repo_stats)

    now = datetime.now(UTC)

    stale = []
    active = []
    for r in repo_stats:
        if r.is_empty:
            continue
        if r.last_commit_date:
            age = (now - r.last_commit_date).days
            r.last_commit_age_days = age
            if age > stale_threshold_days:
                stale.append(r)
            else:
                active.append(r)
        else:
            stale.append(r)

    # Sort most active by commit count descending
    most_active = sorted(active, key=lambda x: x.commit_count, reverse=True)[:10]

    # Sort stale by last commit age descending
    stale.sort(key=lambda x: x.last_commit_age_days or 99999, reverse=True)

    return ActivityReport(
        total_commits=total_commits,
        total_prs=total_prs,
        total_open_prs=total_open_prs,
        active_repos=[r.repo_name for r in active],
        stale_repos=stale,
        most_active_repos=most_active,
        repo_stats=repo_stats,
    )

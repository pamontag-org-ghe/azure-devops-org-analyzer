"""Tests for analysis modules."""

from ado_analyzer.analysis.activity import build_activity_report
from ado_analyzer.analysis.documentation import build_documentation_report
from ado_analyzer.analysis.overview import build_org_overview
from ado_analyzer.analysis.pipelines import build_pipeline_health_report
from ado_analyzer.analysis.repos import build_repo_health_report
from ado_analyzer.analysis.security import build_security_report


def test_build_org_overview(sample_projects, sample_repos, sample_pipelines):
    overview = build_org_overview("test-org", sample_projects, sample_repos, sample_pipelines)
    assert overview.org_name == "test-org"
    assert overview.total_projects == 2
    assert overview.total_repos == 3
    assert overview.total_pipelines == 2
    assert overview.total_empty_repos >= 1


def test_build_activity_report(sample_repo_stats):
    report = build_activity_report(sample_repo_stats, stale_threshold_days=90)
    assert report.total_commits == 55  # 50 + 5
    assert report.total_prs == 12  # 10 + 2
    assert report.total_open_prs == 2
    assert len(report.stale_repos) >= 1  # web-frontend is stale (164 days)
    assert len(report.most_active_repos) >= 1


def test_build_repo_health_report(sample_repo_stats):
    report = build_repo_health_report(sample_repo_stats)
    assert report.total_repos == 2  # non-empty
    assert report.repos_with_readme == 1
    assert report.repos_with_gitignore == 2
    assert "web-frontend" in report.repos_as_doc_storage
    assert "empty-repo" in report.empty_repos


def test_build_pipeline_health_report(sample_pipelines, sample_build_runs):
    report = build_pipeline_health_report(sample_pipelines, sample_build_runs)
    assert report.total_pipelines == 2
    assert report.total_runs == 3
    assert report.successful_runs == 2
    assert report.failed_runs == 1
    assert 60 < report.success_rate < 70  # 2/3 = 66.7%
    assert report.avg_duration_seconds > 0


def test_build_security_report_no_policies(sample_repo_stats):
    report = build_security_report(sample_repo_stats, {})
    # Without policies, non-empty repos should have findings
    non_empty = [r for r in sample_repo_stats if not r.is_empty]
    assert report.repos_without_branch_policies == len(non_empty)
    assert len(report.findings) > 0


def test_build_documentation_report(sample_repo_stats, sample_projects):
    report = build_documentation_report(sample_repo_stats, sample_projects)
    assert report.total_repos == 2
    assert report.repos_with_readme == 1
    assert "web-frontend" in report.repos_without_readme
    assert report.readme_percentage == 50.0

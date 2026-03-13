"""Tests for data models."""

from datetime import UTC, datetime

from ado_analyzer.models import (
    AdoBuildRun,
    AdoCommit,
    AdoProject,
    AdoPullRequest,
    AdoRepository,
    AdoRepoStats,
    AnalysisResult,
    OrgOverview,
)


def test_commit_short_id():
    c = AdoCommit(
        commit_id="abc123def456789",
        message="test",
        author_name="test",
    )
    assert c.short_id == "abc123d"


def test_build_run_duration():
    run = AdoBuildRun(
        id=1,
        status="completed",
        result="succeeded",
        start_time=datetime(2026, 3, 10, 10, 0, tzinfo=UTC),
        finish_time=datetime(2026, 3, 10, 10, 5, tzinfo=UTC),
    )
    assert run.duration_seconds == 300.0


def test_build_run_no_duration():
    run = AdoBuildRun(id=2, status="inProgress")
    assert run.duration_seconds is None


def test_project_model():
    p = AdoProject(
        id="p1",
        name="TestProject",
        description="A test project",
    )
    assert p.name == "TestProject"
    assert p.state == "wellFormed"
    assert p.visibility == "private"


def test_repo_model():
    r = AdoRepository(
        id="r1",
        name="test-repo",
        project_name="TestProject",
        project_id="p1",
        default_branch="main",
        size=1000,
    )
    assert r.name == "test-repo"
    assert not r.is_disabled
    assert not r.is_fork


def test_pr_model():
    pr = AdoPullRequest(
        pull_request_id=1,
        title="Test PR",
        status="active",
        created_by="user",
        source_branch="feature/test",
        target_branch="main",
        repo_name="test-repo",
    )
    assert pr.status == "active"
    assert pr.reviewers == []


def test_repo_stats():
    stats = AdoRepoStats(
        repo_name="test",
        repo_id="r1",
        project_name="proj",
        has_readme=True,
        has_gitignore=False,
    )
    assert stats.has_readme
    assert not stats.has_gitignore
    assert not stats.is_empty


def test_analysis_result_export():
    result = AnalysisResult(
        org_name="test-org",
        overview=OrgOverview(org_name="test-org", total_projects=2),
    )
    data = result.to_export_dict()
    assert data["org_name"] == "test-org"
    assert data["overview"]["total_projects"] == 2
    assert "activity" in data
    assert "security" in data

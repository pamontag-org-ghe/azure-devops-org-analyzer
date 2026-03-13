"""Shared test fixtures for ado-org-analyzer."""

from datetime import UTC, datetime

import pytest

from ado_analyzer.models import (
    AdoBuildRun,
    AdoCommit,
    AdoPipeline,
    AdoProject,
    AdoPullRequest,
    AdoRepository,
    AdoRepoStats,
)


@pytest.fixture
def sample_projects() -> list[AdoProject]:
    return [
        AdoProject(
            id="p1",
            name="ProjectAlpha",
            description="Main project",
            state="wellFormed",
            visibility="private",
        ),
        AdoProject(
            id="p2",
            name="ProjectBeta",
            description=None,
            state="wellFormed",
            visibility="private",
        ),
    ]


@pytest.fixture
def sample_repos() -> list[AdoRepository]:
    return [
        AdoRepository(
            id="r1",
            name="api-service",
            project_name="ProjectAlpha",
            project_id="p1",
            default_branch="main",
            size=5000,
        ),
        AdoRepository(
            id="r2",
            name="web-frontend",
            project_name="ProjectAlpha",
            project_id="p1",
            default_branch="main",
            size=12000,
        ),
        AdoRepository(
            id="r3",
            name="empty-repo",
            project_name="ProjectBeta",
            project_id="p2",
            default_branch=None,
            size=0,
        ),
    ]


@pytest.fixture
def sample_pipelines() -> list[AdoPipeline]:
    return [
        AdoPipeline(
            id=1,
            name="CI Build",
            project_name="ProjectAlpha",
            pipeline_type="build",
        ),
        AdoPipeline(
            id=2,
            name="Deploy Prod",
            project_name="ProjectAlpha",
            pipeline_type="release",
        ),
    ]


@pytest.fixture
def sample_commits() -> list[AdoCommit]:
    return [
        AdoCommit(
            commit_id="abc123def456",
            message="feat: add user auth",
            author_name="Alice",
            author_email="alice@example.com",
            author_date=datetime(2026, 3, 10, tzinfo=UTC),
            repo_name="api-service",
        ),
        AdoCommit(
            commit_id="def789ghi012",
            message="fix: login redirect",
            author_name="Bob",
            author_email="bob@example.com",
            author_date=datetime(2026, 3, 5, tzinfo=UTC),
            repo_name="api-service",
        ),
    ]


@pytest.fixture
def sample_prs() -> list[AdoPullRequest]:
    return [
        AdoPullRequest(
            pull_request_id=101,
            title="Add authentication",
            status="active",
            created_by="Alice",
            source_branch="feature/auth",
            target_branch="main",
            repo_name="api-service",
        ),
        AdoPullRequest(
            pull_request_id=102,
            title="Update docs",
            status="completed",
            created_by="Bob",
            source_branch="docs/update",
            target_branch="main",
            repo_name="api-service",
        ),
    ]


@pytest.fixture
def sample_build_runs() -> list[AdoBuildRun]:
    return [
        AdoBuildRun(
            id=1001,
            build_number="20260310.1",
            status="completed",
            result="succeeded",
            start_time=datetime(2026, 3, 10, 10, 0, tzinfo=UTC),
            finish_time=datetime(2026, 3, 10, 10, 5, tzinfo=UTC),
            definition_name="CI Build",
        ),
        AdoBuildRun(
            id=1002,
            build_number="20260310.2",
            status="completed",
            result="failed",
            start_time=datetime(2026, 3, 10, 11, 0, tzinfo=UTC),
            finish_time=datetime(2026, 3, 10, 11, 10, tzinfo=UTC),
            definition_name="CI Build",
        ),
        AdoBuildRun(
            id=1003,
            build_number="20260310.3",
            status="completed",
            result="succeeded",
            start_time=datetime(2026, 3, 10, 12, 0, tzinfo=UTC),
            finish_time=datetime(2026, 3, 10, 12, 3, tzinfo=UTC),
            definition_name="Deploy Prod",
        ),
    ]


@pytest.fixture
def sample_repo_stats() -> list[AdoRepoStats]:
    return [
        AdoRepoStats(
            repo_name="api-service",
            repo_id="r1",
            project_name="ProjectAlpha",
            default_branch="main",
            size_bytes=5000,
            branch_count=5,
            last_commit_date=datetime(2026, 3, 10, tzinfo=UTC),
            last_commit_age_days=3,
            commit_count=50,
            open_pr_count=2,
            total_pr_count=10,
            has_readme=True,
            has_gitignore=True,
            non_code_file_ratio=0.1,
        ),
        AdoRepoStats(
            repo_name="web-frontend",
            repo_id="r2",
            project_name="ProjectAlpha",
            default_branch="main",
            size_bytes=12000,
            branch_count=3,
            last_commit_date=datetime(2025, 10, 1, tzinfo=UTC),
            last_commit_age_days=164,
            commit_count=5,
            open_pr_count=0,
            total_pr_count=2,
            has_readme=False,
            has_gitignore=True,
            non_code_file_ratio=0.6,
        ),
        AdoRepoStats(
            repo_name="empty-repo",
            repo_id="r3",
            project_name="ProjectBeta",
            is_empty=True,
        ),
    ]

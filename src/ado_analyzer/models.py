"""Data models for Azure DevOps Organization Analyzer."""

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

# ── Enums ──────────────────────────────────────────────────────────────────


class SeverityLevel(StrEnum):
    """Severity levels for findings."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class RiskLevel(StrEnum):
    """Risk levels for assessments."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ── Azure DevOps Raw Data ─────────────────────────────────────────────────


class AdoProject(BaseModel):
    """An Azure DevOps project."""

    id: str
    name: str
    description: str | None = None
    state: str = "wellFormed"
    url: str = ""
    visibility: str = "private"
    last_update_time: datetime | None = None


class AdoRepository(BaseModel):
    """An Azure DevOps Git repository."""

    id: str
    name: str
    project_name: str
    project_id: str
    url: str = ""
    web_url: str = ""
    default_branch: str | None = None
    size: int = 0
    is_disabled: bool = False
    is_fork: bool = False


class AdoBranch(BaseModel):
    """A Git branch in Azure DevOps."""

    name: str
    repo_id: str
    repo_name: str
    object_id: str = ""
    creator: str | None = None
    is_default: bool = False


class AdoCommit(BaseModel):
    """A Git commit in Azure DevOps."""

    commit_id: str
    short_id: str = ""
    message: str = ""
    author_name: str = ""
    author_email: str = ""
    author_date: datetime | None = None
    committer_name: str = ""
    committer_date: datetime | None = None
    url: str = ""
    change_counts: dict[str, int] = Field(default_factory=dict)
    repo_name: str = ""

    def model_post_init(self, _ctx: object) -> None:
        if not self.short_id:
            self.short_id = self.commit_id[:7]


class AdoPullRequest(BaseModel):
    """A pull request in Azure DevOps."""

    pull_request_id: int
    title: str = ""
    description: str | None = None
    status: str = "active"
    created_by: str = ""
    creation_date: datetime | None = None
    closed_date: datetime | None = None
    source_branch: str = ""
    target_branch: str = ""
    merge_status: str = ""
    repo_name: str = ""
    reviewers: list[str] = Field(default_factory=list)
    labels: list[str] = Field(default_factory=list)


class AdoPipeline(BaseModel):
    """An Azure DevOps pipeline (build definition)."""

    id: int
    name: str
    project_name: str
    folder: str = "\\"
    url: str = ""
    pipeline_type: str = "unknown"
    created_date: datetime | None = None
    queue_status: str = ""


class AdoBuildRun(BaseModel):
    """A single build/pipeline run."""

    id: int
    build_number: str = ""
    status: str = ""
    result: str = ""
    start_time: datetime | None = None
    finish_time: datetime | None = None
    source_branch: str = ""
    source_version: str = ""
    definition_name: str = ""
    requested_by: str = ""
    url: str = ""

    @property
    def duration_seconds(self) -> float | None:
        if self.start_time and self.finish_time:
            return (self.finish_time - self.start_time).total_seconds()
        return None


class AdoBranchPolicy(BaseModel):
    """A branch policy configuration."""

    id: int
    policy_type: str = ""
    policy_type_display: str = ""
    is_enabled: bool = True
    is_blocking: bool = False
    scope_ref_name: str | None = None
    scope_match_kind: str = ""
    settings: dict[str, Any] = Field(default_factory=dict)


class AdoRepoStats(BaseModel):
    """Aggregated stats for a single repository."""

    repo_name: str
    repo_id: str
    project_name: str
    default_branch: str | None = None
    size_bytes: int = 0
    branch_count: int = 0
    last_commit_date: datetime | None = None
    last_commit_age_days: int | None = None
    commit_count: int = 0
    open_pr_count: int = 0
    total_pr_count: int = 0
    has_readme: bool = False
    has_gitignore: bool = False
    non_code_file_ratio: float = 0.0
    large_files: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    is_empty: bool = False
    direct_push_to_main_count: int = 0


# ── Analysis Reports ──────────────────────────────────────────────────────


class OrgOverview(BaseModel):
    """Organization-level summary."""

    org_name: str
    total_projects: int = 0
    total_repos: int = 0
    total_pipelines: int = 0
    total_active_repos: int = 0
    total_empty_repos: int = 0
    total_disabled_repos: int = 0
    total_forked_repos: int = 0
    projects: list[AdoProject] = Field(default_factory=list)
    llm_summary: str = ""


class ActivityReport(BaseModel):
    """Activity analysis across the organization."""

    total_commits: int = 0
    total_prs: int = 0
    total_open_prs: int = 0
    active_repos: list[str] = Field(default_factory=list)
    stale_repos: list[AdoRepoStats] = Field(default_factory=list)
    most_active_repos: list[AdoRepoStats] = Field(default_factory=list)
    repo_stats: list[AdoRepoStats] = Field(default_factory=list)
    llm_summary: str = ""


class RepoHealthReport(BaseModel):
    """Repository health analysis."""

    total_repos: int = 0
    repos_with_readme: int = 0
    repos_with_gitignore: int = 0
    repos_as_doc_storage: list[str] = Field(default_factory=list)
    repos_with_large_files: list[str] = Field(default_factory=list)
    empty_repos: list[str] = Field(default_factory=list)
    repo_details: list[AdoRepoStats] = Field(default_factory=list)
    llm_summary: str = ""


class PipelineHealthReport(BaseModel):
    """Pipeline performance analysis."""

    total_pipelines: int = 0
    total_runs: int = 0
    successful_runs: int = 0
    failed_runs: int = 0
    avg_duration_seconds: float = 0.0
    success_rate: float = 0.0
    slowest_pipelines: list[dict[str, Any]] = Field(default_factory=list)
    failing_pipelines: list[dict[str, Any]] = Field(default_factory=list)
    pipeline_details: list[dict[str, Any]] = Field(default_factory=list)
    llm_summary: str = ""


class SecurityReport(BaseModel):
    """Security analysis of the organization."""

    repos_with_branch_policies: int = 0
    repos_without_branch_policies: int = 0
    repos_requiring_reviewers: int = 0
    repos_with_direct_push_to_main: list[str] = Field(default_factory=list)
    policy_details: list[dict[str, Any]] = Field(default_factory=list)
    findings: list[dict[str, Any]] = Field(default_factory=list)
    llm_summary: str = ""


class BranchHygieneReport(BaseModel):
    """Branch hygiene analysis."""

    total_branches: int = 0
    stale_branches: list[dict[str, Any]] = Field(default_factory=list)
    repos_with_direct_main_commits: list[str] = Field(default_factory=list)
    repos_without_feature_branches: list[str] = Field(default_factory=list)
    naming_convention_violations: list[dict[str, Any]] = Field(default_factory=list)
    llm_summary: str = ""


class DocumentationReport(BaseModel):
    """Documentation quality analysis."""

    total_repos: int = 0
    repos_with_readme: int = 0
    repos_without_readme: list[str] = Field(default_factory=list)
    repos_with_description: int = 0
    repos_without_description: list[str] = Field(default_factory=list)
    readme_percentage: float = 0.0
    description_percentage: float = 0.0
    llm_summary: str = ""


# ── Complete Result ───────────────────────────────────────────────────────


class AnalysisResult(BaseModel):
    """Complete organization analysis result."""

    org_name: str
    analysis_date: datetime = Field(default_factory=datetime.now)
    overview: OrgOverview = Field(default_factory=lambda: OrgOverview(org_name=""))
    activity: ActivityReport = Field(default_factory=ActivityReport)
    repo_health: RepoHealthReport = Field(default_factory=RepoHealthReport)
    pipeline_health: PipelineHealthReport = Field(default_factory=PipelineHealthReport)
    security: SecurityReport = Field(default_factory=SecurityReport)
    branch_hygiene: BranchHygieneReport = Field(default_factory=BranchHygieneReport)
    documentation: DocumentationReport = Field(default_factory=DocumentationReport)
    executive_summary: str = ""

    def to_export_dict(self) -> dict[str, Any]:
        """Convert to a dictionary suitable for JSON export."""
        return self.model_dump(mode="json")

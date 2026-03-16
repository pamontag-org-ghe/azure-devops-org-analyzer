"""Copilot SDK–powered analysis engine for Azure DevOps organizations.

Orchestrates Azure DevOps data fetching and LLM calls to produce
a complete AnalysisResult with AI-powered insights.
"""

import asyncio
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ado_analyzer.analysis.activity import build_activity_report
from ado_analyzer.analysis.branches import build_branch_hygiene_report
from ado_analyzer.analysis.documentation import build_documentation_report
from ado_analyzer.analysis.overview import build_org_overview
from ado_analyzer.analysis.pipelines import build_pipeline_health_report
from ado_analyzer.analysis.repos import build_repo_health_report
from ado_analyzer.analysis.security import build_security_report
from ado_analyzer.fetcher import AzureDevOpsFetcher
from ado_analyzer.models import (
    AdoBuildRun,
    AdoCommit,
    AdoPipeline,
    AdoPullRequest,
    AdoRepository,
    AdoRepoStats,
    AnalysisResult,
)


class Analyzer:
    """End-to-end Azure DevOps org analysis powered by Copilot SDK."""

    def __init__(
        self,
        organization: str,
        pat: str | None = None,
        model: str = "gpt-4.1",
        on_status: Callable[[str, int], None] | None = None,
    ) -> None:
        self.organization = organization
        self.pat = pat or os.environ.get("AZURE_DEVOPS_PAT") or None
        self.model = model
        self._on_status = on_status or (lambda _msg, _pct: None)
        self._fetcher = AzureDevOpsFetcher(organization=organization, pat=self.pat)
        self._copilot_client: object | None = None
        self._copilot_session: object | None = None

    # ── Status helper ─────────────────────────────────────────────────────

    def _status(self, msg: str, pct: int) -> None:
        self._on_status(msg, pct)

    # ── Copilot SDK lifecycle ─────────────────────────────────────────────

    async def _ensure_copilot(self) -> None:
        """Lazily start the CopilotClient and create a session."""
        if self._copilot_session is not None:
            return
        import stat
        import tempfile

        from copilot import (  # type: ignore[import-untyped]
            CopilotClient,
            PermissionHandler,
        )

        # Fix execute permission if needed
        try:
            import copilot.bin as _bin_pkg

            cli_bin = Path(_bin_pkg.__file__).parent / "copilot"
            if cli_bin.exists() and not os.access(cli_bin, os.X_OK):
                cli_bin.chmod(
                    cli_bin.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
                )
        except Exception:
            pass

        copilot_cwd = tempfile.mkdtemp(prefix="adoanalyzer-copilot-")
        self._copilot_client = CopilotClient({"cwd": copilot_cwd})
        await self._copilot_client.start()  # type: ignore[union-attr]

        async def deny_all_tools(_input: dict, _invocation: object) -> dict:  # type: ignore[type-arg]
            return {"permissionDecision": "deny"}

        self._copilot_session = await self._copilot_client.create_session(  # type: ignore[union-attr]
            {
                "model": self.model,
                "infinite_sessions": {"enabled": False},
                "on_permission_request": PermissionHandler.approve_all,
                "system_message": {
                    "content": (
                        "You are a DevOps analysis assistant for the Azure DevOps Organization Analyzer tool. "
                        "You ONLY analyze data provided to you in the prompt. "
                        "You NEVER use tools, browse the filesystem, run commands, or "
                        "access external resources. You respond ONLY with the requested "
                        "format (JSON or plain text). Be concise, precise, and actionable."
                    ),
                },
                "hooks": {"on_pre_tool_use": deny_all_tools},
            }
        )

    async def _ask_llm(self, prompt: str) -> str:
        """Send a prompt to Copilot and collect the full response."""
        await self._ensure_copilot()
        session = self._copilot_session
        done = asyncio.Event()
        result_parts: list[str] = []

        def _on_event(event: object) -> None:
            etype = getattr(getattr(event, "type", None), "value", "")
            data = getattr(event, "data", None)
            if etype == "assistant.message" and data:
                content = getattr(data, "content", "") or ""
                if content:
                    result_parts.append(content)
                done.set()
            elif etype == "session.idle":
                done.set()

        unsubscribe = session.on(_on_event)  # type: ignore[union-attr]
        try:
            await session.send({"prompt": prompt})  # type: ignore[union-attr]
            await done.wait()
        finally:
            if callable(unsubscribe):
                unsubscribe()

        return "".join(result_parts).strip()

    async def close(self) -> None:
        """Tear down resources."""
        import contextlib

        await self._fetcher.close()
        if self._copilot_session:
            with contextlib.suppress(Exception):
                await self._copilot_session.destroy()  # type: ignore[union-attr]
        if self._copilot_client:
            with contextlib.suppress(Exception):
                await self._copilot_client.stop()  # type: ignore[union-attr]

    # ── Full analysis pipeline ────────────────────────────────────────────

    async def analyze(self) -> AnalysisResult:
        """Run the entire organization analysis pipeline."""
        since = datetime.now(UTC) - timedelta(days=90)

        # 1. Fetch projects
        self._status("Fetching projects …", 2)
        projects = await self._fetcher.fetch_projects()
        num_projects = max(len(projects), 1)

        # Progress allocation:
        #   Fetching projects: 0-5%
        #   Org-level checks:  5-8%
        #   Per-project data:  8-60%  (52% spread across N projects)
        #   Build reports:     60-75% (7 steps)
        #   AI insights:       75-95% (7 steps)
        #   Done:              100%

        # 2a. Organization-level security checks
        self._status("Checking audit logging …", 5)
        audit_log_accessible = await self._fetcher.check_audit_log_accessible()

        self._status("Fetching user entitlements …", 6)
        user_entitlements = await self._fetcher.fetch_user_entitlements()

        # 2b. Fetch repos, pipelines per project
        all_repos: list[AdoRepository] = []
        all_pipelines: list[AdoPipeline] = []
        all_commits: list[AdoCommit] = []
        all_prs: list[AdoPullRequest] = []
        all_build_runs: list[AdoBuildRun] = []
        all_policies: dict[str, list] = {}
        repo_stats_list: list[AdoRepoStats] = []
        branches_by_repo: dict[str, list[dict[str, Any]]] = {}
        commits_by_repo: dict[str, list[AdoCommit]] = {}
        default_branches: dict[str, str] = {}
        pushes_to_main: dict[str, int] = {}
        service_endpoints_by_project: dict[str, list[dict[str, Any]]] = {}

        for i, project in enumerate(projects):
            pname = project.name
            proj_pct = 8 + int((i / num_projects) * 52)
            self._status(
                f"Analyzing project {i + 1}/{num_projects}: {pname} …",
                proj_pct,
            )

            # Repos
            repos = await self._fetcher.fetch_repositories(pname)
            all_repos.extend(repos)

            # Pipelines
            self._status(f"  Fetching pipelines for {pname} …", proj_pct)
            pipelines = await self._fetcher.fetch_pipelines(pname)
            all_pipelines.extend(pipelines)

            # Build runs (sample from project level)
            self._status(f"  Fetching build runs for {pname} …", proj_pct)
            runs = await self._fetcher.fetch_build_runs(pname, top=100, since=since)
            all_build_runs.extend(runs)

            # Branch policies
            self._status(f"  Fetching branch policies for {pname} …", proj_pct)
            policies = await self._fetcher.fetch_branch_policies(pname)
            all_policies[pname] = policies

            # Service connections
            endpoints = await self._fetcher.fetch_service_endpoints(pname)
            if endpoints:
                service_endpoints_by_project[pname] = endpoints

            # Per-repo analysis
            for repo in repos:
                is_empty = not repo.default_branch
                default_branch = repo.default_branch or "main"
                default_branches[repo.name] = default_branch

                if is_empty:
                    repo_stats_list.append(
                        AdoRepoStats(
                            repo_name=repo.name,
                            repo_id=repo.id,
                            project_name=pname,
                            is_empty=True,
                            size_bytes=repo.size,
                        )
                    )
                    continue

                # Commits
                commits = await self._fetcher.fetch_commits(
                    pname, repo.id, repo.name, since=since, top=100
                )
                all_commits.extend(commits)
                commits_by_repo[repo.name] = commits

                # PRs
                prs = await self._fetcher.fetch_pull_requests(
                    pname, repo.id, repo.name, status="all", top=100
                )
                all_prs.extend(prs)
                open_prs = [p for p in prs if p.status == "active"]

                # Branches
                branches = await self._fetcher.fetch_branches(pname, repo.id, repo.name)
                branches_by_repo[repo.name] = branches

                # Check README and .gitignore
                has_readme = await self._fetcher.check_file_exists(
                    pname, repo.id, "/README.md", default_branch
                )
                has_gitignore = await self._fetcher.check_file_exists(
                    pname, repo.id, "/.gitignore", default_branch
                )

                # Detect root items for non-code ratio
                root_items = await self._fetcher.fetch_repo_items(
                    pname, repo.id, "/", depth=1
                )
                non_code_count = 0
                large_files: list[str] = []
                total_files = 0
                for item in root_items:
                    if item.get("isFolder"):
                        continue
                    total_files += 1
                    path = item.get("path", "")
                    ext = "." + path.rsplit(".", 1)[-1].lower() if "." in path else ""
                    from ado_analyzer.analysis.repos import NON_CODE_EXTENSIONS

                    if ext in NON_CODE_EXTENSIONS:
                        non_code_count += 1

                non_code_ratio = (non_code_count / total_files) if total_files else 0.0

                # Last commit date
                last_commit_date = None
                last_commit_age_days = None
                if commits:
                    dates = [c.author_date for c in commits if c.author_date]
                    if dates:
                        last_commit_date = max(dates)
                        last_commit_age_days = (
                            datetime.now(UTC) - last_commit_date
                        ).days

                # Direct pushes to main (sample)
                pushes = await self._fetcher.fetch_pushes(
                    pname, repo.id, default_branch, top=20, since=since
                )
                direct_push_count = 0
                for push in pushes:
                    commits_in_push = push.get("commits", [])
                    if len(commits_in_push) == 1:
                        msg = commits_in_push[0].get("comment", "")
                        if not msg.startswith("Merge") and not msg.startswith("Merged"):
                            direct_push_count += 1
                pushes_to_main[repo.name] = direct_push_count

                repo_stats_list.append(
                    AdoRepoStats(
                        repo_name=repo.name,
                        repo_id=repo.id,
                        project_name=pname,
                        default_branch=default_branch,
                        size_bytes=repo.size,
                        branch_count=len(branches),
                        last_commit_date=last_commit_date,
                        last_commit_age_days=last_commit_age_days,
                        commit_count=len(commits),
                        open_pr_count=len(open_prs),
                        total_pr_count=len(prs),
                        has_readme=has_readme,
                        has_gitignore=has_gitignore,
                        non_code_file_ratio=round(non_code_ratio, 2),
                        large_files=large_files,
                        is_empty=False,
                        direct_push_to_main_count=direct_push_count,
                    )
                )

        # ── Build deterministic reports ───────────────────────────────────
        self._status("Building overview report …", 60)
        overview = build_org_overview(self.organization, projects, all_repos, all_pipelines)

        self._status("Building activity report …", 62)
        activity = build_activity_report(repo_stats_list)

        self._status("Building repository health report …", 64)
        repo_health = build_repo_health_report(repo_stats_list)

        self._status("Building pipeline health report …", 66)
        pipeline_health = build_pipeline_health_report(all_pipelines, all_build_runs)

        self._status("Building security report …", 68)
        # Build pipelines-by-project map for security checks
        pipelines_by_project: dict[str, list] = {}
        for p in all_pipelines:
            pipelines_by_project.setdefault(p.project_name, []).append(p)
        security = build_security_report(
            repo_stats_list,
            all_policies,
            pipelines_by_project,
            projects,
            audit_log_accessible=audit_log_accessible,
            user_entitlements=user_entitlements,
            service_endpoints_by_project=service_endpoints_by_project,
        )

        self._status("Building branch hygiene report …", 70)
        branch_hygiene = build_branch_hygiene_report(
            branches_by_repo, commits_by_repo, default_branches, pushes_to_main
        )

        self._status("Building documentation report …", 72)
        documentation = build_documentation_report(repo_stats_list, projects)

        # ── LLM-powered insights ─────────────────────────────────────────
        self._status("Generating AI insights for overview …", 75)
        overview.llm_summary = await self._generate_overview_insights(overview)

        self._status("Generating AI insights for activity …", 78)
        activity.llm_summary = await self._generate_activity_insights(activity)

        self._status("Generating AI insights for repo health …", 81)
        repo_health.llm_summary = await self._generate_repo_health_insights(repo_health)

        self._status("Generating AI insights for pipelines …", 84)
        pipeline_health.llm_summary = await self._generate_pipeline_insights(pipeline_health)

        self._status("Generating AI insights for security …", 87)
        security.llm_summary = await self._generate_security_insights(security)

        self._status("Generating AI insights for branch hygiene …", 90)
        branch_hygiene.llm_summary = await self._generate_branch_hygiene_insights(branch_hygiene)

        self._status("Generating AI insights for documentation …", 92)
        documentation.llm_summary = await self._generate_documentation_insights(documentation)

        self._status("Generating executive summary …", 95)
        executive_summary = await self._generate_executive_summary(
            overview, activity, repo_health, pipeline_health, security, branch_hygiene, documentation
        )

        self._status("Analysis complete!", 100)

        return AnalysisResult(
            org_name=self.organization,
            overview=overview,
            activity=activity,
            repo_health=repo_health,
            pipeline_health=pipeline_health,
            security=security,
            branch_hygiene=branch_hygiene,
            documentation=documentation,
            executive_summary=executive_summary,
        )

    # ── LLM insight generators ────────────────────────────────────────────

    async def _generate_overview_insights(self, overview: Any) -> str:
        prompt = f"""Analyze this Azure DevOps organization overview and provide a concise executive summary with key observations and recommendations.

Organization: {overview.org_name}
Total Projects: {overview.total_projects}
Total Repositories: {overview.total_repos}
Active Repositories: {overview.total_active_repos}
Empty Repositories: {overview.total_empty_repos}
Disabled Repositories: {overview.total_disabled_repos}
Forked Repositories: {overview.total_forked_repos}
Total Pipelines: {overview.total_pipelines}

Projects: {', '.join(p.name for p in overview.projects[:20])}

Provide:
1. A brief executive summary (2-3 sentences)
2. Key observations (bullet points)
3. Top recommendations (bullet points)

Respond in plain text, not JSON."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_activity_insights(self, activity: Any) -> str:
        stale_names = [r.repo_name for r in activity.stale_repos[:10]]
        active_names = [r.repo_name for r in activity.most_active_repos[:10]]
        prompt = f"""Analyze this Azure DevOps organization activity data and provide insights.

Total Commits (last 90 days): {activity.total_commits}
Total PRs: {activity.total_prs}
Open PRs: {activity.total_open_prs}
Active Repos: {len(activity.active_repos)}
Stale Repos (>90 days): {len(activity.stale_repos)}

Most Active Repos: {', '.join(active_names)}
Stale Repos: {', '.join(stale_names)}

Provide:
1. Activity health assessment (healthy/concerning/critical)
2. Key observations about activity patterns
3. Recommendations for improving activity and addressing stale repos

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_repo_health_insights(self, health: Any) -> str:
        prompt = f"""Analyze this repository health data for an Azure DevOps organization.

Total Repos (non-empty): {health.total_repos}
With README: {health.repos_with_readme}
With .gitignore: {health.repos_with_gitignore}
Used as Document Storage: {len(health.repos_as_doc_storage)} - {', '.join(health.repos_as_doc_storage[:5])}
With Large Files: {len(health.repos_with_large_files)} - {', '.join(health.repos_with_large_files[:5])}
Empty Repos: {len(health.empty_repos)} - {', '.join(health.empty_repos[:5])}

Provide:
1. Overall health assessment
2. Key concerns about repos used as document storage
3. Recommendations for improving repository hygiene

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_pipeline_insights(self, pipelines: Any) -> str:
        failing = [p["name"] for p in pipelines.failing_pipelines[:5]]
        slowest = [f"{p['name']} ({p['avg_duration_seconds']:.0f}s)" for p in pipelines.slowest_pipelines[:5]]
        prompt = f"""Analyze this pipeline performance data for an Azure DevOps organization.

Total Pipelines: {pipelines.total_pipelines}
Total Runs (last 90 days): {pipelines.total_runs}
Successful: {pipelines.successful_runs}
Failed: {pipelines.failed_runs}
Success Rate: {pipelines.success_rate}%
Avg Duration: {pipelines.avg_duration_seconds:.0f} seconds

Failing Pipelines (<50% success): {', '.join(failing) if failing else 'None'}
Slowest Pipelines: {', '.join(slowest) if slowest else 'None'}

Provide:
1. Pipeline health assessment
2. Key concerns about failing or slow pipelines
3. Recommendations for improving CI/CD reliability

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_security_insights(self, security: Any) -> str:
        prompt = f"""Analyze this security posture data for an Azure DevOps organization.

Repos with Branch Policies: {security.repos_with_branch_policies}
Repos without Branch Policies: {security.repos_without_branch_policies}
Repos Requiring Reviewers: {security.repos_requiring_reviewers}
Repos with Direct Push to Main: {len(security.repos_with_direct_push_to_main)} - {', '.join(security.repos_with_direct_push_to_main[:5])}

Security Findings: {len(security.findings)}
High Severity: {len([f for f in security.findings if f.get('severity') == 'high'])}
Medium Severity: {len([f for f in security.findings if f.get('severity') == 'medium'])}

Provide:
1. Security posture assessment (strong/moderate/weak/critical)
2. Key security risks
3. Priority recommendations for improving security

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_branch_hygiene_insights(self, hygiene: Any) -> str:
        prompt = f"""Analyze this branch hygiene data for an Azure DevOps organization.

Total Branches: {hygiene.total_branches}
Stale Branches: {len(hygiene.stale_branches)}
Repos with Direct Main Commits: {len(hygiene.repos_with_direct_main_commits)} - {', '.join(hygiene.repos_with_direct_main_commits[:5])}
Repos without Feature Branches: {len(hygiene.repos_without_feature_branches)} - {', '.join(hygiene.repos_without_feature_branches[:5])}
Naming Convention Violations: {len(hygiene.naming_convention_violations)}

Provide:
1. Branch hygiene assessment
2. Key concerns
3. Recommendations for better branching practices

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_documentation_insights(self, docs: Any) -> str:
        prompt = f"""Analyze this documentation quality data for an Azure DevOps organization.

Total Repos (non-empty): {docs.total_repos}
With README: {docs.repos_with_readme} ({docs.readme_percentage}%)
Without README: {len(docs.repos_without_readme)} - {', '.join(docs.repos_without_readme[:10])}
With Project Description: {docs.repos_with_description} ({docs.description_percentage}%)
Without Project Description: {len(docs.repos_without_description)} - {', '.join(docs.repos_without_description[:10])}

Provide:
1. Documentation quality assessment
2. Key gaps
3. Recommendations for improving documentation culture

Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"AI insights unavailable: {type(exc).__name__}: {exc}"

    async def _generate_executive_summary(
        self,
        overview: Any,
        activity: Any,
        repo_health: Any,
        pipeline_health: Any,
        security: Any,
        branch_hygiene: Any,
        documentation: Any,
    ) -> str:
        sev_counts: dict[str, int] = {}
        for f in security.findings:
            sev = f.get("severity", "info")
            sev_counts[sev] = sev_counts.get(sev, 0) + 1

        prompt = f"""You are writing an executive summary report for an Azure DevOps organization health assessment.
Write a comprehensive executive summary suitable for management and engineering leadership.

ORGANIZATION DATA:
- Organization: {overview.org_name}
- Projects: {overview.total_projects}, Repos: {overview.total_repos}, Pipelines: {overview.total_pipelines}
- Active Repos: {overview.total_active_repos}, Empty: {overview.total_empty_repos}, Disabled: {overview.total_disabled_repos}
- Commits (90d): {activity.total_commits}, PRs: {activity.total_prs}, Open PRs: {activity.total_open_prs}
- Stale Repos (>90d): {len(activity.stale_repos)}
- README coverage: {documentation.readme_percentage}%
- Pipeline success rate: {pipeline_health.success_rate}%, Avg duration: {pipeline_health.avg_duration_seconds:.0f}s
- Repos with branch policies: {security.repos_with_branch_policies}, Without: {security.repos_without_branch_policies}
- Repos requiring reviewers: {security.repos_requiring_reviewers}
- Direct pushes to main detected: {len(security.repos_with_direct_push_to_main)} repos
- Security findings: Critical={sev_counts.get('critical', 0)}, High={sev_counts.get('high', 0)}, Medium={sev_counts.get('medium', 0)}, Low={sev_counts.get('low', 0)}
- Branch naming violations: {len(branch_hygiene.naming_convention_violations)}
- Repos used as doc storage: {len(repo_health.repos_as_doc_storage)}

Write the summary with these sections:
1. OVERALL HEALTH RATING (Healthy / Needs Attention / At Risk / Critical)
2. KEY STRENGTHS (bullet points)
3. CRITICAL ISSUES REQUIRING IMMEDIATE ACTION (bullet points)
4. SECURITY POSTURE ASSESSMENT (paragraph)
5. RECOMMENDATIONS PRIORITIZED BY IMPACT (numbered list, top 5-7)
6. CONCLUSION (2-3 sentences)

Be specific, data-driven, and actionable. Reference actual numbers from the data.
Respond in plain text."""
        try:
            return await self._ask_llm(prompt)
        except Exception as exc:
            return f"Executive summary unavailable: {type(exc).__name__}: {exc}"

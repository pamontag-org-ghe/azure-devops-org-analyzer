"""Results screen — tabbed view with all analysis dimensions."""

from collections.abc import Generator
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import ScrollableContainer
from textual.screen import Screen
from textual.widget import Widget
from textual.widgets import (
    DataTable,
    Footer,
    Header,
    Label,
    Markdown,
    Static,
    TabbedContent,
    TabPane,
)

from ado_analyzer.exporter import (
    export_csv,
    export_excel,
    export_json,
    generate_html_report,
)
from ado_analyzer.models import AnalysisResult


class ResultsScreen(Screen):
    """Main results display with analysis tabs."""

    CSS = """
    ResultsScreen {
        layout: vertical;
    }
    #results-header {
        height: 3;
        background: $primary;
        color: $text;
        text-align: center;
        padding: 1 2;
        text-style: bold;
    }
    .section-title {
        text-style: bold;
        margin: 1 0;
        color: $secondary;
    }
    .insight-card {
        border: round $primary-lighten-2;
        padding: 1 2;
        margin: 1 0;
        background: $surface;
        height: auto;
    }
    #export-status {
        text-align: center;
        margin: 1;
        color: $success;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("b", "go_back", "Back"),
        ("e", "export", "Export"),
    ]

    def __init__(self, result: AnalysisResult) -> None:
        super().__init__()
        self.result = result

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static(
            f"📊  Analysis Results — {self.result.org_name}",
            id="results-header",
        )
        with TabbedContent():
            with TabPane("📊 Overview", id="tab-overview"), ScrollableContainer():
                yield from self._build_overview_tab()
            with TabPane("⚡ Activity", id="tab-activity"), ScrollableContainer():
                yield from self._build_activity_tab()
            with TabPane("📂 Repo Health", id="tab-repos"), ScrollableContainer():
                yield from self._build_repo_health_tab()
            with TabPane("🔄 Pipelines", id="tab-pipelines"), ScrollableContainer():
                yield from self._build_pipeline_tab()
            with TabPane("🔒 Security", id="tab-security"), ScrollableContainer():
                yield from self._build_security_tab()
            with TabPane("🌿 Branches", id="tab-branches"), ScrollableContainer():
                yield from self._build_branch_tab()
            with TabPane("📝 Docs", id="tab-docs"), ScrollableContainer():
                yield from self._build_docs_tab()
        yield Label("", id="export-status")
        yield Footer()

    # ── Tab builders ──────────────────────────────────────────────────────

    def _build_overview_tab(self) -> Generator[Widget, None, None]:
        o = self.result.overview
        yield Static(f"🏢 Organization: {o.org_name}", classes="section-title")
        yield Static(f"  Projects: {o.total_projects}")
        yield Static(f"  Repositories: {o.total_repos}")
        yield Static(f"  Active Repos: {o.total_active_repos}")
        yield Static(f"  Empty Repos: {o.total_empty_repos}")
        yield Static(f"  Disabled Repos: {o.total_disabled_repos}")
        yield Static(f"  Forked Repos: {o.total_forked_repos}")
        yield Static(f"  Pipelines: {o.total_pipelines}")

        if o.projects:
            yield Static("")
            yield Static("📁 Projects", classes="section-title")
            table = DataTable(id="projects-table")
            table.add_columns("Name", "Description", "Visibility", "State")
            for p in o.projects:
                table.add_row(
                    p.name,
                    (p.description or "—")[:80],
                    p.visibility,
                    p.state,
                )
            yield table

        if o.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(o.llm_summary, classes="insight-card")

    def _build_activity_tab(self) -> Generator[Widget, None, None]:
        a = self.result.activity
        yield Static("⚡ Activity Summary", classes="section-title")
        yield Static(f"  Total Commits (90d): {a.total_commits}")
        yield Static(f"  Total PRs: {a.total_prs}")
        yield Static(f"  Open PRs: {a.total_open_prs}")
        yield Static(f"  Active Repos: {len(a.active_repos)}")
        yield Static(f"  Stale Repos (>90d): {len(a.stale_repos)}")

        if a.most_active_repos:
            yield Static("")
            yield Static("🏆 Most Active Repos", classes="section-title")
            table = DataTable(id="active-repos-table")
            table.add_columns("Repo", "Project", "Commits", "Open PRs", "Last Commit Age")
            for r in a.most_active_repos:
                age = f"{r.last_commit_age_days}d" if r.last_commit_age_days is not None else "N/A"
                table.add_row(r.repo_name, r.project_name, str(r.commit_count), str(r.open_pr_count), age)
            yield table

        if a.stale_repos:
            yield Static("")
            yield Static("⚠️  Stale Repos (>90 days since last commit)", classes="section-title")
            table2 = DataTable(id="stale-repos-table")
            table2.add_columns("Repo", "Project", "Last Commit Age", "Commits")
            for r in a.stale_repos:
                age = f"{r.last_commit_age_days}d" if r.last_commit_age_days is not None else "Never"
                table2.add_row(r.repo_name, r.project_name, age, str(r.commit_count))
            yield table2

        # Full repo stats table
        non_empty_stats = [r for r in a.repo_stats if not r.is_empty]
        if non_empty_stats:
            yield Static("")
            yield Static("📋 All Repository Stats", classes="section-title")
            table3 = DataTable(id="all-repos-table")
            table3.add_columns("Repo", "Project", "Commits", "PRs", "Open PRs", "Branches", "Last Commit")
            for r in non_empty_stats:
                age = f"{r.last_commit_age_days}d ago" if r.last_commit_age_days is not None else "N/A"
                table3.add_row(
                    r.repo_name, r.project_name, str(r.commit_count),
                    str(r.total_pr_count), str(r.open_pr_count),
                    str(r.branch_count), age,
                )
            yield table3

        if a.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(a.llm_summary, classes="insight-card")

    def _build_repo_health_tab(self) -> Generator[Widget, None, None]:
        h = self.result.repo_health
        yield Static("📂 Repository Health", classes="section-title")
        yield Static(f"  Total Repos (non-empty): {h.total_repos}")
        yield Static(f"  With README: {h.repos_with_readme}")
        yield Static(f"  With .gitignore: {h.repos_with_gitignore}")
        yield Static(f"  Used as Doc Storage: {len(h.repos_as_doc_storage)}")
        yield Static(f"  With Large Files: {len(h.repos_with_large_files)}")
        yield Static(f"  Empty Repos: {len(h.empty_repos)}")

        if h.repo_details:
            yield Static("")
            yield Static("📋 Repository Details", classes="section-title")
            table = DataTable(id="repo-health-table")
            table.add_columns("Repo", "Project", "README", ".gitignore", "Non-code %", "Size (KB)")
            for r in h.repo_details:
                table.add_row(
                    r.repo_name, r.project_name,
                    "✅" if r.has_readme else "❌",
                    "✅" if r.has_gitignore else "❌",
                    f"{r.non_code_file_ratio:.0%}",
                    str(r.size_bytes // 1024),
                )
            yield table

        if h.repos_as_doc_storage:
            yield Static("")
            yield Static("📦 Repos Used as Document Storage (>50% non-code files)", classes="section-title")
            for name in h.repos_as_doc_storage:
                yield Static(f"  ⚠ {name}")

        if h.empty_repos:
            yield Static("")
            yield Static("🗑️  Empty Repos", classes="section-title")
            for name in h.empty_repos:
                yield Static(f"  • {name}")

        if h.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(h.llm_summary, classes="insight-card")

    def _build_pipeline_tab(self) -> Generator[Widget, None, None]:
        p = self.result.pipeline_health
        yield Static("🔄 Pipeline Performance", classes="section-title")
        yield Static(f"  Total Pipelines: {p.total_pipelines}")
        yield Static(f"  Total Runs (90d): {p.total_runs}")
        yield Static(f"  Success Rate: {p.success_rate}%")
        yield Static(f"  Avg Duration: {p.avg_duration_seconds:.0f}s")
        yield Static(f"  Failed Runs: {p.failed_runs}")

        if p.failing_pipelines:
            yield Static("")
            yield Static("❌ Failing Pipelines (<50% success)", classes="section-title")
            table = DataTable(id="failing-pipelines-table")
            table.add_columns("Pipeline", "Runs", "Success%", "Failed")
            for pp in p.failing_pipelines:
                table.add_row(pp["name"], str(pp["total_runs"]), f"{pp['success_rate']}%", str(pp["failed"]))
            yield table

        if p.slowest_pipelines:
            yield Static("")
            yield Static("🐌 Slowest Pipelines", classes="section-title")
            table2 = DataTable(id="slowest-pipelines-table")
            table2.add_columns("Pipeline", "Avg Duration", "Runs")
            for pp in p.slowest_pipelines:
                dur = f"{pp['avg_duration_seconds']:.0f}s"
                table2.add_row(pp["name"], dur, str(pp["total_runs"]))
            yield table2

        if p.pipeline_details:
            yield Static("")
            yield Static("📋 All Pipeline Details", classes="section-title")
            table3 = DataTable(id="all-pipelines-table")
            table3.add_columns("Pipeline", "Runs", "Succeeded", "Failed", "Success%", "Avg Duration")
            for pp in p.pipeline_details:
                table3.add_row(
                    pp["name"], str(pp["total_runs"]),
                    str(pp["succeeded"]), str(pp["failed"]),
                    f"{pp['success_rate']}%",
                    f"{pp['avg_duration_seconds']:.0f}s",
                )
            yield table3

        if p.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(p.llm_summary, classes="insight-card")

    def _build_security_tab(self) -> Generator[Widget, None, None]:
        s = self.result.security
        yield Static("🔒 Security Posture", classes="section-title")
        yield Static(f"  Repos with Branch Policies: {s.repos_with_branch_policies}")
        yield Static(f"  Repos without Policies: {s.repos_without_branch_policies}")
        yield Static(f"  Repos Requiring Reviewers: {s.repos_requiring_reviewers}")
        yield Static(f"  Direct Push to Main: {len(s.repos_with_direct_push_to_main)}")

        if s.repos_with_direct_push_to_main:
            yield Static("")
            yield Static("🚨 Repos with Direct Pushes to Main", classes="section-title")
            for name in s.repos_with_direct_push_to_main:
                yield Static(f"  ⚠ {name}")

        if s.policy_details:
            yield Static("")
            yield Static("🛡️ Branch Policy Coverage", classes="section-title")
            table_pol = DataTable(id="policy-details-table")
            table_pol.add_columns("Repo", "Project", "Policies", "Count")
            for pd in s.policy_details:
                table_pol.add_row(
                    pd.get("repo", ""), pd.get("project", ""),
                    ", ".join(pd.get("policies", [])),
                    str(pd.get("policy_count", 0)),
                )
            yield table_pol

        if s.findings:
            yield Static("")
            yield Static("⚠️  All Security Findings", classes="section-title")
            table = DataTable(id="security-findings-table")
            table.add_columns("Severity", "Category", "Project", "Object", "Finding")
            for f in s.findings:
                table.add_row(
                    f.get("severity", "").upper(),
                    f.get("object_category", "Repository"),
                    f.get("project", ""),
                    f.get("object", f.get("repo", "")),
                    f.get("finding", ""),
                )
            yield table

        if s.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(s.llm_summary, classes="insight-card")

    def _build_branch_tab(self) -> Generator[Widget, None, None]:
        b = self.result.branch_hygiene
        yield Static("🌿 Branch Hygiene", classes="section-title")
        yield Static(f"  Total Branches: {b.total_branches}")
        yield Static(f"  Non-Default Branches: {len(b.stale_branches)}")
        yield Static(f"  Direct Main Commits: {len(b.repos_with_direct_main_commits)} repos")
        yield Static(f"  No Feature Branches: {len(b.repos_without_feature_branches)} repos")
        yield Static(f"  Naming Violations: {len(b.naming_convention_violations)}")

        if b.repos_with_direct_main_commits:
            yield Static("")
            yield Static("🚨 Direct Commits to Main Branch", classes="section-title")
            for name in b.repos_with_direct_main_commits:
                yield Static(f"  ⚠ {name}")

        if b.repos_without_feature_branches:
            yield Static("")
            yield Static("📌 Repos without Feature Branches", classes="section-title")
            for name in b.repos_without_feature_branches:
                yield Static(f"  • {name}")

        if b.naming_convention_violations:
            yield Static("")
            yield Static("📛 Branch Naming Convention Issues", classes="section-title")
            table = DataTable(id="naming-table")
            table.add_columns("Repo", "Branch", "Issue", "Suggestion")
            for v in b.naming_convention_violations:
                table.add_row(
                    v.get("repo", ""), v.get("branch", ""),
                    v.get("issue", ""), v.get("suggestion", ""),
                )
            yield table

        if b.stale_branches:
            yield Static("")
            yield Static("🌿 Non-Default Branches", classes="section-title")
            table2 = DataTable(id="stale-branches-table")
            table2.add_columns("Repo", "Branch", "Creator")
            for sb in b.stale_branches:
                table2.add_row(sb.get("repo", ""), sb.get("branch", ""), sb.get("creator", ""))
            yield table2

        if b.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(b.llm_summary, classes="insight-card")

    def _build_docs_tab(self) -> Generator[Widget, None, None]:
        d = self.result.documentation
        yield Static("📝 Documentation Quality", classes="section-title")
        yield Static(f"  Total Repos: {d.total_repos}")
        yield Static(f"  With README: {d.repos_with_readme} ({d.readme_percentage}%)")
        yield Static(f"  With Project Description: {d.repos_with_description} ({d.description_percentage}%)")

        if d.repos_without_readme:
            yield Static("")
            yield Static("📭 Repos Missing README", classes="section-title")
            for name in d.repos_without_readme:
                yield Static(f"  • {name}")

        if d.repos_without_description:
            yield Static("")
            yield Static("📝 Projects Missing Description", classes="section-title")
            seen: set[str] = set()
            for name in d.repos_without_description:
                if name not in seen:
                    seen.add(name)
                    yield Static(f"  • {name}")

        if d.llm_summary:
            yield Static("")
            yield Static("🤖 AI Insights", classes="section-title")
            yield Markdown(d.llm_summary, classes="insight-card")

    # ── Actions ───────────────────────────────────────────────────────────

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def action_export(self) -> None:
        """Export results to JSON, CSV, Excel, and HTML."""
        try:
            output_dir = Path("output")
            json_path = export_json(self.result, output_dir)
            export_csv(self.result, output_dir)
            xlsx_path = export_excel(self.result, output_dir)
            html_path = generate_html_report(
                self.result, self.result.executive_summary, output_dir
            )
            msg = f"✅ Exported: {json_path.name}, {xlsx_path.name}, {html_path.name}"
            self.query_one("#export-status", Label).update(msg)
        except Exception as e:
            self.query_one("#export-status", Label).update(f"❌ Export failed: {e}")

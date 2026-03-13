"""Export analysis results to JSON, CSV, Excel, and HTML formats."""

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ado_analyzer.models import AnalysisResult

# Default output directory
DEFAULT_OUTPUT_DIR = Path("output")


def export_json(result: AnalysisResult, output_dir: Path = DEFAULT_OUTPUT_DIR) -> Path:
    """Export the full analysis result as JSON."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"ado_analysis_{result.org_name}_{timestamp}.json"
    filepath = output_dir / filename

    data = result.to_export_dict()
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    return filepath


def load_result(filepath: Path) -> AnalysisResult:
    """Load a previously saved analysis result from JSON."""
    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)
    return AnalysisResult.model_validate(data)


def list_saved_results(output_dir: Path = DEFAULT_OUTPUT_DIR) -> list[dict[str, Any]]:
    """List all saved analysis results in the output directory.

    Returns a list of dicts with 'path', 'org_name', 'timestamp', 'size'.
    """
    if not output_dir.exists():
        return []
    results = []
    for f in sorted(output_dir.glob("ado_analysis_*.json"), reverse=True):
        # Parse filename: ado_analysis_{org}_{timestamp}.json
        stem = f.stem  # e.g. "ado_analysis_myorg_20260313_102814"
        parts = stem.split("_", 3)  # ['ado', 'analysis', 'myorg', '20260313_102814']
        org_name = parts[2] if len(parts) > 2 else "unknown"
        ts_str = parts[3] if len(parts) > 3 else ""
        results.append({
            "path": f,
            "org_name": org_name,
            "timestamp": ts_str,
            "size_kb": round(f.stat().st_size / 1024, 1),
            "label": f"{org_name} ({ts_str.replace('_', ' ')})" if ts_str else org_name,
        })
    return results


def export_csv(result: AnalysisResult, output_dir: Path) -> list[Path]:
    """Export analysis results as multiple CSV files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = f"ado_analysis_{result.org_name}_{timestamp}"
    files: list[Path] = []

    # 1. Repository summary CSV
    repo_csv = output_dir / f"{prefix}_repos.csv"
    repo_fields = [
        "repo_name", "project_name", "default_branch", "size_bytes",
        "branch_count", "last_commit_date", "last_commit_age_days",
        "commit_count", "open_pr_count", "total_pr_count",
        "has_readme", "has_gitignore", "non_code_file_ratio",
        "is_empty", "direct_push_to_main_count",
    ]
    _write_csv(
        repo_csv,
        repo_fields,
        [_model_to_row(r, repo_fields) for r in result.activity.repo_stats],
    )
    files.append(repo_csv)

    # 2. Pipeline summary CSV
    pipeline_csv = output_dir / f"{prefix}_pipelines.csv"
    if result.pipeline_health.pipeline_details:
        pipeline_fields = list(result.pipeline_health.pipeline_details[0].keys())
        _write_csv(
            pipeline_csv,
            pipeline_fields,
            [_dict_to_row(p, pipeline_fields) for p in result.pipeline_health.pipeline_details],
        )
        files.append(pipeline_csv)

    # 3. Security findings CSV
    if result.security.findings:
        sec_csv = output_dir / f"{prefix}_security_findings.csv"
        sec_fields = ["repo", "project", "severity", "finding", "recommendation"]
        _write_csv(
            sec_csv,
            sec_fields,
            [_dict_to_row(f, sec_fields) for f in result.security.findings],
        )
        files.append(sec_csv)

    # 4. Branch hygiene CSV
    if result.branch_hygiene.naming_convention_violations:
        branch_csv = output_dir / f"{prefix}_branch_issues.csv"
        branch_fields = ["repo", "branch", "issue", "suggestion"]
        _write_csv(
            branch_csv,
            branch_fields,
            [_dict_to_row(v, branch_fields) for v in result.branch_hygiene.naming_convention_violations],
        )
        files.append(branch_csv)

    return files


def _write_csv(filepath: Path, fields: list[str], rows: list[list[Any]]) -> None:
    """Write a CSV file."""
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows)


def _model_to_row(model: Any, fields: list[str]) -> list[Any]:
    """Extract field values from a Pydantic model."""
    row = []
    for field in fields:
        val = getattr(model, field, "")
        if isinstance(val, list):
            val = "; ".join(str(v) for v in val)
        row.append(val)
    return row


def _dict_to_row(d: dict[str, Any], fields: list[str]) -> list[Any]:
    """Extract field values from a dict."""
    row = []
    for field in fields:
        val = d.get(field, "")
        if isinstance(val, list):
            val = "; ".join(str(v) for v in val)
        row.append(val)
    return row


# ── Excel Export ──────────────────────────────────────────────────────────


def export_excel(
    result: AnalysisResult, output_dir: Path = DEFAULT_OUTPUT_DIR
) -> Path:
    """Export analysis results as an Excel workbook with multiple sheets and auto-filters."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = output_dir / f"ado_analysis_{result.org_name}_{timestamp}.xlsx"

    wb = Workbook()

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_align = Alignment(horizontal="center", wrap_text=True)

    def _add_sheet(
        wb: Workbook,
        title: str,
        headers: list[str],
        rows: list[list[Any]],
        *,
        first: bool = False,
    ) -> None:
        if first:
            ws = wb.active
            ws.title = title
        else:
            ws = wb.create_sheet(title)

        # Write header row
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align

        # Write data rows
        for row_idx, row_data in enumerate(rows, 2):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)

        # Auto-filter
        if rows:
            last_col = get_column_letter(len(headers))
            ws.auto_filter.ref = f"A1:{last_col}{len(rows) + 1}"

        # Auto-width columns
        for col_idx in range(1, len(headers) + 1):
            max_len = len(str(headers[col_idx - 1]))
            for row_idx in range(2, min(len(rows) + 2, 102)):
                cell_val = ws.cell(row=row_idx, column=col_idx).value
                if cell_val:
                    max_len = max(max_len, min(len(str(cell_val)), 50))
            ws.column_dimensions[get_column_letter(col_idx)].width = max_len + 3

    # 1. Projects sheet
    project_rows = []
    for p in result.overview.projects:
        project_rows.append([
            p.name,
            p.description or "",
            p.visibility,
            p.state,
            "Yes" if not p.description else "No",
        ])
    _add_sheet(
        wb, "Projects",
        ["Project", "Description", "Visibility", "State", "MissingDescription"],
        project_rows, first=True,
    )

    # 2. Repositories - Most Active
    active_rows = []
    for r in result.activity.most_active_repos:
        age = f"{r.last_commit_age_days}d" if r.last_commit_age_days is not None else "N/A"
        active_rows.append([r.repo_name, r.project_name, r.commit_count, r.open_pr_count, age])
    _add_sheet(
        wb, "Repos - Most Active",
        ["Repo", "Project", "Commits", "OpenPRs", "Last Commit Age"],
        active_rows,
    )

    # 3. Repositories - Stale
    stale_rows = []
    for r in result.activity.stale_repos:
        age = f"{r.last_commit_age_days}d" if r.last_commit_age_days is not None else "Never"
        stale_rows.append([r.repo_name, r.project_name, age, r.commit_count])
    _add_sheet(
        wb, "Repos - Stale",
        ["Repo", "Project", "Last Commit Age", "Commits"],
        stale_rows,
    )

    # 4. Repositories - All
    all_repo_rows = []
    doc_storage_set = set(result.repo_health.repos_as_doc_storage)
    empty_set = set(result.repo_health.empty_repos)
    for r in result.activity.repo_stats:
        all_repo_rows.append([
            r.repo_name,
            r.project_name,
            r.commit_count,
            r.commit_count,  # commits in 90d window (same for now)
            r.total_pr_count,
            "Yes" if r.has_readme else "No",
            "Yes" if r.has_gitignore else "No",
            "Yes" if r.repo_name in doc_storage_set else "No",
            "Yes" if r.repo_name in empty_set or r.is_empty else "No",
        ])
    _add_sheet(
        wb, "Repos - All",
        ["Repo", "Project", "Commits", "Commits 90days", "PRs", "HasReadme", "HasGitIgnore", "UsedAsDocStorage", "Empty"],
        all_repo_rows,
    )

    # 5. Pipelines
    slowest_names = {p["name"] for p in result.pipeline_health.slowest_pipelines}
    pipeline_rows = []
    for pp in result.pipeline_health.pipeline_details:
        pipeline_rows.append([
            pp["name"],
            "",  # project not tracked per-pipeline detail; will be filled if available
            pp["total_runs"],
            pp["succeeded"],
            pp["failed"],
            f"{pp['success_rate']}%",
            f"{pp['avg_duration_seconds']:.0f}s",
            "Yes" if pp["name"] in slowest_names else "No",
        ])
    _add_sheet(
        wb, "Pipelines",
        ["Pipeline", "Project", "Runs", "Succeeded", "Failed", "Success %", "Avg Duration", "IsSlowPipeline"],
        pipeline_rows,
    )

    # 6. Security Findings
    sec_rows = []
    for f in result.security.findings:
        sec_rows.append([
            f.get("project", ""),
            f.get("object", f.get("repo", "")),
            f.get("object_category", "Repository"),
            f.get("severity", "").capitalize(),
            f.get("finding", ""),
            f.get("recommendation", ""),
        ])
    _add_sheet(
        wb, "Security Findings",
        ["Project", "Object", "ObjectCategory", "Severity", "Finding", "Recommendation"],
        sec_rows,
    )

    # 7. Branch Issues
    branch_rows = []
    # Naming violations
    for v in result.branch_hygiene.naming_convention_violations:
        branch_rows.append([
            "",  # project not in violation dict
            v.get("repo", ""),
            v.get("branch", ""),
            "",
            v.get("issue", ""),
            v.get("suggestion", ""),
        ])
    # Direct main commits
    for repo_name in result.branch_hygiene.repos_with_direct_main_commits:
        branch_rows.append([
            "",
            repo_name,
            "(default)",
            "",
            "Direct commits to main/default branch",
            "Use feature branches and pull requests for all changes.",
        ])
    # Repos without feature branches
    for repo_name in result.branch_hygiene.repos_without_feature_branches:
        branch_rows.append([
            "",
            repo_name,
            "(all)",
            "",
            "No feature branches — only default branch exists",
            "Adopt a branching strategy (e.g., GitFlow, trunk-based with short-lived branches).",
        ])
    # Non-default branches
    for sb in result.branch_hygiene.stale_branches:
        branch_rows.append([
            "",
            sb.get("repo", ""),
            sb.get("branch", ""),
            sb.get("creator", ""),
            "Non-default branch (review for staleness)",
            "Delete branches that have been merged or abandoned.",
        ])
    _add_sheet(
        wb, "Branch Issues",
        ["Project", "Repository", "Branch", "Creator", "Issue", "Recommended Fix"],
        branch_rows,
    )

    wb.save(filepath)
    return filepath


# ── HTML Executive Report ─────────────────────────────────────────────────


def generate_html_report(
    result: AnalysisResult,
    ai_executive_summary: str,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> Path:
    """Generate an executive HTML report with AI-powered summary."""
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = output_dir / f"ado_report_{result.org_name}_{timestamp}.html"

    o = result.overview
    a = result.activity
    h = result.repo_health
    p = result.pipeline_health
    s = result.security
    b = result.branch_hygiene
    d = result.documentation

    # Count findings by severity
    sev_counts: dict[str, int] = {}
    for f in s.findings:
        sev = f.get("severity", "info")
        sev_counts[sev] = sev_counts.get(sev, 0) + 1

    # Build security findings table rows
    sec_rows_html = ""
    for f in s.findings:
        sev = f.get("severity", "info")
        sev_class = f"sev-{sev}"
        sec_rows_html += f"""<tr class="{sev_class}">
  <td>{f.get('project', '')}</td>
  <td>{f.get('object', f.get('repo', ''))}</td>
  <td>{f.get('object_category', 'Repository')}</td>
  <td><span class="badge {sev_class}">{sev.upper()}</span></td>
  <td>{f.get('finding', '')}</td>
</tr>\n"""

    # Build stale repos rows
    stale_rows_html = ""
    for r in a.stale_repos[:20]:
        age = f"{r.last_commit_age_days}d" if r.last_commit_age_days is not None else "N/A"
        stale_rows_html += f"<tr><td>{r.repo_name}</td><td>{r.project_name}</td><td>{age}</td></tr>\n"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Azure DevOps Organization Report — {o.org_name}</title>
<style>
  :root {{ --primary: #0078D4; --danger: #D13438; --warning: #FFB900; --success: #107C10; --info: #5B5FC7; }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; color: #323130; background: #FAF9F8; line-height: 1.6; }}
  .container {{ max-width: 1100px; margin: 0 auto; padding: 24px; }}
  header {{ background: var(--primary); color: white; padding: 32px 0; margin-bottom: 32px; }}
  header h1 {{ font-size: 28px; font-weight: 600; }}
  header .subtitle {{ opacity: 0.85; margin-top: 4px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 16px; margin-bottom: 32px; }}
  .kpi {{ background: white; border-radius: 8px; padding: 20px; box-shadow: 0 1px 4px rgba(0,0,0,.08); text-align: center; }}
  .kpi .value {{ font-size: 32px; font-weight: 700; color: var(--primary); }}
  .kpi .label {{ font-size: 13px; color: #605E5C; margin-top: 4px; }}
  .section {{ background: white; border-radius: 8px; padding: 24px; margin-bottom: 24px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  .section h2 {{ font-size: 20px; margin-bottom: 16px; color: var(--primary); border-bottom: 2px solid #E1DFDD; padding-bottom: 8px; }}
  .section h3 {{ font-size: 16px; margin: 16px 0 8px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; margin-top: 12px; }}
  th {{ background: #F3F2F1; text-align: left; padding: 10px 12px; font-weight: 600; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #E1DFDD; }}
  tr:hover {{ background: #F3F2F1; }}
  .badge {{ padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; color: white; }}
  .sev-critical .badge, .badge.sev-critical {{ background: #A4262C; }}
  .sev-high .badge, .badge.sev-high {{ background: var(--danger); }}
  .sev-medium .badge, .badge.sev-medium {{ background: var(--warning); color: #323130; }}
  .sev-low .badge, .badge.sev-low {{ background: var(--info); }}
  .sev-info .badge, .badge.sev-info {{ background: #8A8886; }}
  .ai-summary {{ background: #EFF6FC; border-left: 4px solid var(--primary); padding: 20px; border-radius: 0 8px 8px 0; white-space: pre-wrap; }}
  .bar {{ height: 24px; border-radius: 4px; display: inline-block; }}
  .bar-success {{ background: var(--success); }}
  .bar-danger {{ background: var(--danger); }}
  .bar-container {{ background: #E1DFDD; border-radius: 4px; overflow: hidden; height: 24px; margin: 8px 0; }}
  .progress-label {{ font-size: 13px; color: #605E5C; }}
  footer {{ text-align: center; color: #A19F9D; font-size: 12px; padding: 24px; }}
</style>
</head>
<body>
<header>
  <div class="container">
    <h1>📊 Azure DevOps Organization Report</h1>
    <div class="subtitle">{o.org_name} — Generated {datetime.now().strftime('%B %d, %Y at %H:%M')}</div>
  </div>
</header>
<div class="container">

  <div class="kpi-grid">
    <div class="kpi"><div class="value">{o.total_projects}</div><div class="label">Projects</div></div>
    <div class="kpi"><div class="value">{o.total_repos}</div><div class="label">Repositories</div></div>
    <div class="kpi"><div class="value">{o.total_pipelines}</div><div class="label">Pipelines</div></div>
    <div class="kpi"><div class="value">{a.total_commits}</div><div class="label">Commits (90d)</div></div>
    <div class="kpi"><div class="value">{a.total_open_prs}</div><div class="label">Open PRs</div></div>
    <div class="kpi"><div class="value">{len(a.stale_repos)}</div><div class="label">Stale Repos</div></div>
    <div class="kpi"><div class="value">{p.success_rate}%</div><div class="label">Pipeline Success</div></div>
    <div class="kpi"><div class="value">{sev_counts.get('critical', 0) + sev_counts.get('high', 0)}</div><div class="label">Critical/High Findings</div></div>
  </div>

  <div class="section">
    <h2>🤖 Executive AI Summary</h2>
    <div class="ai-summary">{ai_executive_summary}</div>
  </div>

  <div class="section">
    <h2>🔒 Security Overview</h2>
    <p><strong>{s.repos_with_branch_policies}</strong> repos with branch policies &nbsp;|&nbsp;
       <strong>{s.repos_without_branch_policies}</strong> without &nbsp;|&nbsp;
       <strong>{s.repos_requiring_reviewers}</strong> requiring reviewers &nbsp;|&nbsp;
       <strong>{len(s.repos_with_direct_push_to_main)}</strong> with direct push to main</p>
    <h3>Findings by Severity</h3>
    <p>
      🔴 Critical: <strong>{sev_counts.get('critical', 0)}</strong> &nbsp;
      🟠 High: <strong>{sev_counts.get('high', 0)}</strong> &nbsp;
      🟡 Medium: <strong>{sev_counts.get('medium', 0)}</strong> &nbsp;
      🔵 Low: <strong>{sev_counts.get('low', 0)}</strong> &nbsp;
      ⚪ Info: <strong>{sev_counts.get('info', 0)}</strong>
    </p>
    <table>
      <thead><tr><th>Project</th><th>Object</th><th>Category</th><th>Severity</th><th>Finding</th></tr></thead>
      <tbody>{sec_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>📊 Pipeline Health</h2>
    <div class="bar-container">
      <div class="bar bar-success" style="width:{p.success_rate}%"></div>
    </div>
    <p class="progress-label">{p.success_rate}% success rate ({p.successful_runs} succeeded / {p.total_runs} total runs)</p>
    <p>Average duration: <strong>{p.avg_duration_seconds:.0f}s</strong> &nbsp;|&nbsp; Failed runs: <strong>{p.failed_runs}</strong></p>
  </div>

  <div class="section">
    <h2>📂 Repository Health</h2>
    <p>README coverage: <strong>{d.readme_percentage}%</strong> ({d.repos_with_readme}/{d.total_repos}) &nbsp;|&nbsp;
       Document storage misuse: <strong>{len(h.repos_as_doc_storage)}</strong> repos &nbsp;|&nbsp;
       Empty repos: <strong>{len(h.empty_repos)}</strong></p>
  </div>

  <div class="section">
    <h2>⚠️ Stale Repositories ({len(a.stale_repos)} repos with no commits in 90+ days)</h2>
    <table>
      <thead><tr><th>Repository</th><th>Project</th><th>Last Commit Age</th></tr></thead>
      <tbody>{stale_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>🌿 Branch Hygiene</h2>
    <p>Total branches: <strong>{b.total_branches}</strong> &nbsp;|&nbsp;
       Direct main commits: <strong>{len(b.repos_with_direct_main_commits)}</strong> repos &nbsp;|&nbsp;
       Naming violations: <strong>{len(b.naming_convention_violations)}</strong></p>
  </div>

</div>
<footer>Generated by Azure DevOps Organization Analyzer • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</footer>
</body>
</html>"""

    filepath.write_text(html, encoding="utf-8")
    return filepath

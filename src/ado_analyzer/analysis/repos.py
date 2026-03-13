"""Repository health analysis — README, gitignore, large files, doc storage."""

from ado_analyzer.models import AdoRepoStats, RepoHealthReport

# File extensions typically associated with non-code "document storage"
NON_CODE_EXTENSIONS = {
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".pdf", ".zip", ".rar", ".7z", ".tar", ".gz",
    ".iso", ".img", ".exe", ".msi", ".dll",
    ".mp3", ".mp4", ".avi", ".mov", ".wav",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".svg",
    ".psd", ".ai", ".sketch",
}

LARGE_FILE_THRESHOLD_MB = 10


def build_repo_health_report(
    repo_stats: list[AdoRepoStats],
) -> RepoHealthReport:
    """Build the repository health report."""
    non_empty = [r for r in repo_stats if not r.is_empty]
    total = len(non_empty)

    with_readme = [r for r in non_empty if r.has_readme]
    with_gitignore = [r for r in non_empty if r.has_gitignore]
    doc_storage = [r for r in non_empty if r.non_code_file_ratio > 0.5]
    with_large_files = [r for r in non_empty if r.large_files]
    empty = [r for r in repo_stats if r.is_empty]

    return RepoHealthReport(
        total_repos=total,
        repos_with_readme=len(with_readme),
        repos_with_gitignore=len(with_gitignore),
        repos_as_doc_storage=[r.repo_name for r in doc_storage],
        repos_with_large_files=[r.repo_name for r in with_large_files],
        empty_repos=[r.repo_name for r in empty],
        repo_details=non_empty,
    )

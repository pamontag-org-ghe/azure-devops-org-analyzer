"""Main Textual TUI application for Azure DevOps Organization Analyzer."""

import os
from pathlib import Path

import httpx
from textual.app import App

from ado_analyzer.analyzer import Analyzer
from ado_analyzer.exporter import (
    export_excel,
    export_json,
    generate_html_report,
    load_result,
)
from ado_analyzer.models import AnalysisResult
from ado_analyzer.screens.home import HomeScreen
from ado_analyzer.screens.loading import LoadingScreen
from ado_analyzer.screens.results import ResultsScreen


class AdoAnalyzerApp(App):
    """TUI application for Azure DevOps organization analysis."""

    TITLE = "ADO Org Analyzer"
    SUB_TITLE = "Projects · Repos · Pipelines · Security · Branches · Docs"

    CSS = """
    Screen {
        background: $background;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
    ]

    def on_mount(self) -> None:
        self.push_screen(HomeScreen())

    def run_analysis(self, organization: str, pat: str | None = None) -> None:
        """Kick off the analysis — called from HomeScreen."""
        # Resolve PAT: explicit > env var > file
        if not pat:
            pat = os.environ.get("AZURE_DEVOPS_PAT")
        if not pat:
            token_file = Path("azuredevopstoken")
            if token_file.exists():
                pat = token_file.read_text().strip()

        loading = LoadingScreen()
        self.push_screen(loading)

        async def _do_work() -> None:
            def on_status(msg: str, pct: int) -> None:
                self.call_from_thread(loading.update_status, msg, pct)

            analyzer = Analyzer(
                organization=organization,
                pat=pat,
                on_status=on_status,
            )
            try:
                result = await analyzer.analyze()
                self.call_from_thread(
                    loading.update_status, "Saving results …", 97
                )
                # Auto-save: JSON + Excel + HTML report
                saved_path = export_json(result)
                export_excel(result)
                generate_html_report(result, result.executive_summary)
                self.call_from_thread(
                    loading.update_status,
                    f"Complete! Saved to {saved_path.name} + Excel + HTML",
                    100,
                )
                self.call_from_thread(self._show_results, result)
            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code
                if status_code == 401:
                    msg = (
                        "❌ Authentication failed. Check your PAT token.\n"
                        "Create one at: https://dev.azure.com/{org}/_usersSettings/tokens"
                    )
                elif status_code == 403:
                    msg = (
                        "❌ Access denied. Your PAT may lack required scopes.\n"
                        "Required: Code (Read), Build (Read), Project & Team (Read)"
                    )
                elif status_code == 404:
                    msg = (
                        f"❌ Organization '{organization}' not found.\n"
                        "Check the organization name and try again."
                    )
                else:
                    msg = f"❌ Azure DevOps API error ({status_code}): {e.response.reason_phrase}"
                self.call_from_thread(loading.update_status, msg, None)
                self.call_from_thread(self._show_error_back_button)
            except httpx.ConnectError:
                self.call_from_thread(
                    loading.update_status,
                    "❌ Could not connect to Azure DevOps. Check your internet connection.",
                    None,
                )
                self.call_from_thread(self._show_error_back_button)
            except Exception as e:
                self.call_from_thread(
                    loading.update_status,
                    f"❌ Unexpected error: {e}",
                    None,
                )
                self.call_from_thread(self._show_error_back_button)
            finally:
                await analyzer.close()

        self.run_worker(_do_work(), thread=True)

    def load_previous_result(self, filepath: Path) -> None:
        """Load a previously saved analysis result and show it."""
        try:
            result = load_result(filepath)
            self._show_results(result)
        except Exception as e:
            self.notify(f"Failed to load: {e}", severity="error")

    def _show_results(self, result: AnalysisResult) -> None:
        """Replace loading screen with results."""
        self.pop_screen()
        self.push_screen(ResultsScreen(result))

    def _show_error_back_button(self) -> None:
        """Add a back-button hint to the loading screen on error."""
        try:
            loading = self.screen
            if isinstance(loading, LoadingScreen):
                loading.set_phase(
                    "Press [b]  b  [/b] to go back and try again."
                )
        except Exception:
            pass

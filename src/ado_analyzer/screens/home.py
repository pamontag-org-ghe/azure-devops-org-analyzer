"""Home screen — organization input, PAT configuration, and previous results."""

from pathlib import Path

from textual import on
from textual.app import ComposeResult
from textual.containers import Center, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Label, Select, Static

from ado_analyzer.exporter import list_saved_results


class HomeScreen(Screen):
    """Initial screen to collect organization name and PAT."""

    CSS = """
    HomeScreen {
        align: center middle;
    }
    #home-container {
        width: 80;
        height: auto;
        padding: 1 4;
        border: round $primary;
        background: $surface;
    }
    #title-art {
        text-align: center;
        color: $accent;
        margin-bottom: 0;
    }
    #subtitle {
        text-align: center;
        color: $text-muted;
        margin-bottom: 2;
    }
    .field-label {
        margin-top: 1;
        color: $text;
    }
    #org-input {
        margin-bottom: 1;
    }
    #pat-input {
        margin-bottom: 1;
    }
    #start-btn {
        margin-top: 2;
        width: 100%;
    }
    #load-btn {
        margin-top: 1;
        width: 100%;
    }
    #error-label {
        color: $error;
        text-align: center;
        margin-top: 1;
    }
    .hint {
        color: $text-muted;
        text-style: italic;
        margin-bottom: 1;
    }
    .section-divider {
        text-align: center;
        color: $text-muted;
        margin-top: 2;
        margin-bottom: 1;
    }
    """

    TITLE_ART = """
  ╭────────────────────────────────────────────────────────────────╮
  │                                                                │
  │   ┏━┓╺┳┓┏━┓   ┏━┓┏━┓┏━╸   ┏━┓┏┓╻┏━┓╻  ╻ ╻╺━┓┏━╸┏━┓         │
  │   ┣━┫ ┃┃┃ ┃   ┃ ┃┣┳┛┃╺┓   ┣━┫┃┗┫┣━┫┃  ┗┳┛┏━┛┣╸ ┣┳┛         │
  │   ╹ ╹╺┻┛┗━┛   ┗━┛╹┗╸┗━┛   ╹ ╹╹ ╹╹ ╹┗━╸ ╹ ┗━╸┗━╸╹┗╸         │
  │                                                                │
  │     Analyze your Azure DevOps organization with AI             │
  ╰────────────────────────────────────────────────────────────────╯
"""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Center(), Vertical(id="home-container"):
            yield Static(self.TITLE_ART, id="title-art")
            yield Static(
                "Projects · Repos · Pipelines · Security · Branches · Docs",
                id="subtitle",
            )
            yield Label("Organization name:", classes="field-label")
            yield Input(
                placeholder="e.g. mycompany",
                id="org-input",
            )
            yield Label("Personal Access Token (PAT):", classes="field-label")
            yield Static(
                "  Leave empty to use AZURE_DEVOPS_PAT env var or azuredevopstoken file",
                classes="hint",
            )
            yield Input(
                placeholder="Paste PAT here (optional)",
                id="pat-input",
                password=True,
            )
            yield Button(
                "▶  Start Analysis", id="start-btn", variant="primary"
            )

            # Previous results section
            saved = list_saved_results()
            if saved:
                yield Static("── or load a previous analysis ──", classes="section-divider")
                yield Select(
                    [(s["label"], str(s["path"])) for s in saved],
                    prompt="Select a saved result …",
                    id="saved-select",
                )
                yield Button(
                    "📂  Load Previous Result", id="load-btn", variant="default"
                )

            yield Label("", id="error-label")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#org-input", Input).focus()

    @on(Button.Pressed, "#start-btn")
    def start_analysis(self) -> None:
        org_input = self.query_one("#org-input", Input)
        pat_input = self.query_one("#pat-input", Input)
        error_label = self.query_one("#error-label", Label)

        org = org_input.value.strip()
        if not org:
            error_label.update("⚠  Enter your Azure DevOps organization name")
            return

        pat = pat_input.value.strip() or None

        self.app.run_analysis(org, pat)  # type: ignore[attr-defined]

    @on(Button.Pressed, "#load-btn")
    def load_previous(self) -> None:
        error_label = self.query_one("#error-label", Label)
        try:
            select = self.query_one("#saved-select", Select)
            if select.value is Select.BLANK:
                error_label.update("⚠  Select a saved result first")
                return
            filepath = Path(str(select.value))
            self.app.load_previous_result(filepath)  # type: ignore[attr-defined]
        except Exception as e:
            error_label.update(f"⚠  Failed to load: {e}")

    @on(Input.Submitted, "#org-input")
    def submit_on_enter(self) -> None:
        self.start_analysis()

    @on(Input.Submitted, "#pat-input")
    def submit_pat_on_enter(self) -> None:
        self.start_analysis()

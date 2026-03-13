# Azure DevOps Organization Analyzer

A TUI (Terminal User Interface) tool that analyzes Azure DevOps organizations using the **GitHub Copilot SDK** for AI-powered insights. It provides comprehensive analysis across 7 dimensions: projects, repositories, pipelines, security, branch hygiene, documentation, and activity patterns.

## ✨ Features

### Core Analysis (7 dimensions)

| Tab | Description |
|-----|-------------|
| 📊 **Overview** | Project count, repo count, pipeline count, active/empty/disabled repos |
| ⚡ **Activity** | Commit frequency, PR activity, stale repos, most active repos |
| 📂 **Repo Health** | README presence, .gitignore, large files, doc storage misuse, empty repos |
| 🔄 **Pipelines** | Build success rates, avg duration, failing/slow pipelines |
| 🔒 **Security** | Branch policies, reviewer requirements, direct push to main detection |
| 🌿 **Branches** | Stale branches, direct main commits, feature branch usage, naming conventions |
| 📝 **Documentation** | README coverage, project description coverage |

### Additional Capabilities

- 🤖 **AI Insights** — Each analysis tab includes LLM-generated insights and recommendations via Copilot SDK
- 📤 **Export** — Export results to JSON and CSV (press `e` in results screen)
- 💾 **Auto-save** — Results are automatically saved to `output/` after each analysis
- 📂 **Load Previous** — Load and view previously saved analysis results from the home screen
- 🎨 **Beautiful TUI** — Full Textual interface with tabs, tables, scrolling, keyboard navigation
- ⚡ **Real-time Progress** — Live progress bar based on actual project count

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Azure DevOps PAT (Personal Access Token)
- **For AI insights**: GitHub Copilot subscription + GitHub CLI (see [AI Setup](#-ai-insights-setup))

### Installation

```bash
# Clone the repository
git clone <repo-url>
cd azure-devops-org-analyzer

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# Install the package
pip install -e ".[dev]"
```

### Azure DevOps Configuration

Create a PAT at: `https://dev.azure.com/{org}/_usersSettings/tokens`

Required scopes:
- **Code** (Read)
- **Build** (Read)
- **Project and Team** (Read)

Set the token via one of:
1. **Environment variable**: `set AZURE_DEVOPS_PAT=your_pat_here`
2. **`.env` file**: Copy `.env.example` to `.env` and fill in your PAT
3. **Token file**: Save your PAT in a file named `azuredevopstoken`
4. **TUI input**: Paste directly in the TUI when prompted

### Run

```bash
ado-org-analyzer
```

### Flow

1. Enter your organization name
2. Optionally paste your PAT (or use env var / token file)
3. Watch the analysis progress (accurate % based on project count)
4. Explore 7 analysis tabs with full data tables
5. Press `e` to export results (JSON + CSV)
6. Next time, load a previous analysis from the home screen

## 🤖 AI Insights Setup

The tool uses the **GitHub Copilot SDK** (`github-copilot-sdk`) to generate AI-powered insights for each analysis tab. **This is optional** — the tool works fully without AI, but the "AI Insights" sections will show "AI insights unavailable."

### Requirements for AI Insights

1. **GitHub Copilot subscription** — You need an active GitHub Copilot Individual, Business, or Enterprise subscription.

2. **GitHub CLI** — Install and authenticate:
   ```bash
   # Install GitHub CLI: https://cli.github.com/
   # Then authenticate:
   gh auth login
   ```

3. **Copilot CLI extension** — The Copilot SDK uses the GitHub CLI for authentication. Make sure `gh` is on your PATH and authenticated.

### How it works

- The Copilot SDK starts a local process that authenticates via your GitHub CLI session.
- It sends analysis data to the Copilot LLM (model: `gpt-4.1`) and receives structured insights.
- **No data leaves your machine** except through the Copilot API — the LLM only sees the summary statistics, not your source code.

### Troubleshooting AI Insights

| Issue | Solution |
|-------|----------|
| "AI insights unavailable" | Run `gh auth status` to verify you're logged in |
| Copilot SDK errors | Ensure `gh auth login` was done and you have a Copilot subscription |
| Timeout errors | The Copilot SDK may take a moment to start on first use |
| No `gh` command found | Install GitHub CLI: https://cli.github.com/ |

> **Note**: If AI insights are unavailable, all 7 analysis tabs still work with full deterministic data — you just won't see the "🤖 AI Insights" sections.

## 💾 Saving & Loading Results

- **Auto-save**: Every successful analysis is automatically saved as a JSON file in the `output/` directory.
- **Load previous**: When you start the tool, the home screen shows a dropdown of all previously saved analyses. Select one and click "Load Previous Result" to view it instantly.
- **Manual export**: Press `e` in the results screen to export JSON + CSV files on demand.

## ⌨️ Keyboard Navigation

| Key | Action |
|-----|--------|
| `Tab` / `Shift+Tab` | Navigate between tabs |
| `↑` / `↓` | Scroll content |
| `Enter` | Select / Confirm |
| `b` | Go back |
| `e` | Export results |
| `q` | Quit |

## 📤 Export Formats

- **JSON**: Complete analysis result with all data and AI insights
- **CSV**: Separate files for repos, pipelines, security findings, branch issues

## 🧪 Development

```bash
# Run tests
pytest

# Run linter
ruff check src/ tests/

# Type checking
mypy src/
```

## 📁 Project Structure

```
src/ado_analyzer/
├── cli.py              # CLI entry point
├── app.py              # Textual TUI application
├── models.py           # Pydantic data models
├── fetcher.py          # Azure DevOps REST API client
├── analyzer.py         # Analysis orchestrator + Copilot SDK
├── exporter.py         # JSON/CSV export + load previous results
├── analysis/
│   ├── overview.py     # Org-level overview
│   ├── activity.py     # Activity analysis
│   ├── repos.py        # Repository health
│   ├── pipelines.py    # Pipeline performance
│   ├── security.py     # Security analysis
│   ├── branches.py     # Branch hygiene
│   └── documentation.py # Documentation quality
└── screens/
    ├── home.py         # Org input + load previous results
    ├── loading.py      # Progress display
    └── results.py      # Tabbed results (7 tabs, full data)
```

## License

MIT

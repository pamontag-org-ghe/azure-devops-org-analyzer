"""CLI entry point for Azure DevOps Organization Analyzer."""


def main() -> None:
    """Launch the ADO Org Analyzer TUI."""
    from dotenv import load_dotenv

    load_dotenv()  # Load .env file (e.g. AZURE_DEVOPS_PAT)

    from ado_analyzer.app import AdoAnalyzerApp

    app = AdoAnalyzerApp()
    app.run()


if __name__ == "__main__":
    main()

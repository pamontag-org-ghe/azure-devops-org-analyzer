# Scope

You have to build an azure devops organization analyzer that will analyze the organization and provide insights on the projects, repositories, pipelines, and other resources within the organization.

## Requirements

- User must insert the organization name and the analyzer must be able to connect to the organization and retrieve data about the projects, repositories, pipelines, and other resources within the organization.
- Analyzer must manage how to access to the organization (e.g., using personal access tokens, OAuth, etc.) and ensure that the necessary permissions are in place to access the data.
- The data must be exportable in a format that can be easily consumed by other tools, such as JSON or CSV.
- The analyzer must be able to handle large organizations with many projects and repositories.
- The analyzer must provide insights on the health and performance of the projects, repositories, pipelines, and other resources within the organization.
- The analyzer must be able to identify potential issues and provide recommendations for improvement.
- The analyzer must give insight about
  - The number of projects, repositories, pipelines, and other resources within the organization.
  - The activity level of the projects, repositories, pipelines, and other resources within the organization.
  - The quality of the code in the repositories within the organization.
  - The performance of the pipelines within the organization.
  - The security of the projects, repositories, pipelines, and other resources within the organization.
  - How much old is the last commit on the repositories
  - How many open pull requests are there on the repositories
  - Improper use of branches (e.g., direct commits to main branch, lack of feature branches, etc.)
  - Improper use of repositories as document storage (e.g., large files, non-code files, etc.)
  - Lack of documentation in the repositories (e.g., missing README files, lack of code comments, etc.)

## Export Data

I want to export an excel to the output folder with those sheets, better to have with filter on columns:
- Project
	- Project, Description, Visibility, State, MissingDescription
- Repositories - Most Active Repos
	- Repo, Project, Commits, OpenPRs, Last Commit Age
- Repositories - Stale Repos
	- Repo, Project, Last Commit Age, Commits
- Repositories - All
	- Repo, Project, Commits, Commits 90days, PRs, HasReadme, HasGitIgnore, UsedAsDocStorage, Empty
- Pipelines
	- Pipeline, Project, Runs, Succeeded, Failed, Success %, Avg Duration, IsSlowPipeline
- Security Findings
	- Project, Object, ObjectCategory (es: Repository, Pipeline, Project), Severity, Finding, Recommendation
- Branch Issues
	- Project, Repository, Branch, Creator, Issue, Recommended Fix

Also with the export, i want that the AI produce an executive HTML report of the status of the organization to the output folder
	

## KPI to measure

- Add those Security best practices:
  - https://learn.microsoft.com/en-us/azure/devops/organizations/security/security-overview?view=azure-devops
  - https://learn.microsoft.com/en-us/azure/defender-for-cloud/recommendations-reference-devops
  - https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/ready/considerations/security-considerations-overview
  - https://learn.microsoft.com/en-us/azure/devops/pipelines/security/overview?view=azure-devops

## Take inspiration

We have a similar tool that works well with Copilot CLI and SDK called repo-analyzer. Take inspiration from this project:
"D:\git\repo-analyzer"

## Azure DevOps MCP Server

You can leverage the Azure DevOps MCP (Microsoft Cloud Platform) server to access and analyze data from your Azure DevOps organization. The MCP server provides a set of APIs that allow you to retrieve information about your organization, projects, repositories, pipelines, and other resources. Here is an implementation from Microsoft: https://github.com/microsoft/azure-devops-mcp

## Acceptance Criteria

- The analyzer must be able to connect to the Azure DevOps organization and retrieve data about the projects, repositories, pipelines, and other resources within the organization.
- The analyzer must be able to export the data in a format that can be easily consumed by other tools, such as JSON or CSV.
- The analyzer must be able to handle large organizations with many projects and repositories without performance issues.
- The analysis time must be reasonable, and the analyzer should provide feedback on the progress of the analysis.

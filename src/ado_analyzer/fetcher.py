"""Azure DevOps REST API client.

Fetches projects, repositories, pipelines, branches, commits, PRs, policies,
and build runs from the Azure DevOps REST API using httpx async client.
"""

import base64
from datetime import datetime
from typing import Any

import httpx

from ado_analyzer.models import (
    AdoBranchPolicy,
    AdoBuildRun,
    AdoCommit,
    AdoPipeline,
    AdoProject,
    AdoPullRequest,
    AdoRepository,
)


class AzureDevOpsFetcher:
    """Async client for the Azure DevOps REST API."""

    def __init__(self, organization: str, pat: str | None = None) -> None:
        self.organization = organization
        self.pat = pat
        self.base_url = f"https://dev.azure.com/{organization}"
        self._client: httpx.AsyncClient | None = None

    # ── HTTP plumbing ─────────────────────────────────────────────────────

    @property
    def headers(self) -> dict[str, str]:
        h: dict[str, str] = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if self.pat:
            encoded = base64.b64encode(f":{self.pat}".encode()).decode()
            h["Authorization"] = f"Basic {encoded}"
        return h

    async def _client_instance(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers=self.headers,
                timeout=30.0,
            )
        return self._client

    async def _get(self, url: str, **kwargs: Any) -> httpx.Response:
        """GET with error handling."""
        client = await self._client_instance()
        resp = await client.get(url, **kwargs)
        if resp.status_code == 401:
            raise httpx.HTTPStatusError(
                "Authentication failed. Check your PAT token.",
                request=resp.request,
                response=resp,
            )
        if resp.status_code == 403:
            raise httpx.HTTPStatusError(
                "Access denied. Your PAT may lack required scopes.",
                request=resp.request,
                response=resp,
            )
        if resp.status_code == 404:
            raise httpx.HTTPStatusError(
                f"Resource not found: {url}",
                request=resp.request,
                response=resp,
            )
        resp.raise_for_status()
        return resp

    async def _get_paged(
        self, url: str, params: dict[str, Any] | None = None, max_items: int = 5000
    ) -> list[dict[str, Any]]:
        """GET with continuation-token pagination."""
        all_items: list[dict[str, Any]] = []
        params = dict(params or {})
        params.setdefault("$top", 100)

        while True:
            resp = await self._get(url, params=params)
            data = resp.json()

            items = data.get("value", [])
            all_items.extend(items)

            if len(all_items) >= max_items:
                all_items = all_items[:max_items]
                break

            continuation = resp.headers.get("x-ms-continuationtoken")
            if not continuation:
                break
            params["continuationToken"] = continuation

        return all_items

    async def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    # ── Projects ──────────────────────────────────────────────────────────

    async def fetch_projects(self) -> list[AdoProject]:
        """Fetch all projects in the organization."""
        url = f"{self.base_url}/_apis/projects"
        items = await self._get_paged(url, {"api-version": "7.1", "$top": 100})
        projects = []
        for item in items:
            projects.append(
                AdoProject(
                    id=item["id"],
                    name=item["name"],
                    description=item.get("description"),
                    state=item.get("state", "wellFormed"),
                    url=item.get("url", ""),
                    visibility=item.get("visibility", "private"),
                    last_update_time=item.get("lastUpdateTime"),
                )
            )
        return projects

    # ── Repositories ──────────────────────────────────────────────────────

    async def fetch_repositories(self, project: str) -> list[AdoRepository]:
        """Fetch all Git repositories in a project."""
        url = f"{self.base_url}/{project}/_apis/git/repositories"
        resp = await self._get(url, params={"api-version": "7.1"})
        data = resp.json()
        repos = []
        for item in data.get("value", []):
            repos.append(
                AdoRepository(
                    id=item["id"],
                    name=item["name"],
                    project_name=item.get("project", {}).get("name", project),
                    project_id=item.get("project", {}).get("id", ""),
                    url=item.get("url", ""),
                    web_url=item.get("webUrl", item.get("remoteUrl", "")),
                    default_branch=item.get("defaultBranch", "").replace(
                        "refs/heads/", ""
                    ),
                    size=item.get("size", 0),
                    is_disabled=item.get("isDisabled", False),
                    is_fork=item.get("isFork", False),
                )
            )
        return repos

    # ── Branches ──────────────────────────────────────────────────────────

    async def fetch_branches(
        self, project: str, repo_id: str, repo_name: str
    ) -> list[dict[str, Any]]:
        """Fetch branches for a repository."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/refs"
        params = {
            "api-version": "7.1",
            "filter": "heads/",
            "$top": 200,
        }
        try:
            items = await self._get_paged(url, params, max_items=500)
        except httpx.HTTPStatusError:
            return []
        branches = []
        for item in items:
            name = item.get("name", "").replace("refs/heads/", "")
            branches.append(
                {
                    "name": name,
                    "repo_id": repo_id,
                    "repo_name": repo_name,
                    "object_id": item.get("objectId", ""),
                    "creator": (item.get("creator") or {}).get("displayName", ""),
                }
            )
        return branches

    # ── Commits ───────────────────────────────────────────────────────────

    async def fetch_commits(
        self,
        project: str,
        repo_id: str,
        repo_name: str,
        since: datetime | None = None,
        until: datetime | None = None,
        top: int = 100,
    ) -> list[AdoCommit]:
        """Fetch recent commits for a repository."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/commits"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "$top": min(top, 500),
            "searchCriteria.includeLinks": "false",
        }
        if since:
            params["searchCriteria.fromDate"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        if until:
            params["searchCriteria.toDate"] = until.strftime("%Y-%m-%dT%H:%M:%SZ")

        try:
            resp = await self._get(url, params=params)
        except httpx.HTTPStatusError:
            return []
        data = resp.json()
        commits = []
        for item in data.get("value", []):
            author = item.get("author", {})
            committer = item.get("committer", {})
            commits.append(
                AdoCommit(
                    commit_id=item.get("commitId", ""),
                    message=item.get("comment", ""),
                    author_name=author.get("name", ""),
                    author_email=author.get("email", ""),
                    author_date=author.get("date"),
                    committer_name=committer.get("name", ""),
                    committer_date=committer.get("date"),
                    url=item.get("url", ""),
                    change_counts=item.get("changeCounts", {}),
                    repo_name=repo_name,
                )
            )
        return commits

    # ── Pull Requests ─────────────────────────────────────────────────────

    async def fetch_pull_requests(
        self,
        project: str,
        repo_id: str,
        repo_name: str,
        status: str = "all",
        top: int = 200,
    ) -> list[AdoPullRequest]:
        """Fetch pull requests for a repository."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/pullrequests"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "$top": min(top, 500),
            "searchCriteria.status": status,
        }
        try:
            resp = await self._get(url, params=params)
        except httpx.HTTPStatusError:
            return []
        data = resp.json()
        prs = []
        for item in data.get("value", []):
            created_by = item.get("createdBy", {})
            reviewers = [
                r.get("displayName", "")
                for r in item.get("reviewers", [])
                if r.get("displayName")
            ]
            labels_list = [
                lbl.get("name", "") for lbl in item.get("labels", []) if lbl.get("name")
            ]
            prs.append(
                AdoPullRequest(
                    pull_request_id=item.get("pullRequestId", 0),
                    title=item.get("title", ""),
                    description=item.get("description"),
                    status=item.get("status", "active"),
                    created_by=created_by.get("displayName", ""),
                    creation_date=item.get("creationDate"),
                    closed_date=item.get("closedDate"),
                    source_branch=item.get("sourceRefName", "").replace(
                        "refs/heads/", ""
                    ),
                    target_branch=item.get("targetRefName", "").replace(
                        "refs/heads/", ""
                    ),
                    merge_status=item.get("mergeStatus", ""),
                    repo_name=repo_name,
                    reviewers=reviewers,
                    labels=labels_list,
                )
            )
        return prs

    # ── Pipelines / Build Definitions ─────────────────────────────────────

    async def fetch_pipelines(self, project: str) -> list[AdoPipeline]:
        """Fetch all pipeline definitions in a project."""
        url = f"{self.base_url}/{project}/_apis/build/definitions"
        params = {"api-version": "7.1", "$top": 200}
        try:
            items = await self._get_paged(url, params, max_items=1000)
        except httpx.HTTPStatusError:
            return []
        pipelines = []
        for item in items:
            pipelines.append(
                AdoPipeline(
                    id=item.get("id", 0),
                    name=item.get("name", ""),
                    project_name=project,
                    folder=item.get("path", "\\"),
                    url=item.get("url", ""),
                    pipeline_type=item.get("type", "unknown"),
                    created_date=item.get("createdDate"),
                    queue_status=item.get("queueStatus", ""),
                )
            )
        return pipelines

    # ── Build Runs ────────────────────────────────────────────────────────

    async def fetch_build_runs(
        self,
        project: str,
        definition_id: int | None = None,
        top: int = 50,
        since: datetime | None = None,
    ) -> list[AdoBuildRun]:
        """Fetch build runs for a project or specific pipeline."""
        url = f"{self.base_url}/{project}/_apis/build/builds"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "$top": min(top, 500),
            "queryOrder": "finishTimeDescending",
        }
        if definition_id:
            params["definitions"] = str(definition_id)
        if since:
            params["minTime"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")

        try:
            resp = await self._get(url, params=params)
        except httpx.HTTPStatusError:
            return []
        data = resp.json()
        runs = []
        for item in data.get("value", []):
            requested_by = item.get("requestedBy", {}) or item.get("requestedFor", {})
            definition = item.get("definition", {})
            runs.append(
                AdoBuildRun(
                    id=item.get("id", 0),
                    build_number=item.get("buildNumber", ""),
                    status=item.get("status", ""),
                    result=item.get("result", ""),
                    start_time=item.get("startTime"),
                    finish_time=item.get("finishTime"),
                    source_branch=item.get("sourceBranch", "").replace(
                        "refs/heads/", ""
                    ),
                    source_version=item.get("sourceVersion", ""),
                    definition_name=definition.get("name", ""),
                    requested_by=requested_by.get("displayName", ""),
                    url=item.get("url", ""),
                )
            )
        return runs

    # ── Branch Policies ───────────────────────────────────────────────────

    async def fetch_branch_policies(
        self, project: str
    ) -> list[AdoBranchPolicy]:
        """Fetch branch policies for a project."""
        url = f"{self.base_url}/{project}/_apis/policy/configurations"
        params = {"api-version": "7.1"}
        try:
            items = await self._get_paged(url, params, max_items=500)
        except httpx.HTTPStatusError:
            return []
        policies = []
        for item in items:
            policy_type = item.get("type", {})
            settings = item.get("settings", {})
            scopes = settings.get("scope", [])
            scope_ref = None
            scope_match = ""
            if scopes:
                scope_ref = scopes[0].get("refName")
                scope_match = scopes[0].get("matchKind", "")
            policies.append(
                AdoBranchPolicy(
                    id=item.get("id", 0),
                    policy_type=policy_type.get("id", ""),
                    policy_type_display=policy_type.get("displayName", ""),
                    is_enabled=item.get("isEnabled", True),
                    is_blocking=item.get("isBlocking", False),
                    scope_ref_name=scope_ref,
                    scope_match_kind=scope_match,
                    settings=settings,
                )
            )
        return policies

    # ── Repository Items (for README/gitignore detection) ─────────────────

    async def check_file_exists(
        self, project: str, repo_id: str, path: str, branch: str | None = None
    ) -> bool:
        """Check if a file exists in a repository."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/items"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "path": path,
        }
        if branch:
            params["versionDescriptor.version"] = branch
            params["versionDescriptor.versionType"] = "branch"
        try:
            resp = await self._get(url, params=params)
            return resp.status_code == 200
        except (httpx.HTTPStatusError, httpx.HTTPError):
            return False

    async def fetch_repo_items(
        self, project: str, repo_id: str, scope_path: str = "/", depth: int = 1
    ) -> list[dict[str, Any]]:
        """Fetch items (files/folders) at a given path in a repository."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/items"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "scopePath": scope_path,
            "recursionLevel": "oneLevel" if depth == 1 else "full",
        }
        try:
            resp = await self._get(url, params=params)
            data = resp.json()
            return data.get("value", [])
        except (httpx.HTTPStatusError, httpx.HTTPError):
            return []

    # ── Organization-level security checks ────────────────────────────────

    async def check_audit_log_accessible(self) -> bool | None:
        """Check if the audit log is accessible (proxy for auditing being enabled).

        Returns True if accessible, False if forbidden, None on other errors.
        """
        url = f"https://auditservice.dev.azure.com/{self.organization}/_apis/audit/auditlog"
        params = {"api-version": "7.1-preview.1", "$top": "1"}
        try:
            client = await self._client_instance()
            resp = await client.get(url, params=params)
            return resp.status_code == 200
        except (httpx.HTTPStatusError, httpx.HTTPError):
            return None

    async def fetch_user_entitlements(self) -> dict[str, Any]:
        """Fetch user entitlements summary (user count, origins, license types).

        Returns a dict with total, by_origin, by_license, guest_count.
        """
        url = f"https://vsaex.dev.azure.com/{self.organization}/_apis/userentitlements"
        params = {"api-version": "7.1-preview.3", "$top": "500"}
        result: dict[str, Any] = {
            "total": 0,
            "by_origin": {},
            "by_license": {},
            "guest_count": 0,
            "users": [],
        }
        try:
            client = await self._client_instance()
            resp = await client.get(url, params=params)
            if resp.status_code != 200:
                return result
            data = resp.json()
            result["total"] = data.get("totalCount", 0)
            for member in data.get("members", []):
                user = member.get("user", {})
                origin = user.get("origin", "unknown")
                license_type = member.get("accessLevel", {}).get(
                    "accountLicenseType", "unknown"
                )
                result["by_origin"][origin] = (
                    result["by_origin"].get(origin, 0) + 1
                )
                result["by_license"][license_type] = (
                    result["by_license"].get(license_type, 0) + 1
                )
                if origin == "msa" or user.get("subjectKind") == "user_guest":
                    result["guest_count"] += 1
                result["users"].append(
                    {
                        "name": user.get("displayName", ""),
                        "origin": origin,
                        "license": license_type,
                    }
                )
        except (httpx.HTTPStatusError, httpx.HTTPError):
            pass
        return result

    async def fetch_service_endpoints(
        self, project: str
    ) -> list[dict[str, Any]]:
        """Fetch service connections/endpoints for a project."""
        url = f"{self.base_url}/{project}/_apis/serviceendpoint/endpoints"
        params = {"api-version": "7.1-preview.4"}
        try:
            resp = await self._get(url, params=params)
            data = resp.json()
            endpoints = []
            for ep in data.get("value", []):
                endpoints.append(
                    {
                        "name": ep.get("name", ""),
                        "type": ep.get("type", ""),
                        "is_shared": ep.get("isShared", False),
                        "url": ep.get("url", ""),
                        "project": project,
                        "created_by": (ep.get("createdBy") or {}).get(
                            "displayName", ""
                        ),
                    }
                )
            return endpoints
        except (httpx.HTTPStatusError, httpx.HTTPError):
            return []

    async def fetch_pushes(
        self,
        project: str,
        repo_id: str,
        branch: str,
        top: int = 50,
        since: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Fetch pushes to a branch (for direct push detection)."""
        url = f"{self.base_url}/{project}/_apis/git/repositories/{repo_id}/pushes"
        params: dict[str, Any] = {
            "api-version": "7.1",
            "$top": top,
            "searchCriteria.refName": f"refs/heads/{branch}",
            "searchCriteria.includeRefUpdates": "true",
        }
        if since:
            params["searchCriteria.fromDate"] = since.strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
        try:
            resp = await self._get(url, params=params)
            data = resp.json()
            return data.get("value", [])
        except (httpx.HTTPStatusError, httpx.HTTPError):
            return []

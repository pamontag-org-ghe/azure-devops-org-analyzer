"""Pipeline performance analysis — success rates, durations, failing pipelines."""

from typing import Any

from ado_analyzer.models import AdoBuildRun, AdoPipeline, PipelineHealthReport


def build_pipeline_health_report(
    pipelines: list[AdoPipeline],
    build_runs: list[AdoBuildRun],
) -> PipelineHealthReport:
    """Build pipeline health report from definitions and runs."""
    completed_runs = [r for r in build_runs if r.status == "completed"]
    succeeded = [r for r in completed_runs if r.result == "succeeded"]
    failed = [r for r in completed_runs if r.result == "failed"]

    # Duration stats
    durations = [r.duration_seconds for r in completed_runs if r.duration_seconds]
    avg_duration = sum(durations) / len(durations) if durations else 0.0
    success_rate = (len(succeeded) / len(completed_runs) * 100) if completed_runs else 0.0

    # Per-pipeline aggregation
    pipeline_stats: dict[str, dict[str, Any]] = {}
    for run in completed_runs:
        name = run.definition_name or "Unknown"
        if name not in pipeline_stats:
            pipeline_stats[name] = {
                "name": name,
                "total_runs": 0,
                "succeeded": 0,
                "failed": 0,
                "durations": [],
            }
        stats = pipeline_stats[name]
        stats["total_runs"] += 1
        if run.result == "succeeded":
            stats["succeeded"] += 1
        elif run.result == "failed":
            stats["failed"] += 1
        if run.duration_seconds:
            stats["durations"].append(run.duration_seconds)

    # Build pipeline details
    pipeline_details: list[dict[str, Any]] = []
    for name, stats in pipeline_stats.items():
        durs = stats["durations"]
        avg_dur = sum(durs) / len(durs) if durs else 0.0
        rate = (stats["succeeded"] / stats["total_runs"] * 100) if stats["total_runs"] else 0.0
        pipeline_details.append(
            {
                "name": name,
                "total_runs": stats["total_runs"],
                "succeeded": stats["succeeded"],
                "failed": stats["failed"],
                "avg_duration_seconds": round(avg_dur, 1),
                "success_rate": round(rate, 1),
            }
        )

    # Slowest pipelines (by avg duration)
    slowest = sorted(pipeline_details, key=lambda x: x["avg_duration_seconds"], reverse=True)[:5]

    # Failing pipelines (success_rate < 50%)
    failing = [p for p in pipeline_details if p["success_rate"] < 50 and p["total_runs"] >= 2]

    return PipelineHealthReport(
        total_pipelines=len(pipelines),
        total_runs=len(completed_runs),
        successful_runs=len(succeeded),
        failed_runs=len(failed),
        avg_duration_seconds=round(avg_duration, 1),
        success_rate=round(success_rate, 1),
        slowest_pipelines=slowest,
        failing_pipelines=failing,
        pipeline_details=pipeline_details,
    )

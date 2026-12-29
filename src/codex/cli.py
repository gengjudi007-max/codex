from __future__ import annotations

import argparse
import json
from pathlib import Path

from codex.services.continuous_runner import run_loop, run_once
from codex.services.control_center import build_control_center
from codex.services.executive_intelligence import run_executive_intelligence
from codex.services.health_check import run_health_check
from codex.services.newsroom_desk import run_newsroom_desk
from codex.services.realtime_pipeline import run_realtime_pipeline


parser = argparse.ArgumentParser(prog="codex")
subparsers = parser.add_subparsers(dest="command")

health_parser = subparsers.add_parser("health")
health_parser.add_argument("--config", default="config/watchlist.json")

run_once_parser = subparsers.add_parser("run-once")
run_once_parser.add_argument("--config", default="config/watchlist.json")

loop_parser = subparsers.add_parser("run-loop")
loop_parser.add_argument("--config", default="config/watchlist.json")
loop_parser.add_argument("--interval", type=int, default=3600)
loop_parser.add_argument("--max-runs", type=int, default=1)

newsroom_parser = subparsers.add_parser("newsroom-desk")
newsroom_parser.add_argument("--config", default="config/watchlist.json")

subparsers.add_parser("control-center")
subparsers.add_parser("executive")
subparsers.add_parser("pipeline")

astra_parser = subparsers.add_parser("astra-newsroom")
astra_parser.add_argument("input", help="JSON file containing topic and evidence")
astra_parser.add_argument("--workers", type=int, default=3)

planner_parser = subparsers.add_parser("research-plan")
planner_parser.add_argument("input", help="JSON file containing topic and optional evidence")

research_parser = subparsers.add_parser("research-execute")
research_parser.add_argument("input", help="JSON file with plan and optional evidence")
research_parser.add_argument("--project", required=True)
research_parser.add_argument("--db", default="data/newsroom.db")
research_parser.add_argument("--max-calls", type=int, default=12)
research_parser.add_argument("--authorize-local", action="store_true", required=True)

research_loop_parser = subparsers.add_parser("research-loop")
research_loop_parser.add_argument("input", help="JSON file containing topic and optional evidence")
research_loop_parser.add_argument("--project", required=True)
research_loop_parser.add_argument("--db", default="data/newsroom.db")
research_loop_parser.add_argument("--max-calls", type=int, default=12)
research_loop_parser.add_argument("--max-rounds", type=int, default=3)
research_loop_parser.add_argument("--approve-url", action="append", default=[])
research_loop_parser.add_argument("--authorize-research", action="store_true", required=True)

land_parser = subparsers.add_parser("land-monitor")
land_parser.add_argument("input", help="JSON array of explicit city/url pairs")
land_parser.add_argument("--project", required=True)
land_parser.add_argument("--db", default="data/newsroom.db")
land_parser.add_argument("--baseline", action="store_true")
land_parser.add_argument("--authorize-research", action="store_true", required=True)

review_parser = subparsers.add_parser("land-reviews")
review_parser.add_argument("--project", required=True)
review_parser.add_argument("--db", default="data/newsroom.db")
review_parser.add_argument("--limit", type=int, choices=range(1, 1001), metavar="1-1000", default=100)
review_parser.add_argument("--authorize-local", action="store_true", required=True)
review_parser.add_argument("--include-decisions", action="store_true")

resolve_parser = subparsers.add_parser("land-resolve")
resolve_parser.add_argument("input", help="JSON with review_sha256, decision, reviewer and reason")
resolve_parser.add_argument("--project", required=True)
resolve_parser.add_argument("--db", default="data/newsroom.db")
resolve_parser.add_argument("--authorize-local", action="store_true", required=True)

handoff_parser = subparsers.add_parser("engineering-handoff")
handoff_parser.add_argument("action", choices=("plan", "check"))
handoff_parser.add_argument("--repo", type=Path, default=Path("."))
handoff_parser.add_argument("--base-sha", required=True)
handoff_parser.add_argument("--task", required=True)

land_sources_parser = subparsers.add_parser("land-sources")
land_sources_parser.add_argument("--city", choices=("北京", "上海", "广州", "深圳", "杭州", "成都", "西安"))

discovery_parser = subparsers.add_parser("land-discover")
discovery_parser.add_argument("--project", required=True)
discovery_parser.add_argument("--db", default="data/newsroom.db")
discovery_parser.add_argument("--city", choices=("guangzhou", "xian"), default="guangzhou")
discovery_parser.add_argument("--pages", type=int, default=None, help="Guangzhou index pages (default 2); Xi’an supports one page")
discovery_parser.add_argument("--fetch-details", action="store_true")
discovery_parser.add_argument("--max-details", type=int, default=24)
discovery_parser.add_argument("--detail-offset", type=int, default=0)
discovery_parser.add_argument("--authorize-research", action="store_true", required=True)

queue_parser = subparsers.add_parser("astra-queue")
queue_parser.add_argument("--db", default="data/newsroom.db")
queue_commands = queue_parser.add_subparsers(dest="action", required=True)
submit_parser = queue_commands.add_parser("submit")
submit_parser.add_argument("input")
queue_commands.add_parser("run-once")
status_parser = queue_commands.add_parser("status")
status_parser.add_argument("job_id")
evidence_parser = queue_commands.add_parser("evidence")
evidence_parser.add_argument("job_id")
history_parser = queue_commands.add_parser("history")
history_parser.add_argument("project_id")
sources_parser = queue_commands.add_parser("sources")
sources_parser.add_argument("project_id")
compare_parser = queue_commands.add_parser("compare")
compare_parser.add_argument("previous_job")
compare_parser.add_argument("current_job")


def main() -> None:
    args = parser.parse_args()

    if args.command == "health":
        result = run_health_check(args.config)
    elif args.command == "run-once":
        result = run_once(args.config)
    elif args.command == "run-loop":
        result = run_loop(args.config, interval_seconds=args.interval, max_runs=args.max_runs)
    elif args.command == "newsroom-desk":
        result = run_newsroom_desk(args.config)
    elif args.command == "control-center":
        result = build_control_center()
    elif args.command == "executive":
        result = run_executive_intelligence()
    elif args.command == "land-reviews":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        queue = DurableNewsroomQueue(args.db)
        reviews = (queue.land_review_items(args.project, args.limit) if args.include_decisions
                   else queue.land_reviews(args.project, args.limit))
        result = {"project_id": args.project, "limit": args.limit, "reviews": reviews,
                  "verification_status": "needs_check", "publication_authorized": False}
    elif args.command == "land-resolve":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        try:
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or set(payload) != {
                    "review_sha256", "decision", "reviewer", "reason"}:
                raise ValueError("Unexpected review decision fields")
            result = DurableNewsroomQueue(args.db).resolve_land_review(
                args.project, authorized=args.authorize_local, **payload)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    elif args.command == "engineering-handoff":
        from subprocess import SubprocessError
        from codex.services.engineering_handoff import plan, check
        try:
            result = (plan if args.action == "plan" else check)(
                args.repo, args.base_sha, args.task)
        except (ValueError, OSError, SubprocessError) as exc:
            parser.error(str(exc))
    elif args.command == "land-sources":
        from codex.services.land_source_registry import list_land_sources
        result = list_land_sources(args.city)
    elif args.command == "land-discover":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        from codex.services.land_discovery import discover_guangzhou, discover_xian
        if args.city == "xian" and args.pages not in (None, 1):
            parser.error("Xi'an discovery supports exactly one index page")
        queue = DurableNewsroomQueue(args.db)
        options = dict(authorized=args.authorize_research, fetch_details=args.fetch_details,
                       max_details=args.max_details, detail_offset=args.detail_offset)
        if args.city == "xian":
            result = discover_xian(queue, args.project, **options)
        else:
            result = discover_guangzhou(queue, args.project,
                                        pages=2 if args.pages is None else args.pages, **options)
    elif args.command == "land-monitor":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        from codex.services.land_monitor import run_land_monitor
        sources = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = run_land_monitor(DurableNewsroomQueue(args.db), args.project, sources,
                                  authorized=args.authorize_research, baseline=args.baseline)
    elif args.command == "research-loop":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        from codex.services.research_loop import ResearchLoop
        from codex.services.tool_gateway import ToolGateway
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        gateway = ToolGateway(DurableNewsroomQueue(args.db), args.project,
                              max_calls=args.max_calls, approved_urls=args.approve_url)
        result = ResearchLoop(gateway, max_rounds=args.max_rounds).run(
            payload["topic"], payload.get("evidence"), authorized=args.authorize_research)
    elif args.command == "research-execute":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        from codex.services.research_executor import ResearchExecutor
        from codex.services.tool_gateway import ToolGateway
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        gateway = ToolGateway(DurableNewsroomQueue(args.db), args.project, max_calls=args.max_calls)
        result = ResearchExecutor(gateway).run(payload["plan"], payload.get("evidence"), authorized=args.authorize_local)
    elif args.command == "research-plan":
        from codex.services.research_planner import ResearchPlanner
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = ResearchPlanner().plan(payload)
    elif args.command == "astra-queue":
        from codex.services.durable_newsroom_queue import DurableNewsroomQueue
        queue = DurableNewsroomQueue(args.db)
        if args.action == "submit":
            payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
            result = {"job_id": queue.enqueue(payload)}
        elif args.action == "run-once":
            result = queue.run_once()
        elif args.action == "status":
            result = queue.get(args.job_id)
        elif args.action == "history":
            result = queue.project_history(args.project_id)
        elif args.action == "sources":
            result = queue.project_sources(args.project_id)
        elif args.action == "compare":
            result = queue.compare_evidence(args.previous_job, args.current_job)
        else:
            result = queue.evidence(args.job_id)
    elif args.command == "astra-newsroom":
        from codex.services.newsroom_agents import NewsroomAgents
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = NewsroomAgents(workers=args.workers).run(payload)
    elif args.command == "pipeline":
        result = run_realtime_pipeline({"connectors": []})
    else:
        parser.print_help()
        return

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()




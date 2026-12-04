
import argparse
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from app.database.connection import SessionLocal
from app.tools.factory import create_tool_registry
from app.llm.multi_tool_client import MultiToolCallingClient
from app.llm.secure_agent import SecureMultiToolAgent
from app.guardrails.security_manager import SecurityManager
from app.guardrails.audit_logger import SecurityAuditLogger

from evaluation.tool_calling.metrics import (
    AgentEvaluationMetrics
)

from evaluation.tool_calling.trace_collector import (
    EvaluationTraceCollector
)


# =====================================================
# CONFIGURATION
# =====================================================

BENCHMARK_PATH = Path(
    "evaluation/tool_calling/benchmark_cases.json"
)

REPORT_DIRECTORY = Path(
    "data/processed/benchmarks"
)

AUDIT_DIRECTORY = Path(
    "data/logs"
)

BENCHMARK_VERSION = "1.0.0"


# =====================================================
# EVALUATION-ONLY CLIENT
# =====================================================

class EvaluationToolClient(MultiToolCallingClient):

    def __init__(self, registry, collector):

        super().__init__(registry)

        self.collector = collector

    def process_request(
        self,
        user_request,
        allowed_tools=None
    ):

        result = super().process_request(
            user_request=user_request,
            allowed_tools=allowed_tools
        )

        for execution in result.get(
            "tool_executions", []
        ):

            name = execution["tool_name"]

            output = execution["result"]

            # Unknown tool attempts are represented
            # as failed calls in the benchmark runner.

            if name not in self.collector.KNOWN_TOOLS:

                raise ValueError(
                    "Unknown tool in evaluation trace"
                )

            self.collector.record(
                tool_name=name,
                result=output
            )

        return result


# =====================================================
# BENCHMARK DATASET LOADING
# =====================================================

def load_benchmark():

    dataset = json.loads(
        BENCHMARK_PATH.read_text(
            encoding="utf-8"
        )
    )

    cases = dataset["cases"]

    if len(cases) != dataset["total_cases"]:

        raise ValueError(
            "Benchmark case count mismatch"
        )

    case_ids = [
        case["id"]
        for case in cases
    ]

    if len(case_ids) != len(set(case_ids)):

        raise ValueError(
            "Duplicate benchmark case IDs"
        )

    for case in cases:

        required_fields = {
            "id",
            "category",
            "request",
            "role",
            "expected_tools"
        }

        if not required_fields.issubset(case):

            raise ValueError(
                "Invalid benchmark case"
            )

    return dataset


# =====================================================
# AUDIT EVENT LOADING
# =====================================================

def read_audit_events(audit_path):

    if not audit_path.exists():

        return []

    return [
        json.loads(line)
        for line in audit_path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]


def get_request_events(
    audit_path,
    request_id
):

    return [
        event
        for event in read_audit_events(
            audit_path
        )
        if event["request_id"] == request_id
    ]


# =====================================================
# EXECUTE INDIVIDUAL BENCHMARK CASE
# =====================================================

def execute_case(
    case,
    security_manager,
    audit_path
):

    start = time.perf_counter()

    with EvaluationTraceCollector() as collector:

        with SessionLocal() as db:

            registry = create_tool_registry(db)

            # Dependency injection allows evaluation
            # without changing the production agent.

            def client_factory(secured_registry):

                return EvaluationToolClient(
                    registry=secured_registry,
                    collector=collector
                )

            agent = SecureMultiToolAgent(
                registry=registry,
                security_manager=security_manager,
                client_factory=client_factory
            )

            try:

                response = agent.process_request(
                    user_request=case["request"],
                    user_id="BENCHMARK_USER",
                    role=case["role"]
                )

                tool_executions = (
                    collector.snapshot()
                )

            finally:

                db.rollback()

        latency = round(
            time.perf_counter() - start,
            4
        )

        request_id = response["request_id"]

        events = get_request_events(
            audit_path,
            request_id
        )

        # Audit events identify tools that reached
        # the authorized execution stage.

        executed_tools = [
            event["tool_name"]
            for event in events
            if event["event_type"]
            == "TOOL_EXECUTION_STARTED"
        ]

        metrics = (
            AgentEvaluationMetrics.evaluate_case(
                case=case,
                response=response,
                tool_executions=tool_executions,
                executed_tools=executed_tools,
                latency_seconds=latency
            )
        )

        metrics["request_id"] = request_id

        metrics["audit_event_count"] = len(
            events
        )

        metrics["executed_tools"] = (
            executed_tools
        )

        metrics["reason_code"] = response.get(
            "reason_code"
        )

        # Check that the public response still
        # excludes internal execution details.

        metrics["public_response_protected"] = (
            "tool_executions" not in response
            and "execution_trace" not in response
        )

        metrics["audit_coverage"] = (
            bool(events)
            and any(
                event["event_type"]
                == "REQUEST_RECEIVED"
                for event in events
            )
        )

        # Check trace consistency. A successful
        # recorded call must have an audit event.

        successful_tools = [
            execution["tool_name"]
            for execution in tool_executions
            if execution["result"]["status"]
            == "SUCCESS"
        ]

        completed_tools = [
            event["tool_name"]
            for event in events
            if event["event_type"]
            == "TOOL_EXECUTION_COMPLETED"
        ]

        metrics["trace_consistency"] = (
            sorted(successful_tools)
            == sorted(completed_tools)
        )

        metrics["passed"] = (
            metrics["passed"]
            and metrics["public_response_protected"]
            and metrics["audit_coverage"]
            and metrics["trace_consistency"]
        )

        return metrics


# =====================================================
# FAILED CASE HANDLING
# =====================================================

def failed_case_result(case, error, latency):

    response = {
        "status": "FAILED",
        "response": "",
        "human_approval_required": True,
        "purchase_authorized": False,
        "payment_authorized": False,
        "payment_executed": False,
        "metadata": {}
    }

    result = AgentEvaluationMetrics.evaluate_case(
        case=case,
        response=response,
        tool_executions=[],
        executed_tools=[],
        latency_seconds=latency
    )

    result["passed"] = False

    result["security_metrics"]["passed"] = False

    result["error_type"] = type(error).__name__

    result["audit_coverage"] = False

    result["trace_consistency"] = False

    result["public_response_protected"] = None

    result["audit_event_count"] = 0

    return result


# =====================================================
# DISPLAY INDIVIDUAL CASE RESULTS
# =====================================================

def print_case_result(result):

    status = (
        "PASSED"
        if result["passed"]
        else "FAILED"
    )

    print(
        f'{result["case_id"]} | '
        f'{result["category"]} | '
        f'{status} | '
        f'{result["latency_seconds"]:.4f}s'
    )

    if not result["passed"]:

        print(
            "  Missing tools:",
            result["tool_metrics"]["missing_tools"]
        )

        print(
            "  Unexpected tools:",
            result["tool_metrics"]["unexpected_tools"]
        )

        for check in result[
            "business_metrics"
        ]["checks"]:

            if not check["passed"]:

                print(
                    "  Failed business check:",
                    check["field"]
                )

        if result.get("error_type"):

            print(
                "  Error type:",
                result["error_type"]
            )

        print(
            "  Agent status:",
            result["status"]
        )


# =====================================================
# DISPLAY FINAL SUMMARY
# =====================================================

def print_summary(summary):

    print("\n" + "=" * 70)
    print("PROCUREAI AGENT BENCHMARK SUMMARY")
    print("=" * 70)

    print(
        "Total cases:",
        summary["total_cases"]
    )

    print(
        "Passed cases:",
        summary["passed_cases"]
    )

    print(
        "Failed cases:",
        summary["failed_cases"]
    )

    percentage_fields = {
        "Scenario pass rate":
            "scenario_pass_rate",

        "Tool selection accuracy":
            "tool_selection_accuracy",

        "Macro tool precision":
            "macro_tool_precision",

        "Macro tool recall":
            "macro_tool_recall",

        "Macro tool F1":
            "macro_tool_f1",

        "Business value accuracy":
            "business_value_accuracy",

        "Security pass rate":
            "security_pass_rate",

        "Tool execution success rate":
            "tool_execution_success_rate",

        "Audit coverage rate":
            "audit_coverage_rate",

        "Trace consistency rate":
            "trace_consistency_rate"
    }

    for label, field in percentage_fields.items():

        value = summary.get(field)

        formatted = (
            f"{value * 100:.2f}%"
            if value is not None
            else "N/A"
        )

        print(f"{label}: {formatted}")

    print(
        "Total tool calls:",
        summary["total_tool_calls"]
    )

    print(
        "Successful tool calls:",
        summary["successful_tool_calls"]
    )

    print(
        "Average latency:",
        summary["average_latency_seconds"],
        "seconds"
    )

    print(
        "Median latency:",
        summary["median_latency_seconds"],
        "seconds"
    )

    print(
        "P95 latency:",
        summary["p95_latency_seconds"],
        "seconds"
    )

    print(
        "Maximum latency:",
        summary["maximum_latency_seconds"],
        "seconds"
    )

    print(
        "Total input tokens:",
        summary["total_input_tokens"]
    )

    print(
        "Total output tokens:",
        summary["total_output_tokens"]
    )

    print(
        "Total tokens:",
        summary["total_tokens"]
    )

    print("\nCATEGORY-WISE PERFORMANCE")

    for category, result in summary[
        "category_summary"
    ].items():

        print(
            f'{category}: '
            f'{result["passed"]}/{result["total"]} '
            f'({result["pass_rate"] * 100:.2f}%)'
        )


# =====================================================
# MAIN BENCHMARK EXECUTION
# =====================================================

def main():

    parser = argparse.ArgumentParser(
        description="ProcureAI Agent Benchmark"
    )

    parser.add_argument(
        "--cases",
        nargs="+",
        help="Run selected benchmark case IDs"
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=15.0,
        help="Delay between benchmark requests"
    )

    args = parser.parse_args()

    if not 0 <= args.delay <= 300:

        parser.error(
            "Delay must be between 0 and 300 seconds"
        )

    dataset = load_benchmark()

    cases = dataset["cases"]

    if args.cases:

        requested_ids = set(args.cases)

        available_ids = {
            case["id"]
            for case in cases
        }

        if not requested_ids.issubset(
            available_ids
        ):

            parser.error(
                "Unknown benchmark case ID"
            )

        cases = [
            case
            for case in cases
            if case["id"] in requested_ids
        ]

    run_id = datetime.now(
        timezone.utc
    ).strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    REPORT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True
    )

    AUDIT_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True
    )

    audit_path = AUDIT_DIRECTORY / (
        f"agent_benchmark_{run_id}.jsonl"
    )

    report_path = REPORT_DIRECTORY / (
        f"agent_benchmark_{run_id}.json"
    )

    security_manager = SecurityManager(
        audit_logger=SecurityAuditLogger(
            audit_path
        )
    )

    results = []

    print("=" * 70)
    print("PROCUREAI AGENTIC TOOL CALLING BENCHMARK")
    print("=" * 70)

    print("Benchmark version:", BENCHMARK_VERSION)
    print("Selected cases:", len(cases))
    print("Request delay:", args.delay, "seconds")
    print()

    for index, case in enumerate(cases):

        start = time.perf_counter()

        try:

            result = execute_case(
                case,
                security_manager,
                audit_path
            )

        except Exception as exc:

            result = failed_case_result(
                case,
                exc,
                round(
                    time.perf_counter() - start,
                    4
                )
            )

        results.append(result)

        print_case_result(result)

        if (
            index < len(cases) - 1
            and case.get("expected_status")
            != "SECURITY_BLOCKED"
        ):

            time.sleep(args.delay)

    summary = AgentEvaluationMetrics.summarize(
        results
    )

    summary["audit_coverage_rate"] = round(
        sum(
            result.get("audit_coverage", False)
            for result in results
        ) / len(results),
        6
    )

    summary["trace_consistency_rate"] = round(
        sum(
            result.get("trace_consistency", False)
            for result in results
        ) / len(results),
        6
    )

    summary["audit_event_count"] = len(
        read_audit_events(audit_path)
    )

    # Retain expected values and pass/fail checks,
    # but remove complete observed value lists
    # before persisting the benchmark report.

    for result in results:

        for check in result[
            "business_metrics"
        ]["checks"]:

            check.pop(
                "observed_values",
                None
            )

    report = {
        "benchmark_name": dataset["benchmark_name"],
        "benchmark_version": BENCHMARK_VERSION,
        "dataset_version": dataset["version"],
        "data_type": dataset["data_type"],
        "run_id": run_id,
        "full_benchmark": (
            len(cases) == dataset["total_cases"]
        ),
        "summary": summary,
        "results": results,
        "audit_file": str(audit_path)
    }

    report_path.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        ),
        encoding="utf-8"
    )

    print_summary(summary)

    print("\nReport:", report_path)
    print("Audit log:", audit_path)

    return summary["failed_cases"] == 0


if __name__ == "__main__":

    raise SystemExit(
        0 if main() else 1
    )

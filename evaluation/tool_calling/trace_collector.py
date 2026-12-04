
from copy import deepcopy
from threading import Lock


class EvaluationTraceCollector:

    VERSION = "1.0.0"

    MAX_EXECUTIONS = 8

    KNOWN_TOOLS = frozenset({
        "search_products",
        "search_suppliers",
        "calculate_procurement_cost",
        "evaluate_quotations",
        "match_invoice"
    })

    ALLOWED_STATUSES = frozenset({
        "SUCCESS",
        "VALIDATION_ERROR",
        "EXECUTION_ERROR",
        "REGISTRY_ERROR"
    })

    def __init__(self):

        self._executions = []

        self._lock = Lock()

        self._closed = False

    # =================================================
    # RECORD VALIDATED TOOL EXECUTION
    # =================================================

    def record(self, tool_name, result):

        if not isinstance(tool_name, str):

            raise TypeError(
                "Tool name must be a string"
            )

        if tool_name not in self.KNOWN_TOOLS:

            raise ValueError(
                "Unknown evaluation tool"
            )

        if not isinstance(result, dict):

            raise TypeError(
                "Tool result must be a dictionary"
            )

        if result.get("tool_name") != tool_name:

            raise ValueError(
                "Tool identity mismatch"
            )

        status = result.get("status")

        if status not in self.ALLOWED_STATUSES:

            raise ValueError(
                "Invalid tool status"
            )

        if status == "SUCCESS":

            if not isinstance(
                result.get("data"), dict
            ):

                raise ValueError(
                    "Invalid successful tool data"
                )

        execution = {
            "tool_name": tool_name,
            "result": {
                "status": status,
                "data": (
                    deepcopy(result["data"])
                    if status == "SUCCESS"
                    else None
                )
            }
        }

        with self._lock:

            if self._closed:

                raise RuntimeError(
                    "Trace collector is closed"
                )

            if len(self._executions) >= (
                self.MAX_EXECUTIONS
            ):

                raise RuntimeError(
                    "Evaluation trace limit exceeded"
                )

            self._executions.append(
                execution
            )

    # =================================================
    # RETURN PRIVATE TRACE SNAPSHOT
    # =================================================

    def snapshot(self):

        with self._lock:

            return deepcopy(
                self._executions
            )

    # =================================================
    # GET SELECTED TOOL NAMES
    # =================================================

    def get_selected_tools(self):

        with self._lock:

            return [
                execution["tool_name"]
                for execution in self._executions
            ]

    # =================================================
    # GET SUCCESSFUL TOOL NAMES
    # =================================================

    def get_successful_tools(self):

        with self._lock:

            return [
                execution["tool_name"]
                for execution in self._executions
                if execution["result"]["status"]
                == "SUCCESS"
            ]

    # =================================================
    # EXECUTION COUNT
    # =================================================

    def count(self):

        with self._lock:

            return len(
                self._executions
            )

    # =================================================
    # CLOSE TRACE COLLECTION
    # =================================================

    def close(self):

        with self._lock:

            self._closed = True

    # =================================================
    # CLEAR PRIVATE EVALUATION DATA
    # =================================================

    def clear(self):

        with self._lock:

            self._executions.clear()

    # =================================================
    # CONTEXT MANAGER
    # =================================================

    def __enter__(self):

        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback
    ):

        self.close()

        self.clear()

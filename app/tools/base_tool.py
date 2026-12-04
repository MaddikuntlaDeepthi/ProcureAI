
import json
import logging
import time

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, ValidationError


logger = logging.getLogger(__name__)


class BaseTool(ABC):

    name: str

    description: str

    args_schema: type[BaseModel]

    version: str = "1.0.0"

    read_only: bool = True

    MAX_ARGUMENT_LENGTH = 20000


    def get_definition(self) -> dict:

        schema = self.args_schema.model_json_schema()

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": schema
            }
        }


    def get_metadata(self) -> dict:

        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "read_only": self.read_only
        }


    @abstractmethod
    def run(self, **kwargs) -> Any:

        """
        Every child tool must implement
        its own business logic.
        """

        raise NotImplementedError


    def execute(self, arguments: str | dict) -> dict:

        start_time = time.perf_counter()

        result = {
            "tool_name": self.name,
            "tool_version": self.version,
            "status": "PROCESSING",
            "data": None,
            "error": None
        }

        try:

            # Validate the argument format.

            if isinstance(arguments, str):

                if len(arguments) > self.MAX_ARGUMENT_LENGTH:

                    raise ValueError(
                        "Tool arguments exceed maximum length"
                    )

                validated = (
                    self.args_schema.model_validate_json(
                        arguments
                    )
                )

            elif isinstance(arguments, dict):

                serialized = json.dumps(
                    arguments,
                    allow_nan=False
                )

                if len(serialized) > self.MAX_ARGUMENT_LENGTH:

                    raise ValueError(
                        "Tool arguments exceed maximum length"
                    )

                validated = (
                    self.args_schema.model_validate(
                        arguments
                    )
                )

            else:

                raise TypeError(
                    "Arguments must be a JSON string or dictionary"
                )

            # Execute validated arguments.

            output = self.run(
                **validated.model_dump()
            )

            # Ensure the output is JSON serializable.

            json.dumps(
                output,
                allow_nan=False
            )

            result["status"] = "SUCCESS"

            result["data"] = output

        except ValidationError as exc:

            result["status"] = "VALIDATION_ERROR"

            result["error"] = {
                "code": "INVALID_ARGUMENTS",
                "message": "Tool argument validation failed",
                "details": [
                    {
                        "field": ".".join(
                            str(part)
                            for part in error["loc"]
                        ),
                        "type": error["type"],
                        "message": error["msg"]
                    }
                    for error in exc.errors(
                        include_input=False,
                        include_context=False,
                        include_url=False
                    )
                ]
            }

        except (TypeError, ValueError):

            result["status"] = "EXECUTION_ERROR"

            result["error"] = {
                "code": "INVALID_INPUT_OR_OUTPUT",
                "message": (
                    "The tool received invalid input "
                    "or produced invalid output."
                )
            }

        except Exception:

            logger.error(
                "Tool execution failed: %s",
                self.name
            )

            result["status"] = "EXECUTION_ERROR"

            result["error"] = {
                "code": "TOOL_EXECUTION_FAILED",
                "message": (
                    "The tool could not complete "
                    "the requested operation."
                )
            }

        finally:

            result["execution_time_seconds"] = round(
                time.perf_counter() - start_time,
                6
            )

        return result

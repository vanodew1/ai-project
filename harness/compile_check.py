"""Validate and compile a submission directory the way Kaggle does, without running a model."""
import sys
from pathlib import Path
from adk_submission.discovery import validate_directory, discover_declared_models
from adk_submission.compiler import compile_submission
from swegemma.context import SwegemmaContext
from swegemma.cli import _build_cli_model_registry

d = Path(sys.argv[1])
validate_directory(d)
print("validate ok; models:", discover_declared_models(d))
import inspect
print(inspect.signature(SwegemmaContext))
ctx = SwegemmaContext(problem_statement="x", task_id="t", repo="fastapi/fastapi")
agent = compile_submission(submission_dir=d, tool_registry=ctx.create_tools(), model_registry=_build_cli_model_registry(d))
def walk(a, depth=0):
    tools = [getattr(t, "name", type(t).__name__) for t in getattr(a, "tools", [])]
    print("  " * depth + f"{type(a).__name__} {a.name} tools={tools}")
    for s in getattr(a, "sub_agents", []):
        walk(s, depth + 1)
walk(agent)

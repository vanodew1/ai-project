"""Dump the tool declarations the harness gives the model for a submission (ADK FunctionDeclarations)."""
import asyncio, json, sys
from pathlib import Path
from adk_submission.compiler import compile_submission
from swegemma.context import SwegemmaContext
from swegemma.cli import _build_cli_model_registry

d = Path(sys.argv[1])
ctx = SwegemmaContext(problem_statement="x", task_id="t", repo="psf/requests")
agent = compile_submission(submission_dir=d, tool_registry=ctx.create_tools(), model_registry=_build_cli_model_registry(d))

async def main():
    tools = await agent.canonical_tools()
    out = []
    for t in tools:
        decl = t._get_declaration()
        if decl is not None:
            out.append(decl.model_dump(exclude_none=True, mode="json"))
    print(json.dumps(out, indent=1))
asyncio.run(main())

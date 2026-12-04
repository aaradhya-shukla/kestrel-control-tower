"""Ask-anything (D-23 to D-25): an LLM picks governed tools; the server runs them in the view's
scope, refuses anything outside it, and blocks any answer whose numbers the tools did not give.
"""

import json
from pathlib import Path

import duckdb

from app.auth.scope import Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest, OutOfScope
from app.llm import grounding
from app.llm.client import LLMClient
from app.llm.tools import CANNOT_ANSWER, NOT_BUILT, RegionNotFound, build_tools, execute
from app.services.question_log import log_question

PROMPT_VERSION = "system_v1"
PROMPTS = Path(__file__).resolve().parents[1] / "llm" / "prompts"
MAX_ROUNDS = 5
MAX_ARG_RETRIES = 2  # correctable argument errors handed back to the model before giving up


def system_prompt(view: Scope, as_of: str, version: str = PROMPT_VERSION) -> str:
    text = (PROMPTS / f"{version}.md").read_text(encoding="utf-8")
    return text.replace("{view}", view.label).replace("{as_of}", as_of)


def _cannot_answer_text(args: dict) -> str:
    text = NOT_BUILT.get(args.get("topic", "other"), NOT_BUILT["other"])
    closest = args.get("closest")
    if closest and closest != "none":
        text += f" The closest governed answer is {closest.replace('_', ' ')}."
    return text


def ask(
    con: duckdb.DuckDBPyConnection,
    question: str,
    *,
    view: Scope,
    llm: LLMClient,
    data_dir: Path,
    max_rounds: int = MAX_ROUNDS,
) -> dict:
    question = question.strip()
    if not question:
        raise InvalidRequest("ask needs a question")
    if len(question) > 1000:
        raise InvalidRequest("questions are limited to 1,000 characters")

    dates = read_dates(con)
    tools = build_tools(con)
    specs = [t.spec() for t in tools.values()]
    system = system_prompt(view, dates.as_of.isoformat())
    messages: list[dict] = [{"role": "user", "content": question}]
    calls: list[dict] = []
    results: list[dict] = []
    arg_errors = 0
    served_by: list[str] = []  # every model that produced a turn, in order, without repeats

    def reply(status: str, answer: str, **extra) -> dict:
        return {
            "status": status,
            "answer": answer,
            "question": question,
            "scope": view.to_dict(),
            "tool_calls": calls,
            "as_of": dates.as_of.isoformat(),
            "prompt_version": PROMPT_VERSION,
            "model": llm.model,
            "served_by": served_by,
            **extra,
        }

    for _ in range(max_rounds):
        r = llm.complete(system=system, messages=messages, tools=specs)
        if r.served_by and r.served_by not in served_by:
            served_by.append(r.served_by)
        if r.refused:
            return reply("declined", r.text or "The model declined to answer this question.")
        if not r.tool_calls:
            answer = (r.text or "").strip()
            g = grounding.check(answer, results, question)
            if not g.ok:
                return reply(
                    "blocked",
                    "Answer blocked: it contained numbers that are not in the data returned "
                    f"for this question ({', '.join(g.unmatched)}).",
                    grounding=g.to_dict(),
                )
            return reply("answered", answer, grounding=g.to_dict())

        messages.append(
            {"role": "assistant", "content": r.text, "raw": r.raw,
             "tool_calls": [{"id": c.id, "name": c.name, "args": c.args} for c in r.tool_calls]}
        )  # fmt: skip
        for call in r.tool_calls:
            record = {"name": call.name, "args": call.args}
            calls.append(record)
            try:
                out = execute(con, tools, view, call.name, call.args)
            except OutOfScope as e:
                # refused, never rewritten: the model gets no turn to answer anyway
                record["error"] = str(e)
                return reply("refused", str(e))
            except RegionNotFound as e:
                record["error"] = str(e)
                log_question(data_dir, question, scope=view.label, reason="unknown_region")
                return reply("cannot_answer", f"I can't answer that: {e}")
            except InvalidRequest as e:
                # a bad argument: tell the model so it can correct the call, at most twice
                record["error"] = str(e)
                arg_errors += 1
                if arg_errors > MAX_ARG_RETRIES:
                    return reply(
                        "failed",
                        f"I couldn't form a valid query for this question after {MAX_ARG_RETRIES} "
                        f"corrections (last problem: {e}). Try rephrasing it, or name the metric "
                        "and period.",
                    )
                out = {"error": str(e)}
            if call.name == CANNOT_ANSWER and "error" not in out:
                topic, closest = out.get("topic", "other"), out.get("closest")
                log_question(data_dir, question, scope=view.label, reason=topic, closest=closest)
                return reply("cannot_answer", _cannot_answer_text(out))
            if "error" not in out:
                results.append(out)
                record["output"] = out
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                             "content": json.dumps(out, default=str),
                             "is_error": "error" in out})  # fmt: skip

    return reply("incomplete", f"No answer after {max_rounds} rounds of tool calls.")

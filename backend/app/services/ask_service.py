"""Ask-anything (D-23 to D-25): an LLM picks governed tools; the server runs them in the view's
scope, refuses anything outside it, and blocks any answer whose numbers the tools did not give.
"""

import json
import logging
import time
from pathlib import Path

import duckdb

from app.auth.scope import Scope
from app.core.db import read_dates
from app.core.errors import InvalidRequest, OutOfScope
from app.llm import grounding
from app.llm.client import LLMClient
from app.llm.tools import CANNOT_ANSWER, NOT_BUILT, RegionNotFound, build_tools, execute
from app.services.question_log import log_question

log = logging.getLogger("kestrel.ask")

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

    started = time.perf_counter()
    model_ms: list[float] = []

    def reply(status: str, answer: str, cannot_answer: str | None = None, **extra) -> dict:
        # one summary line per question: never the question's text (the question log keeps it)
        g = extra.get("grounding")
        log.log(
            logging.WARNING if status in ("refused", "blocked", "failed") else logging.INFO,
            "ask status=%s view=%s question_chars=%d tools=%s grounding=%s arg_retries=%d "
            "model_calls=%d model_ms=%s served_by=%s total_ms=%.0f%s",
            status, view.label, len(question), [c["name"] for c in calls],
            "n/a" if g is None else ("pass" if g["ok"] else "fail"), arg_errors,
            len(model_ms), [round(m) for m in model_ms], served_by,
            (time.perf_counter() - started) * 1000,
            f" cannot_answer={cannot_answer}" if cannot_answer else "",
        )  # fmt: skip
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
        t0 = time.perf_counter()
        r = llm.complete(system=system, messages=messages, tools=specs)
        model_ms.append((time.perf_counter() - t0) * 1000)
        log.info("model call %d latency_ms=%.0f served_by=%s tool_calls=%d", len(model_ms),
                 model_ms[-1], r.served_by, len(r.tool_calls))  # fmt: skip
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
            log.info("tool call %s args=%s", call.name, json.dumps(call.args, default=str)[:300])
            try:
                out = execute(con, tools, view, call.name, call.args)
            except OutOfScope as e:
                # refused, never rewritten: the model gets no turn to answer anyway
                record["error"] = str(e)
                return reply("refused", str(e))
            except RegionNotFound as e:
                record["error"] = str(e)
                log_question(data_dir, question, scope=view.label, reason="unknown_region")
                return reply(
                    "cannot_answer", f"I can't answer that: {e}", cannot_answer="unknown_region"
                )
            except InvalidRequest as e:
                # a bad argument: tell the model so it can correct the call, at most twice
                record["error"] = str(e)
                arg_errors += 1
                log.info("tool call %s rejected (retry %d): %s", call.name, arg_errors, e)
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
                return reply("cannot_answer", _cannot_answer_text(out), cannot_answer=topic)
            if "error" not in out:
                results.append(out)
                record["output"] = out
            messages.append({"role": "tool", "tool_call_id": call.id, "name": call.name,
                             "content": json.dumps(out, default=str),
                             "is_error": "error" in out})  # fmt: skip

    return reply("incomplete", f"No answer after {max_rounds} rounds of tool calls.")

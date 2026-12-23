"""Asks Claude, with an API key.

The `anthropic` package is loaded at the first question: loading it is slow, and would keep the
window of the studio waiting.
"""

from collections.abc import Callable

from pydantic import BaseModel

from cvbuilder.models import MAX_TOKENS, TIMEOUT, AIError, Model, Usage, refused


def ask[T: BaseModel](
    key: str,
    model: Model,
    background: str,
    task: str,
    answer: type[T],
    used: Callable[[Usage], None],
) -> T:
    """Give Claude a task, and get an answer in the given format.

    The background comes first and stays the same between questions, so Claude can reuse it for
    five minutes ("prompt caching"). Reused text costs a tenth or less of the normal price.
    """
    import anthropic

    client = anthropic.Anthropic(api_key=key, timeout=TIMEOUT)
    try:
        response = client.messages.parse(
            model=model.id,
            max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": background, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": task}],
            output_format=answer,
            output_config={"effort": model.effort},
        )
    except anthropic.APIStatusError as error:
        raise refused("Claude", error.status_code) from error
    except anthropic.APIConnectionError as error:
        raise AIError("Claude can't be reached. Check your connection.") from error
    except ValueError as error:  # the answer was cut off, so it is not valid JSON
        raise AIError("Claude gave no complete answer, try again") from error
    usage = response.usage
    used(
        Usage(
            new=usage.input_tokens,
            out=usage.output_tokens,
            saved=usage.cache_creation_input_tokens or 0,
            reused=usage.cache_read_input_tokens or 0,
        )
    )
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise AIError(f"Claude gave no complete answer ({response.stop_reason})")
    return response.parsed_output


def check(key: str) -> None:
    """Ask for the list of models, which is free, to see whether a key works."""
    import anthropic

    try:
        anthropic.Anthropic(api_key=key, timeout=20).models.list(limit=1)
    except anthropic.APIStatusError as error:
        raise refused("Claude", error.status_code) from error
    except anthropic.APIConnectionError as error:
        raise AIError("Claude can't be reached. Check your connection.") from error

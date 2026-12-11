import base64
import logging
from decimal import Decimal
from functools import cached_property
from typing import Any

import anthropic
from pydantic import ValidationError

from src.core.config import settings
from src.integrations.claude.schemas import AiQuiz, AiResult

logger = logging.getLogger(__name__)

MILLION = 1_000_000


class ClaudeError(Exception):
    """Claude did not answer, so nothing was billed."""


class ClaudeClient:
    """Makes quizzes with Claude. Synchronous: call it only from Celery workers."""

    @property
    def is_configured(self) -> bool:
        return bool(settings.ANTHROPIC_API_KEY)

    @cached_property
    def sdk(self) -> anthropic.Anthropic:
        # Created on first use, so every forked worker process owns its connections.
        return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=600)

    def generate(self, system: str, text: str, pdf: bytes | None = None) -> AiResult:
        try:
            with self._stream(**self._request(system, text, pdf)) as stream:
                try:
                    message = stream.get_final_message()
                except Exception as error:  # also the time limit of the task
                    return self._cut_result(stream, error)
        except anthropic.APIStatusError as error:
            logger.error("Claude rejected the request: %s %s", error.status_code, error.message)
            raise ClaudeError from error
        except anthropic.AnthropicError as error:
            logger.error("Claude is unavailable: %r", error)
            raise ClaudeError from error

        quiz, failure = self._parse(message)
        return self._result(message, message.usage.output_tokens, quiz, failure)

    def _cut_result(self, stream: Any, error: Exception) -> AiResult:
        """Whatever Claude wrote before the connection broke is billed too."""
        try:
            message = stream.current_message_snapshot
        except AssertionError:  # nothing was written yet
            raise error from None
        logger.error("Claude's answer was cut: %r", error)
        written = sum(len(block.text) for block in message.content if block.type == "text")
        # The real number comes at the very end, so this one is an estimate.
        output_tokens = max(message.usage.output_tokens, written // 4)
        return self._result(message, output_tokens, None, "ai_failed")

    @staticmethod
    def _result(
        message: Any, output_tokens: int, quiz: AiQuiz | None, failure: str | None
    ) -> AiResult:
        usage = message.usage
        input_tokens = sum(
            count or 0
            for count in (
                usage.input_tokens,
                usage.cache_creation_input_tokens,
                usage.cache_read_input_tokens,
            )
        )
        return AiResult(
            quiz=quiz,
            error=failure,
            model=message.model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost(input_tokens, output_tokens),
        )

    def _stream(self, **request: Any):
        # Streaming: a long answer would not fit into the timeout of a plain request.
        if settings.AI_REFUSAL_FALLBACK:
            return self.sdk.beta.messages.stream(
                **request, fallbacks="default", betas=["server-side-fallback-2026-07-01"]
            )
        return self.sdk.messages.stream(**request)

    @staticmethod
    def _request(system: str, text: str, pdf: bytes | None) -> dict[str, Any]:
        content: list[dict[str, Any]] = [{"type": "text", "text": text}]
        if pdf is not None:
            source = {
                "type": "base64",
                "media_type": "application/pdf",
                "data": base64.b64encode(pdf).decode(),
            }
            content.insert(0, {"type": "document", "source": source})
        output: dict[str, Any] = {
            "format": {"type": "json_schema", "schema": AiQuiz.model_json_schema()}
        }
        if settings.AI_EFFORT:
            output["effort"] = settings.AI_EFFORT
        return {
            "model": settings.AI_MODEL,
            "max_tokens": settings.AI_MAX_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": content}],
            "output_config": output,
        }

    @staticmethod
    def _parse(message: Any) -> tuple[AiQuiz | None, str | None]:
        if message.stop_reason == "refusal":
            return None, "refused"
        # A cut answer is not used: the quiz would silently lose its end.
        if message.stop_reason != "end_turn":
            logger.error("Claude stopped early: %s", message.stop_reason)
            return None, "ai_failed"
        answer = "".join(block.text for block in message.content if block.type == "text")
        try:
            return AiQuiz.model_validate_json(answer), None
        except ValidationError:
            logger.error("Claude returned unexpected JSON")
            return None, "ai_failed"


def cost(input_tokens: int, output_tokens: int) -> Decimal:
    price = settings.AI_INPUT_PRICE * input_tokens + settings.AI_OUTPUT_PRICE * output_tokens
    if 0 < settings.AI_LONG_PROMPT_TOKENS < input_tokens:
        price *= settings.AI_LONG_PRICE_FACTOR
    return price / MILLION


claude_client = ClaudeClient()

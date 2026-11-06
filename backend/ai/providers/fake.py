"""测试用假 Provider：按脚本返回固定文本，不访问网络。"""

from __future__ import annotations

from typing import Any

from langchain_core.callbacks.manager import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from .openai_compatible import _content_to_text


class ScriptedChatModel(BaseChatModel):
    provider_name: str = "fake"
    model_name: str = "scripted"
    responses: list[str] = Field(min_length=1)
    calls: list[str] = Field(default_factory=list)
    call_count: int = Field(default=0)
    last_attempts: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted-fake-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        human_text = "\n".join(
            _content_to_text(message.content) for message in messages if message.type == "human"
        )
        self.calls.append(human_text)
        index = min(self.call_count, len(self.responses) - 1)
        self.call_count += 1
        self.last_attempts = 1
        text = self.responses[index]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

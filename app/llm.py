from pathlib import Path

from .config import ConfigError, Settings

SYSTEM_PROMPT = Path(__file__).with_name("summary_prompt.txt").read_text(encoding="utf-8")


def build_summarizer(settings: Settings):
    if not settings.llm_enabled:
        return None

    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        raise ConfigError("Установите зависимости LLM: pip install '.[llm]'.") from None

    model = ChatOpenAI(
        model=settings.model,
        api_key=settings.api_key or "unused",
        base_url=settings.base_url or None,
        timeout=30,
        max_retries=0,
    )

    async def summarize(text: str) -> str:
        reply = await model.ainvoke([("system", SYSTEM_PROMPT), ("human", text)])
        return reply.text.strip()

    return summarize

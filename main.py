import asyncio
import random
import re
from dataclasses import dataclass, field
from sys import maxsize

from astrbot.api import logger, star
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star
from astrbot.core import AstrBotConfig
from astrbot.core.star.filter.event_message_type import EventMessageType

DEFAULT_PATTERN = (
    r"(?P<target>[^\n\r\uFF0C\u3002\uFF01\uFF1F?\s]{1,16})"
    r"\u662f\u597d\u5973\u5b69\u5417[\uFF1F?]?$"
)
DEFAULT_REPLY_TEMPLATE = "\u522b\u9017\u4f60{target}\u59d0\u7b11\u4e86"
DEFAULT_SEND_MODE = "normal"
DEFAULT_PREFIX_WORDS = [
    "\u8bf7\u95ee",
    "\u4f60\u89c9\u5f97",
    "\u4f60\u8bf4",
    "\u6211\u8bf4",
    "\u90a3\u4e2a",
    "\u8fd9\u4e2a",
    "\u4e00\u4e0b",
    "\u8bf7\u6559",
    "\u60f3\u95ee",
]


@dataclass(slots=True)
class GoodGirlConfig:
    enable: bool = True
    scope: str = "group"
    pattern: str = DEFAULT_PATTERN
    reply_template: str = DEFAULT_REPLY_TEMPLATE
    custom_reply_rules: list[dict] = field(default_factory=list)
    strip_prefix_words: list[str] = field(
        default_factory=lambda: list(DEFAULT_PREFIX_WORDS)
    )
    max_target_length: int = 16
    send_mode: str = DEFAULT_SEND_MODE
    vertical_delay_ms: int = 350
    vertical_jitter_ms: int = 120
    stop_event_after_reply: bool = True

    @classmethod
    def from_config(cls, config: AstrBotConfig | dict | None) -> "GoodGirlConfig":
        raw = dict(config or {})
        send_mode = str(raw.get("send_mode") or DEFAULT_SEND_MODE).strip().lower()
        if send_mode not in {"normal", "vertical"}:
            send_mode = DEFAULT_SEND_MODE
        return cls(
            enable=bool(raw.get("enable", True)),
            scope=str(raw.get("scope", "group") or "group").strip().lower(),
            pattern=str(raw.get("pattern") or DEFAULT_PATTERN),
            reply_template=str(raw.get("reply_template") or DEFAULT_REPLY_TEMPLATE),
            custom_reply_rules=list(raw.get("custom_reply_rules") or []),
            strip_prefix_words=list(raw.get("strip_prefix_words") or DEFAULT_PREFIX_WORDS),
            max_target_length=max(1, int(raw.get("max_target_length", 16) or 16)),
            send_mode=send_mode,
            vertical_delay_ms=max(0, int(raw.get("vertical_delay_ms", 350) or 0)),
            vertical_jitter_ms=max(0, int(raw.get("vertical_jitter_ms", 120) or 0)),
            stop_event_after_reply=bool(raw.get("stop_event_after_reply", True)),
        )


@star.register(
    "astrbot_plugin_good_girl",
    "Codex",
    "\u62e6\u622a\u201cxx\u662f\u597d\u5973\u5b69\u5417\u201d\u5e76\u56de\u590d\u201c\u522b\u9017\u4f60xx\u59d0\u7b11\u4e86\u201d",
    "0.1.0",
)
class Main(Star):
    def __init__(self, context: Context, config: AstrBotConfig | None = None) -> None:
        super().__init__(context)
        self.context = context
        self.config = config
        self.plugin_config = GoodGirlConfig.from_config(config)
        self._compiled_pattern = self._compile_pattern(self.plugin_config.pattern)

    @staticmethod
    def _compile_pattern(pattern: str) -> re.Pattern[str]:
        try:
            compiled = re.compile(pattern)
        except re.error as exc:
            logger.error(
                "[good-girl] invalid regex pattern %r, fallback to default. error=%s",
                pattern,
                exc,
            )
            compiled = re.compile(DEFAULT_PATTERN)
        if "target" not in compiled.groupindex:
            logger.warning(
                "[good-girl] regex %r has no named group 'target', fallback to default.",
                pattern,
            )
            return re.compile(DEFAULT_PATTERN)
        return compiled

    def _scope_matches(self, event: AstrMessageEvent) -> bool:
        scope = self.plugin_config.scope
        if scope == "all":
            return True
        if scope == "group":
            return bool(event.get_group_id())
        if scope == "private":
            return not bool(event.get_group_id())
        return bool(event.get_group_id())

    def _normalize_target(self, target: str) -> str:
        cleaned = self._clean_name(target)
        if not cleaned:
            return ""

        for prefix in self.plugin_config.strip_prefix_words or []:
            prefix_text = str(prefix or "").strip()
            if prefix_text and cleaned.startswith(prefix_text):
                cleaned = cleaned[len(prefix_text) :].strip()

        return self._clean_name(cleaned)

    def _normalize_rule_target(self, target: str) -> str:
        return self._clean_name(target)

    def _clean_name(self, value: str) -> str:
        cleaned = str(value or "").strip()
        cleaned = cleaned.strip("\uFF0C\u3002\uFF01\uFF1F?\u3001,.! ")
        if len(cleaned) > self.plugin_config.max_target_length:
            return ""
        return cleaned

    def _resolve_custom_reply_template(self, target: str) -> str | None:
        for rule in self.plugin_config.custom_reply_rules or []:
            if not isinstance(rule, dict):
                continue
            rule_target = self._normalize_rule_target(rule.get("target_name", ""))
            if not rule_target or rule_target != target:
                continue
            template = str(rule.get("reply_template") or "").strip()
            if template:
                return template
        return None

    def _build_reply(self, target: str) -> str:
        template = self._resolve_custom_reply_template(target)
        if not template:
            template = self.plugin_config.reply_template or DEFAULT_REPLY_TEMPLATE
        try:
            return template.format(target=target)
        except Exception:
            logger.warning(
                "[good-girl] invalid reply template %r, fallback to default.",
                template,
            )
            return DEFAULT_REPLY_TEMPLATE.format(target=target)

    def _vertical_units(self, text: str) -> list[str]:
        return [char for char in str(text or "") if not char.isspace()]

    def _next_vertical_delay_seconds(self) -> float:
        base_ms = max(0, self.plugin_config.vertical_delay_ms)
        jitter_ms = max(0, self.plugin_config.vertical_jitter_ms)
        if jitter_ms > 0:
            actual_ms = base_ms + random.randint(-jitter_ms, jitter_ms)
        else:
            actual_ms = base_ms
        return max(0, actual_ms) / 1000.0

    async def _send_reply(self, event: AstrMessageEvent, reply: str) -> None:
        if self.plugin_config.send_mode != "vertical":
            await event.send(event.plain_result(reply))
            return

        units = self._vertical_units(reply)
        if not units:
            return

        for index, unit in enumerate(units):
            await event.send(event.plain_result(unit))
            if index < len(units) - 1:
                await asyncio.sleep(self._next_vertical_delay_seconds())

    @filter.event_message_type(EventMessageType.ALL, priority=maxsize - 100)
    async def handle_good_girl_question(self, event: AstrMessageEvent) -> None:
        if not self.plugin_config.enable:
            return
        if event.is_at_or_wake_command:
            return
        if not self._scope_matches(event):
            return

        text = event.get_message_str().strip()
        if not text:
            return

        matched = self._compiled_pattern.search(text)
        if not matched:
            return

        target = self._normalize_target(matched.group("target"))
        if not target:
            logger.info("[good-girl] ignored matched text due to empty target: %r", text)
            return

        reply = self._build_reply(target)
        await self._send_reply(event, reply)
        if self.plugin_config.stop_event_after_reply:
            event.stop_event()

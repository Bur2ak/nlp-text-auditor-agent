"""Ajan döngüsü: LLM (planlama/karar) ⇄ MCP Client ⇄ MCP Server.

    kullanıcı isteği
        → LLM: hangi araç? (araç listesi MCP'den KEŞFEDİLİR, kodda sabit değil)
        → MCP call_tool → gözlem (tool result) → durum güncelle
        → LLM: görev bitti mi? Hayır → yeni karar (döngü) / Evet → nihai yanıt
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from contextlib import AsyncExitStack
from typing import Protocol

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import APIConnectionError, APIError, AsyncOpenAI, InternalServerError, RateLimitError

from .config import ROOT, Settings, settings as default_settings
from server.nlp.text_utils import detect_language

from .prompts import ANSWER_LANGUAGE_NOTE, DOCUMENT_LOADED_NOTE, LANGUAGE_NAMES, SYSTEM_PROMPT
from .state import AgentState, ToolCallRecord

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_RETRY_RE = re.compile(r"retry in (\d+(?:\.\d+)?)s|retryDelay'?\"?:\s*'?\"?(\d+)s", re.IGNORECASE)
RATE_LIMIT_RETRIES = 4
MAX_RATE_LIMIT_WAIT = 120.0  # daha uzunsa dakikalık değil GÜNLÜK kota dolmuştur
SERVER_ERROR_DELAYS = (5.0, 10.0, 20.0, 30.0)  # 5xx (ör. Gemini 503 "high demand") bekleme adımları


class QuotaExhausted(Exception):
    """Beklemekle geçmeyecek kadar uzun hız sınırı (ör. günlük ücretsiz kota)."""


def _retry_delay(exc: RateLimitError) -> float:
    """Sağlayıcının önerdiği bekleme süresi (Gemini bunu hata gövdesinde verir)."""
    m = _RETRY_RE.search(f"{exc} {getattr(exc, 'body', '')}")
    delay = float(m.group(1) or m.group(2)) if m else 20.0
    return delay + 1.0


_LEVEL_WORDS = ("ilkokul", "ortaokul", "lise", "üniversite", "universite", "düzey", "seviye",
                "okunabilir", "reading level", "readable", "high school", "middle school", "grade")


def _asks_for_level(request: str) -> bool:
    """Kullanıcı açıkça bir okunabilirlik hedefi istedi mi? (istemediyse zorlamayız)"""
    r = request.lower()
    return any(w in r for w in _LEVEL_WORDS)


class Reporter(Protocol):
    """Ajanın yaptıklarını gösteren arayüz (terminal, test, sessiz)."""
    def tools_discovered(self, tools: list) -> None: ...
    def step(self, n: int) -> None: ...
    def thought(self, text: str) -> None: ...
    def tool_call(self, name: str, args: dict) -> None: ...
    def tool_result(self, rec: ToolCallRecord) -> None: ...
    def completion_check(self, note: str) -> None: ...
    def final(self, state: AgentState) -> None: ...


class SilentReporter:
    def __getattr__(self, _name):
        return lambda *a, **k: None


def _result_payload(result) -> dict | str:
    """MCP CallToolResult → dict (yapısal çıktı varsa) ya da düz metin."""
    if getattr(result, "structuredContent", None):
        sc = result.structuredContent
        return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
    text = "\n".join(getattr(c, "text", "") for c in result.content)
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return text


class TextAuditorAgent:
    def __init__(self, reporter: Reporter | None = None, cfg: Settings = default_settings):
        self.cfg = cfg
        self.reporter = reporter or SilentReporter()
        self.llm = AsyncOpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=cfg.llm_timeout,
                                 max_retries=0)  # 429 beklemesini _create yönetir
        self._stack = AsyncExitStack()
        self.session: ClientSession | None = None
        self.tools: list = []
        self.openai_tools: list[dict] = []

    # ------------------------------------------------------------ MCP bağlantısı
    async def __aenter__(self):
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "server.mcp_server"], cwd=str(ROOT))
        try:
            read, write = await self._stack.enter_async_context(stdio_client(params))
            self.session = await self._stack.enter_async_context(ClientSession(read, write))
            await self.session.initialize()
            await self.discover_tools()
        except BaseException:
            await self._stack.aclose()
            raise
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def discover_tools(self) -> None:
        """Tool Discovery: araç adları/açıklamaları/şemaları sunucudan okunur."""
        self.tools = (await self.session.list_tools()).tools
        self.openai_tools = [
            {"type": "function", "function": {
                "name": t.name, "description": t.description or "",
                "parameters": t.inputSchema or {"type": "object", "properties": {}}}}
            for t in self.tools
        ]
        self.reporter.tools_discovered(self.tools)

    async def call_tool(self, state: AgentState, name: str, args: dict) -> ToolCallRecord:
        self.reporter.tool_call(name, args)
        t0 = time.perf_counter()
        try:
            res = await self.session.call_tool(name, args)
            payload, ok = _result_payload(res), not res.isError
        except Exception as exc:  # taşıma/protokol hatası
            payload, ok = f"{type(exc).__name__}: {exc}", False
        rec = ToolCallRecord(state.step, name, args, ok, payload, round(time.perf_counter() - t0, 2))
        state.record(rec)
        self.reporter.tool_result(rec)
        return rec

    # ------------------------------------------------------------ ajan döngüsü
    async def run(self, request: str, document_text: str | None = None,
                  document_path: str | None = None) -> AgentState:
        state = AgentState(request=request)
        user_content = request

        # Girdi dosyası/metni MCP üzerinden sunucuya kaydedilir; LLM'e yalnızca doc_id gider.
        if document_text or document_path:
            args = {"path": document_path} if document_path else {"text": document_text}
            rec = await self.call_tool(state, "load_document", args)
            if not rec.ok:
                state.status = "load_error"
                state.final_answer = f"Doküman yüklenemedi: {rec.result}"
                self.reporter.final(state)
                return state
            user_content += "\n\n" + DOCUMENT_LOADED_NOTE.format(**rec.result)
        req_lang = detect_language(request)["language"]
        user_content += "\n" + ANSWER_LANGUAGE_NOTE.format(language_name=LANGUAGE_NAMES[req_lang])

        messages: list[dict] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
        tool_names = {t.name for t in self.tools}
        failed_calls: set[str] = set()
        verify_nudges = 0
        # Ollama / OpenAI uyumlu API'lerde "düşünen" modellerin düşünme modunu kapatır
        extra = {"reasoning_effort": "none"} if self.cfg.disable_thinking else {}

        while state.step < self.cfg.max_steps:
            state.step += 1
            self.reporter.step(state.step)
            try:
                resp = await self._create(
                    model=self.cfg.model, messages=messages, tools=self.openai_tools,
                    temperature=self.cfg.temperature, extra_body=extra)
            except APIConnectionError:
                return self._fail(state, f"LLM sunucusuna bağlanılamadı ({self.cfg.base_url}). "
                                         "Ollama çalışıyor mu? → `ollama serve`")
            except QuotaExhausted as exc:
                return self._fail(state, str(exc))
            except APIError as exc:
                return self._fail(state, f"LLM hatası: {exc} {getattr(exc, 'body', '') or ''}".strip())

            msg = resp.choices[0].message
            content = _THINK_RE.sub("", msg.content or "").strip()
            if content and msg.tool_calls:
                self.reporter.thought(content)

            # Görev tamamlandı mı? → LLM araç istemiyorsa nihai yanıtı vermek istiyordur.
            if not msg.tool_calls:
                note = self._completion_problem(state, content, tool_names)
                if note and verify_nudges < 3:
                    # Doğrulanmamış iddiayla bitirmeye izin verme: döngüye geri gönder
                    verify_nudges += 1
                    self.reporter.completion_check(note)
                    messages += [{"role": "assistant", "content": content},
                                 {"role": "user", "content": note}]
                    continue
                state.status, state.final_answer = "completed", content
                self.reporter.final(state)
                return state

            # Araç çağrılarını olduğu gibi geri gönder: Gemini 3 gibi sağlayıcılar ek alanlar
            # (ör. extra_content.google.thought_signature) koyar ve bir sonraki istekte
            # bunları geri ister; elle yeniden kurmak bu alanları düşürür → HTTP 400.
            tool_calls = []
            for tc in msg.tool_calls:
                d = tc.model_dump(exclude_none=True)
                d["function"]["arguments"] = tc.function.arguments or "{}"
                tool_calls.append(d)
            messages.append({"role": "assistant", "content": content, "tool_calls": tool_calls})

            for tc in msg.tool_calls:
                name, raw = tc.function.name, tc.function.arguments or "{}"
                # --- Hata yönetimi: LLM kaynaklı hatalar araç çağrılmadan yakalanır
                if name not in tool_names:
                    out = {"error": f"Unknown tool '{name}'. Available: {sorted(tool_names)}"}
                else:
                    try:
                        args = json.loads(raw) if isinstance(raw, str) else dict(raw)
                    except json.JSONDecodeError as exc:
                        args, out = None, {"error": f"Arguments are not valid JSON: {exc}"}
                    if args is not None:
                        signature = f"{name}:{json.dumps(args, sort_keys=True)}"
                        if signature in failed_calls:
                            out = {"error": "This exact call already failed. Change the arguments "
                                            "or explain the problem to the user."}
                        else:
                            rec = await self.call_tool(state, name, args)
                            out = rec.result if rec.ok else {"error": rec.result}
                            if not rec.ok:
                                failed_calls.add(signature)
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": json.dumps(out, ensure_ascii=False)
                                 if not isinstance(out, str) else out})

        # Adım sınırı aşıldı: araçsız son bir özet iste
        state.status = "max_steps"
        messages.append({"role": "user", "content":
                         "Step limit reached. Without calling tools, summarize what was achieved "
                         "and what is missing, in the user's language."})
        try:
            resp = await self._create(
                model=self.cfg.model, messages=messages, temperature=self.cfg.temperature,
                extra_body=extra)
            state.final_answer = _THINK_RE.sub("", resp.choices[0].message.content or "").strip()
        except (APIError, QuotaExhausted) as exc:
            state.final_answer = f"Adım sınırına ulaşıldı; özet alınamadı ({exc})."
        self.reporter.final(state)
        return state

    @staticmethod
    def _completion_problem(state: AgentState, answer: str, tool_names: set[str]) -> str | None:
        """'Task Completed?' kontrolü: nihai yanıt gerçekte yapılanlarla tutarlı mı?"""
        unverified = state.unverified_revision()
        if unverified is not None:
            return (f"[completion check] Version {unverified} was submitted but never measured. "
                    "Measure it with the relevant tool before giving the final answer; do not "
                    "report scores you have not measured.")
        if state.target_met is False and state.revisions_left and _asks_for_level(state.request):
            return (f"[completion check] The readability target is not met yet and you still have "
                    f"{state.revisions_left} revision(s) left. Simplify more aggressively (split "
                    "every long sentence, use shorter common words) and measure again. Stop only "
                    "if further simplification would change the meaning, and say so.")
        called = set(state.invoked_tools)
        claimed = sorted(t for t in tool_names if t in answer and t not in called)
        if claimed:
            return (f"[completion check] Your answer mentions {claimed}, but these tools were "
                    "NEVER called in this task. Either call them now if they are needed, or "
                    "remove the claim. Report only results that tools actually returned.")
        return None

    async def _create(self, **kwargs):
        """LLM çağrısı; hız sınırı (HTTP 429, ör. Gemini ücretsiz katman 5 istek/dk) gelirse
        sağlayıcının söylediği kadar bekleyip yeniden dener. Sağlayıcı tarafındaki geçici
        hatalarda (HTTP 5xx, ör. 503 "high demand") artan aralıklarla yeniden dener."""
        server_errors = 0
        attempt = 0
        while True:
            try:
                return await self.llm.chat.completions.create(**kwargs)
            except InternalServerError as exc:
                if server_errors == len(SERVER_ERROR_DELAYS):
                    raise
                delay = SERVER_ERROR_DELAYS[server_errors]
                server_errors += 1
                notify = getattr(self.reporter, "server_busy", None)
                if notify:
                    notify(exc.status_code, delay, server_errors, len(SERVER_ERROR_DELAYS))
                await asyncio.sleep(delay)
            except RateLimitError as exc:
                if attempt == RATE_LIMIT_RETRIES:
                    raise
                attempt += 1
                delay = _retry_delay(exc)
                if delay > MAX_RATE_LIMIT_WAIT:
                    raise QuotaExhausted(
                        f"LLM sağlayıcısının kotası doldu (~{delay / 3600:.1f} saat sonra açılır). "
                        "Başka bir model (LLM_MODEL) ya da yerel Ollama ile deneyin.") from exc
                notify = getattr(self.reporter, "rate_limited", None)
                if notify:
                    notify(delay)
                await asyncio.sleep(delay)

    def _fail(self, state: AgentState, message: str) -> AgentState:
        state.status, state.final_answer = "llm_error", message
        self.reporter.final(state)
        return state

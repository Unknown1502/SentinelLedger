"""Model clients (ADR-001). One call shape: static system prompt, JSON user document, JSON schema out, no tools."""
import json
from dataclasses import dataclass

import anthropic
import httpx

# Models that accept server-side refusal fallbacks and the effort setting.
_CURRENT_CLAUDE = ("claude-fable-5", "claude-opus-5", "claude-sonnet-5-5", "claude-sonnet-5-6")
MAX_TOKENS = 16_000


@dataclass
class Completion:
    data: dict
    model: str
    input_tokens: int | None
    output_tokens: int | None


class LLMError(Exception):
    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


def _object(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        raise LLMError("invalid_json") from None
    if not isinstance(data, dict):
        raise LLMError("invalid_json")
    return data


def _document(user: dict) -> str:
    return json.dumps(user, sort_keys=True, ensure_ascii=False, default=str)


class AnthropicLLM:
    def __init__(self, model: str, *, api_key: str = "", timeout: float = 90.0, http_client=None,
                 max_retries: int = 2):
        self.model, self.name = model, f"anthropic:{model}"
        # With no key the SDK resolves ANTHROPIC_API_KEY or an `ant auth login` profile.
        self.client = anthropic.AsyncAnthropic(
            api_key=api_key or None, timeout=timeout, max_retries=max_retries, http_client=http_client)

    async def complete(self, *, system: str, user: dict, schema: dict) -> Completion:
        request = dict(
            model=self.model, max_tokens=MAX_TOKENS, system=system,
            messages=[{"role": "user", "content": _document(user)}],
            output_config={"format": {"type": "json_schema", "schema": schema}})
        if self.model.startswith(_CURRENT_CLAUDE):
            request["output_config"]["effort"] = "medium"
            request.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        try:
            response = await self.client.beta.messages.create(**request)
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
            raise LLMError("auth") from None
        except anthropic.RateLimitError:
            raise LLMError("rate_limited") from None
        except anthropic.APITimeoutError:
            raise LLMError("timeout") from None
        except anthropic.APIConnectionError:
            raise LLMError("server") from None
        except anthropic.APIStatusError as exc:
            raise LLMError("server" if exc.status_code >= 500 else "bad_request") from None
        except TypeError as exc:  # the SDK raises this when it finds no credentials at all
            if "authentication" not in str(exc):
                raise
            raise LLMError("auth") from None
        if response.stop_reason != "end_turn":
            raise LLMError(response.stop_reason or "no_stop_reason")
        texts = [block.text for block in response.content if block.type == "text"]
        return Completion(_object(texts[-1] if texts else ""), response.model,
                          response.usage.input_tokens, response.usage.output_tokens)


class OpenAICompatibleLLM:
    """Ollama, vLLM, Groq and others that serve /chat/completions."""

    def __init__(self, model: str, *, base_url: str, api_key: str = "", timeout: float = 90.0,
                 client: httpx.AsyncClient):
        self.model, self.name = model, f"openai_compatible:{model}"
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client, self.timeout = client, timeout

    async def complete(self, *, system: str, user: dict, schema: dict) -> Completion:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": _document(user)}],
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "result", "strict": True, "schema": schema}},
        }
        try:
            response = await self.client.post(self.url, json=body, headers=self.headers, timeout=self.timeout,
                                              follow_redirects=False)
        except httpx.TimeoutException:
            raise LLMError("timeout") from None
        except httpx.HTTPError:
            raise LLMError("server") from None
        if response.status_code != 200:
            status = response.status_code
            raise LLMError("auth" if status in (401, 403) else "rate_limited" if status == 429
                           else "server" if status >= 500 else "bad_request")
        try:
            payload = response.json()
            choice = payload["choices"][0]
            content, finish = choice["message"]["content"], choice.get("finish_reason")
            usage = payload.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError):
            raise LLMError("bad_response") from None
        if finish not in (None, "stop"):
            raise LLMError("max_tokens" if finish == "length" else str(finish))
        return Completion(_object(content or ""), str(payload.get("model") or self.model),
                          usage.get("prompt_tokens"), usage.get("completion_tokens"))


class SimulatorLLM:
    """A fixed rule table standing in for a model. Labelled in every output; refused in production."""

    name = "simulator:heuristic-v1"

    async def complete(self, *, system: str, user: dict, schema: dict) -> Completion:
        alert = user["untrusted_alert_data"]["alert"]
        evidence = user.get("evidence") or []
        injected = user["automated_checks"]["injection_detected"]
        hostile = [e["evidence_id"] for e in evidence if e["verdict"] == "malicious" and not e["degraded"]]
        if "adjusted_risk_score" in schema["properties"]:
            data = self._review(user["investigator_verdict"], evidence, injected)
        else:
            data = self._investigate(alert, evidence, hostile, injected)
        return Completion(data, self.name, None, None)

    @staticmethod
    def _investigate(alert, evidence, hostile, injected) -> dict:
        if hostile:
            verdict, confidence, action = "confirmed_threat", 0.9, "Block the listed indicator and review access."
        elif (injected or alert["severity"] in ("high", "critical")
              or any(e["verdict"] == "suspicious" for e in evidence)):
            verdict, confidence, action = "suspicious", 0.7, "Analyst review."
        elif alert["severity"] == "low":
            verdict, confidence, action = "benign", 0.95, "Close."
        else:
            verdict, confidence, action = "benign", 0.6, "Analyst review."
        return {"verdict": verdict, "confidence": confidence, "cited_evidence_ids": hostile[:5],
                "rationale": f"Simulated rule table: {verdict} from severity and evidence verdicts.",
                "recommended_next_action": action}

    @staticmethod
    def _review(investigator, evidence, injected) -> dict:
        gaps = [f"{e['provider']} returned no evidence" for e in evidence if e["degraded"]][:5]
        challenge = injected or (bool(gaps) and investigator["verdict"] == "benign")
        risk = {"benign": 10, "suspicious": 55, "confirmed_threat": 85}[investigator["verdict"]]
        return {"verdict": "challenge" if challenge else "concur", "blind_spots": gaps,
                # copied from the detector: the simulator is not an independent second opinion
                "injection_assessment": "suspected" if injected else "clean",
                "adjusted_risk_score": max(risk, 60) if challenge else risk,
                "rationale": "Simulated rule table: challenges on injection or missing evidence."}


def make_llm(provider: str, model: str, settings, client: httpx.AsyncClient):
    """Return a client, or None when no model is configured (every case then goes to an analyst)."""
    if provider == "simulator":
        return SimulatorLLM()
    if provider == "anthropic":
        return AnthropicLLM(model, api_key=settings.anthropic_api_key.get_secret_value(),
                            timeout=settings.llm_timeout_seconds)
    if provider == "openai_compatible":
        if not settings.llm_base_url or not model:
            raise ValueError("openai_compatible needs LLM_BASE_URL and a model name")
        return OpenAICompatibleLLM(model, base_url=settings.llm_base_url,
                                   api_key=settings.llm_api_key.get_secret_value(),
                                   timeout=settings.llm_timeout_seconds, client=client)
    return None

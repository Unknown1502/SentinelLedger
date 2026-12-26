"""Model clients. The network is faked with httpx.MockTransport; the SDKs themselves are real."""
import json

import httpx
import httpx2  # the Anthropic SDK's transport library
import pytest

from app.services.llm import AnthropicLLM, LLMError, OpenAICompatibleLLM

SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
          "additionalProperties": False}


def anthropic_reply(text='{"ok": true}', stop_reason="end_turn"):
    return httpx2.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [{"type": "text", "text": text}], "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30},
    })


class Capture:
    def __init__(self, response):
        self.response, self.requests = response, []

    def __call__(self, request):
        self.requests.append(request)
        return self.response


def anthropic_llm(capture, model="claude-opus-5-6"):
    return AnthropicLLM(model, api_key="test-key-not-real", timeout=5,
                        http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(capture)), max_retries=0)


async def test_anthropic_requests_structured_output_with_fallbacks_and_no_tools():
    capture = Capture(anthropic_reply())
    done = await anthropic_llm(capture).complete(system="static", user={"a": 1}, schema=SCHEMA)
    body = json.loads(capture.requests[0].content)
    assert body["model"] == "claude-opus-5-6" and body["system"] == "static"
    assert body["output_config"]["format"] == {"type": "json_schema", "schema": SCHEMA}
    assert body["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in capture.requests[0].headers["anthropic-beta"]
    assert "tools" not in body and "thinking" not in body and "temperature" not in body
    assert json.loads(body["messages"][0]["content"]) == {"a": 1}
    assert done.data == {"ok": True} and done.input_tokens == 120 and done.output_tokens == 30


@pytest.mark.parametrize("reply, kind", [
    (anthropic_reply(stop_reason="refusal"), "refusal"),
    (anthropic_reply(stop_reason="max_tokens"), "max_tokens"),
    (anthropic_reply(stop_reason="schema_enforcement_failed"), "schema_enforcement_failed"),
    (anthropic_reply(text="not json"), "invalid_json"),
    (anthropic_reply(text="[1]"), "invalid_json"),
    (httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "x"}}), "auth"),
    (httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "x"}}), "server"),
])
async def test_anthropic_unusable_replies_raise_a_typed_error(reply, kind):
    with pytest.raises(LLMError) as err:
        await anthropic_llm(Capture(reply)).complete(system="s", user={}, schema=SCHEMA)
    assert err.value.kind == kind


def openai_llm(capture):
    return OpenAICompatibleLLM("local-model", base_url="http://model.local/v1", api_key="", timeout=5,
                               client=httpx.AsyncClient(transport=httpx.MockTransport(capture)))


def openai_reply(content='{"ok": true}', finish="stop"):
    return httpx.Response(200, json={"model": "local-model",
                                     "choices": [{"message": {"content": content}, "finish_reason": finish}],
                                     "usage": {"prompt_tokens": 50, "completion_tokens": 9}})


async def test_openai_compatible_sends_schema_and_reads_usage():
    capture = Capture(openai_reply())
    done = await openai_llm(capture).complete(system="static", user={"a": 1}, schema=SCHEMA)
    request = capture.requests[0]
    body = json.loads(request.content)
    assert str(request.url) == "http://model.local/v1/chat/completions" and "authorization" not in request.headers
    assert body["response_format"]["json_schema"]["schema"] == SCHEMA and "tools" not in body
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert done.data == {"ok": True} and done.input_tokens == 50 and done.output_tokens == 9


@pytest.mark.parametrize("reply, kind", [
    (openai_reply(finish="length"), "max_tokens"),
    (openai_reply(content="sorry"), "invalid_json"),
    (httpx.Response(500, json={}), "server"),
    (httpx.Response(401, json={}), "auth"),
])
async def test_openai_compatible_errors(reply, kind):
    with pytest.raises(LLMError) as err:
        await openai_llm(Capture(reply)).complete(system="s", user={}, schema=SCHEMA)
    assert err.value.kind == kind

"""Local Ollama API adapter using the Python standard library."""

import json
import socket
import urllib.error
import urllib.request


class OllamaError(RuntimeError):
    """Base exception for local inference API errors."""


class OllamaConnectionError(OllamaError):
    pass


class OllamaTimeoutError(OllamaError):
    pass


class OllamaHTTPError(OllamaError):
    pass


class OllamaProtocolError(OllamaError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class OllamaClient:

    BASE_URL = "http://127.0.0.1:11434"
    MAX_RESPONSE_BYTES = 16 * 1024 * 1024

    def __init__(self, timeout=120.0):
        if timeout <= 0:
            raise ValueError("Timeout must be positive")

        self.timeout = timeout

        # Never send local inference requests through a system proxy.
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            NoRedirect(),
        )

    def _request(self, path, payload=None):
        body = None

        if payload is not None:
            body = json.dumps(
                payload, allow_nan=False
            ).encode("utf-8")

        request = urllib.request.Request(
            self.BASE_URL + path,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST" if body is not None else "GET",
        )

        try:
            with self.opener.open(
                request, timeout=self.timeout
            ) as response:
                raw = response.read(self.MAX_RESPONSE_BYTES + 1)

        except urllib.error.HTTPError as exc:
            exc.close()
            raise OllamaHTTPError(
                f"HTTP status {exc.code}"
            ) from exc

        except (TimeoutError, socket.timeout) as exc:
            raise OllamaTimeoutError(
                "Ollama request timed out"
            ) from exc

        except urllib.error.URLError as exc:
            if isinstance(
                exc.reason, (TimeoutError, socket.timeout)
            ):
                raise OllamaTimeoutError(
                    "Ollama request timed out"
                ) from exc

            raise OllamaConnectionError(
                "Local Ollama API unavailable"
            ) from exc

        except OSError as exc:
            raise OllamaConnectionError(
                "Local Ollama communication failed"
            ) from exc

        if len(raw) > self.MAX_RESPONSE_BYTES:
            raise OllamaProtocolError("Response exceeds size limit")

        try:
            result = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise OllamaProtocolError(
                "Invalid JSON response"
            ) from exc

        if not isinstance(result, dict):
            raise OllamaProtocolError("Expected a JSON object")

        if result.get("error"):
            raise OllamaProtocolError("Ollama reported an API error")

        return result

    def version(self):
        result = self._request("/api/version")
        version = result.get("version")

        if not isinstance(version, str) or not version:
            raise OllamaProtocolError("Missing runtime version")

        return version

    def list_models(self):
        result = self._request("/api/tags")
        models = result.get("models")

        if not isinstance(models, list):
            raise OllamaProtocolError("Missing model list")

        if any(not isinstance(model, dict) for model in models):
            raise OllamaProtocolError("Invalid model record")

        return models

    def generate(self, model, prompt, num_predict=64):
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Model name is required")

        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt is required")

        if type(num_predict) is not int or not 1 <= num_predict <= 256:
            raise ValueError("num_predict must be between 1 and 256")

        result = self._request("/api/generate", {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "think": False,
            "keep_alive": "30m",
            "options": {
                "num_ctx": 2048,
                "num_predict": num_predict,
                "temperature": 0,
                "seed": 42,
            },
        })

        if result.get("done") is not True:
            raise OllamaProtocolError("Generation did not complete")

        if not isinstance(result.get("response"), str):
            raise OllamaProtocolError("Missing generated response")

        return result

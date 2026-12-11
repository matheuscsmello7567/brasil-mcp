"""Domain errors with a stable code and a fixed pt-BR message.

Messages never contain the value the caller sent nor anything the upstream
said: the text goes straight to a language model and may end up in logs.
"""

from __future__ import annotations


class BrasilMcpError(Exception):
    """Base of every error a tool turns into a readable failure for the model."""

    code = "error"
    message = "Falha na consulta."

    def __init__(self) -> None:
        super().__init__(self.message)


class InvalidInputError(BrasilMcpError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__()


class NotFoundError(BrasilMcpError):
    code = "not_found"
    message = "Registro não encontrado na BrasilAPI."


class UpstreamRejectedError(BrasilMcpError):
    code = "upstream_rejected"
    message = "A BrasilAPI recusou o valor informado."


class UpstreamRateLimitedError(BrasilMcpError):
    code = "upstream_rate_limited"
    message = "A BrasilAPI limitou as consultas. Tente novamente em alguns minutos."


class UpstreamUnavailableError(BrasilMcpError):
    code = "upstream_unavailable"
    message = "A BrasilAPI está indisponível no momento."


class UpstreamTimeoutError(BrasilMcpError):
    code = "upstream_timeout"
    message = "A BrasilAPI demorou demais para responder."


class UpstreamBadPayloadError(BrasilMcpError):
    code = "upstream_bad_payload"
    message = "A BrasilAPI respondeu em um formato inesperado."

"""Uvicorn factory for run_person_b: the app under test, whose health check names the round that started it.

Any other service on the port answers the health check without this round's token, so the runner can tell that the
answer is not from the server it started. Only /api/health responses change."""

from importlib import import_module
import os

HEADER = b"x-joinpal-b-instance"


def make_app():
    module, name = os.environ["JOINPAL_B_TARGET"].split(":")
    app = getattr(import_module(module), name)()
    token = os.environ["JOINPAL_B_INSTANCE"].encode("ascii")

    async def tagged(scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/api/health":
            return await app(scope, receive, send)

        async def send_tagged(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), (HEADER, token)]}
            await send(message)

        return await app(scope, receive, send_tagged)

    return tagged

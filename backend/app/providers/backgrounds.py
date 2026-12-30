"""Paints AI backgrounds with FLUX on Cloudflare Workers AI. Only the network call; the rules are in the domain."""

import base64
from http import HTTPStatus

import httpx

from app.core.config import Settings
from app.domain.ai_background import AiBackgroundError


def available(settings: Settings) -> bool:
    """True when a Cloudflare account id and API token are configured."""
    return bool(settings.ai.cloudflare_account_id and settings.ai.cloudflare_api_token)


def generate(settings: Settings, prompt: str) -> bytes:
    """Ask Cloudflare for one picture and return its bytes.

    Raises:
        AiBackgroundError: There is no picture; the message can be shown to the person.
    """
    ai = settings.ai
    try:
        response = httpx.post(
            f"https://api.cloudflare.com/client/v4/accounts/{ai.cloudflare_account_id}/ai/run/{ai.cloudflare_image_model}",
            headers={"Authorization": f"Bearer {ai.cloudflare_api_token}"},
            json={"prompt": prompt, "steps": 6},
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise AiBackgroundError("The AI picture service did not answer. Please try again.") from exc
    _raise_for_status(response)
    try:
        body = response.json()
        return base64.b64decode((body.get("result") or {}).get("image") or body.get("image"))
    except (ValueError, TypeError, AttributeError) as exc:
        raise AiBackgroundError("The AI picture service sent something unexpected. Please try again.") from exc


def _raise_for_status(response: httpx.Response) -> None:
    status = response.status_code
    if status < HTTPStatus.BAD_REQUEST:
        return
    if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        raise AiBackgroundError("The AI picture service refused the key. The site owner needs to check it.")
    if status == HTTPStatus.TOO_MANY_REQUESTS or "limit" in response.text.lower():
        raise AiBackgroundError("The free AI allowance for today is used up. Please try again tomorrow.")
    raise AiBackgroundError(f"The AI picture service could not make it (error {status}).")

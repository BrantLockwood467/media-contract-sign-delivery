"""Server-side signing and creator delivery for a media contract."""

import base64
import os
import time
from dataclasses import dataclass
from typing import Any, Callable


class InfraiError(RuntimeError):
    def __init__(self, error: dict[str, Any], status: int):
        super().__init__(str(error))
        self.error = error
        self.status = status


@dataclass(frozen=True)
class Contract:
    asset_key: str
    pdf_base64: str
    cert_pem: str
    key_pem: str
    creator: str


class InfraiClient:
    """Small JSON client; transport is injectable so the workflow is testable."""

    def __init__(self, base_url: str, api_key: str, request: Callable[..., Any]):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.request = request

    def _json(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(4):
            response = self.request(
                method=method,
                url=self.base_url + path,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=body,
            )
            envelope = response.json()
            if not envelope.get("ok"):
                raise InfraiError(envelope.get("error", {}), response.status_code)
            if response.status_code == 429:
                delay = response.headers.get("Retry-After")
                time.sleep(float(delay) if delay else 2**attempt)
                continue
            if response.status_code >= 500:
                raise RuntimeError(f"Infrai transport status {response.status_code}")
            return envelope["data"]
        raise RuntimeError("retry budget exhausted")

    def create_bucket(self, name: str) -> dict[str, Any]:
        return self._json("POST", "/v1/storage/bucket/create", {"name": name})

    def sign_pdf(self, contract: Contract) -> dict[str, Any]:
        # infrai.pdf.sign
        return self._json(
            "POST",
            "/v1/pdf/sign",
            {"pdf": contract.pdf_base64, "cert_pem": contract.cert_pem, "key_pem": contract.key_pem, "reason": "Media contract", "location": "Server"},
        )

    def presign(self, bucket: str, key: str, operation: str) -> dict[str, Any]:
        # infrai.storage.object.presign
        return self._json(
            "POST",
            f"/v1/storage/object/presign/{bucket}/{key}",
            {"op": operation, "expires_seconds": 3600, "response_disposition": "attachment"},
        )


def deliver_signed_contract(client: InfraiClient, contract: Contract, bucket: str = "media-contracts") -> str:
    """Sign once, store the result under the same key, then return its expiring link."""
    client.create_bucket(bucket)
    signed = client.sign_pdf(contract)
    signed_bytes = base64.b64decode(signed["data_base64"])
    put = client.presign(bucket, contract.asset_key, "put")
    client.request(method="PUT", url=put["url"], headers={}, data=signed_bytes)
    get = client.presign(bucket, contract.asset_key, "get")
    return get["url"]


def build_client(request: Callable[..., Any]) -> InfraiClient:
    api_key = os.environ["INFRAI_API_KEY"]
    return InfraiClient("https://api.infrai.cc", api_key, request)


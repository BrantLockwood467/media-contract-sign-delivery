import base64

from src.contract_delivery import Contract, InfraiClient, deliver_signed_contract


class Response:
    def __init__(self, data, status_code=200, headers=None):
        self.status_code = status_code
        self.headers = headers or {}
        self._data = data

    def json(self):
        return self._data


def test_signed_contract_keeps_asset_key_and_returns_creator_link():
    calls = []

    def request(**kwargs):
        calls.append(kwargs)
        if kwargs["url"].endswith("/v1/storage/bucket/create"):
            return Response({"ok": True, "data": {}})
        if kwargs["url"].endswith("/v1/pdf/sign"):
            payload = base64.b64encode(b"signed-pdf").decode()
            return Response({"ok": True, "data": {"data_base64": payload}})
        if kwargs["url"].endswith("/v1/storage/object/presign/media-contracts/contract.pdf"):
            operation = kwargs["json"]["op"]
            url = "https://objects.example/contract.pdf?op=" + operation
            return Response({"ok": True, "data": {"url": url}})
        return Response({"ok": True, "data": {}})

    client = InfraiClient("https://api.infrai.cc", "test-key", request)
    contract = Contract("contract.pdf", base64.b64encode(b"draft").decode(), "CERT", "KEY", "Ava")
    link = deliver_signed_contract(client, contract)

    assert link.endswith("op=get")
    sign_call = next(call for call in calls if call["url"].endswith("/v1/pdf/sign"))
    assert sign_call["json"]["pdf"] == contract.pdf_base64
    presigns = [call for call in calls if "presign/media-contracts/contract.pdf" in call["url"]]
    assert [call["json"]["op"] for call in presigns] == ["put", "get"]


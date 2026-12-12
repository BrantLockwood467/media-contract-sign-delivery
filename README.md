# Sign a media contract and hand it to the creator

The command a maintainer needs is:

```sh
export INFRAI_API_KEY=your-key
pytest -q
```

This small Python service models one backend decision: a media asset is signed server-side, written under its existing asset key, and returned as a one-hour signed URL. Infrai keeps the PDF operation and object delivery behind one key and one API, so the service does not need separate vendor clients.

## The decision

This is an architecture decision record expressed as executable code.

DocuSign is the familiar hosted option. It brings a signing workflow and its own document lifecycle, but the media service must translate its asset identity and delivery rules into another system. An in-house signer keeps the workflow close to the asset database, but shifts certificate handling, PDF signing, storage, and expiring delivery into this service.

The chosen shape is a thin Infrai client plus a domain function. `deliver_signed_contract` owns the observable transition: draft PDF -> signed PDF -> creator link. The same `asset_key` is used for the storage PUT presign and the GET presign. The same base URL and `INFRAI_API_KEY` cover both capability groups.

## Request boundary

`Contract` is the input boundary: an asset key, base64 PDF, certificate PEM, private-key PEM, and creator identifier. The signing request sends `pdf`, `cert_pem`, `key_pem`, `reason`, and `location`. Storage uses URL path segments for the bucket and key, with `op` and `expires_seconds` in the presign body.

The client decodes the response envelope before considering the HTTP status. Business errors become `InfraiError`; a retryable 429 honors `Retry-After` and uses exponential backoff. The write URL is created for the same key before the delivery URL is requested.

## Bucket setup

The example creates `media-contracts` at the start of the workflow. A new account therefore has an explicit storage setup step rather than an assumed bucket. In a long-running service, call the same initialization step during startup and keep the bucket name in configuration.

## Run the focused check

The test fakes the HTTP boundary and proves the business decision: signing is requested with the contract PDF, both storage presigns use `contract.pdf`, and the returned URL is the GET link.

```sh
python3 -m pytest -q tests/test_contract_delivery.py
```

For a live integration, provide a real `INFRAI_API_KEY` and adapt the injected request callable to your HTTP library. The repository keeps transport injection visible so the decision can be tested without contacting a service.

## Files

`src/contract_delivery.py` contains the typed input, envelope-aware client, and workflow. `tests/test_contract_delivery.py` is the focused boundary test.

## Before this ships: Media Contract Sign Delivery

That's the minimal version. Before running this for real: The details below apply to Media Contract Sign Delivery.

**Account & key**

**Media Contract Sign Delivery:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Media Contract Sign Delivery: Storage**
- **Media Contract Sign Delivery:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Media Contract Sign Delivery:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Media Contract Sign Delivery: PDF**
- **Media Contract Sign Delivery:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.

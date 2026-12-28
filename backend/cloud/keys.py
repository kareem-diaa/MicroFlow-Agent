"""Where the master key comes from.

  local   MICROFLOW_MASTER_KEY, or a development key file
  Huawei  MICROFLOW_MASTER_KEY_CIPHERTEXT holds the key encrypted by DEW (KMS). It is decrypted once, at start-up,
          so field encryption costs one KMS call per process and not one per field.

The Huawei path needs `pip install huaweicloudsdkkms` and has not been run against a live account yet.
"""
from __future__ import annotations

import base64
import os


def decrypt_with_huawei_kms(ciphertext: str, region: str) -> bytes:
    from huaweicloudsdkcore.auth.credentials import BasicCredentials
    from huaweicloudsdkkms.v2 import (
        DecryptDataRequest,
        DecryptDataRequestBody,
        KmsClient,
    )
    from huaweicloudsdkkms.v2.region.kms_region import KmsRegion

    credentials = BasicCredentials(os.environ["HUAWEICLOUD_SDK_AK"], os.environ["HUAWEICLOUD_SDK_SK"])
    client = KmsClient.new_builder().with_credentials(credentials).with_region(KmsRegion.value_of(region)).build()
    response = client.decrypt_data(DecryptDataRequest(body=DecryptDataRequestBody(cipher_text=ciphertext)))
    return base64.b64decode(response.plain_text)


def cloud_master_key(decrypt=decrypt_with_huawei_kms) -> bytes | None:
    """The 32-byte master key from DEW, or None when the KMS path is not configured."""
    ciphertext = os.getenv("MICROFLOW_MASTER_KEY_CIPHERTEXT", "").strip()
    if not ciphertext:
        return None
    key = decrypt(ciphertext, os.getenv("HUAWEICLOUD_REGION", "af-north-1"))
    if len(key) != 32:
        raise RuntimeError("The key returned by KMS must be 32 bytes")
    return key

"""KMS keys and the cryptographic operations performed with them."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from ..redaction import redact
from ..registry import ToolRegistry

BASE = "/api/v1/kms/keys"

# Decrypt returns the recovered data under this key; nothing else here carries plaintext.
PLAINTEXT_KEYS = frozenset({"plaintext"})

KeyUsage = Literal["encrypt-decrypt", "sign-verify", "generate-verify-mac"]
Algorithm = Literal[
    "aes-256-gcm",
    "aes-128-gcm",
    "RSA_4096",
    "ECC_NIST_P256",
    "ECC_NIST_P384",
    "ECC_NIST_P521",
    "ED25519",
    "ML_DSA_44",
    "ML_DSA_65",
    "ML_DSA_87",
    "HMAC_SHA_1",
    "HMAC_SHA_224",
    "HMAC_SHA_256",
    "HMAC_SHA_384",
    "HMAC_SHA_512",
]
SigningAlgorithm = Literal[
    "RSASSA_PSS_SHA_512",
    "RSASSA_PSS_SHA_384",
    "RSASSA_PSS_SHA_256",
    "RSASSA_PKCS1_V1_5_SHA_512",
    "RSASSA_PKCS1_V1_5_SHA_384",
    "RSASSA_PKCS1_V1_5_SHA_256",
    "ECDSA_SHA_512",
    "ECDSA_SHA_384",
    "ECDSA_SHA_256",
    "ED25519",
    "ML_DSA_44",
    "ML_DSA_65",
    "ML_DSA_87",
]

SIGNING_ALGORITHM_FIELD = Field(description="Must be one the key supports; see list-kms-signing-algorithms.")
IS_DIGEST_FIELD = Field(
    description="True when data is already a digest; the digest algorithm must match signingAlgorithm."
)


def register(registry: ToolRegistry) -> None:
    client = registry.client
    should_redact = registry.config.redact_secret_values

    @registry.tool(
        name="list-kms-keys",
        toolset="kms",
        min_mode="read-only",
        endpoints=(("GET", BASE),),
    )
    async def list_kms_keys(
        projectId: str,
        search: Annotated[str | None, Field(description="Filter key names by this text.")] = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 100,
        offset: int = 0,
    ) -> dict[str, Any]:
        """List the KMS keys in a project, with their usage, algorithm and version."""
        return await client.request(
            "GET",
            BASE,
            params={"projectId": projectId, "search": search, "limit": limit, "offset": offset},
        )

    @registry.tool(
        name="get-kms-key",
        toolset="kms",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{keyId}}"),),
    )
    async def get_kms_key(keyId: str) -> dict[str, Any]:
        """Get one KMS key's metadata by id. Key material is never returned."""
        return await client.request("GET", f"{BASE}/{keyId}")

    @registry.tool(
        name="get-kms-key-by-name",
        toolset="kms",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/key-name/{{keyName}}"),),
    )
    async def get_kms_key_by_name(projectId: str, keyName: str) -> dict[str, Any]:
        """Get one KMS key's metadata by its name within a project."""
        return await client.request("GET", f"{BASE}/key-name/{keyName}", params={"projectId": projectId})

    @registry.tool(
        name="create-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", BASE),),
    )
    async def create_kms_key(
        projectId: str,
        name: Annotated[str, Field(description="Slug-friendly, at most 32 characters.")],
        description: str | None = None,
        keyUsage: Annotated[KeyUsage | None, Field(description="Defaults to encrypt-decrypt server-side.")] = None,
        algorithm: Annotated[
            Algorithm | None,
            Field(
                description=(
                    "Must suit keyUsage: aes-* for encrypt-decrypt, HMAC_* for generate-verify-mac, "
                    "the rest for sign-verify."
                )
            ),
        ] = None,
        isExportable: Annotated[
            bool | None,
            Field(description="False means the key material can never be exported. Cannot be changed later."),
        ] = None,
        hasDeleteProtection: Annotated[bool | None, Field(description="True blocks deletion of the key.")] = None,
    ) -> dict[str, Any]:
        """Create a KMS key in a project."""
        return await client.request(
            "POST",
            BASE,
            json={
                "projectId": projectId,
                "name": name,
                "description": description,
                "keyUsage": keyUsage,
                "algorithm": algorithm,
                "isExportable": isExportable,
                "hasDeleteProtection": hasDeleteProtection,
            },
        )

    @registry.tool(
        name="update-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("PATCH", f"{BASE}/{{keyId}}"),),
    )
    async def update_kms_key(
        keyId: str,
        name: str | None = None,
        description: str | None = None,
        isDisabled: Annotated[
            bool | None, Field(description="True disables the key for all cryptographic operations.")
        ] = None,
        hasDeleteProtection: bool | None = None,
    ) -> dict[str, Any]:
        """Update a KMS key. Only supplied fields change.

        Disabling a key breaks every caller that encrypts, decrypts, signs or
        computes MACs with it until it is re-enabled.
        """
        return await client.request(
            "PATCH",
            f"{BASE}/{keyId}",
            json={
                "name": name,
                "description": description,
                "isDisabled": isDisabled,
                "hasDeleteProtection": hasDeleteProtection,
            },
        )

    @registry.tool(
        name="delete-kms-key",
        toolset="kms",
        min_mode="admin",
        endpoints=(("DELETE", f"{BASE}/{{keyId}}"),),
    )
    async def delete_kms_key(keyId: str) -> dict[str, Any]:
        """Delete a KMS key permanently.

        This cannot be undone: data encrypted with the key becomes
        unrecoverable. A key with hasDeleteProtection must have it turned off
        with update-kms-key first.
        """
        return await client.request("DELETE", f"{BASE}/{keyId}")

    @registry.tool(
        name="rotate-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/rotate"),),
    )
    async def rotate_kms_key(keyId: str) -> dict[str, Any]:
        """Rotate a KMS key: generate new key material and increment its version.

        Previous material is kept, so existing ciphertexts still decrypt; new
        encryptions use the new material. Only encrypt-decrypt keys rotate.
        """
        return await client.request("POST", f"{BASE}/{keyId}/rotate")

    @registry.tool(
        name="encrypt-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/encrypt"),),
    )
    async def encrypt_with_kms_key(
        keyId: str,
        plaintext: Annotated[str, Field(description="The plaintext to encrypt, base64 encoded.")],
    ) -> dict[str, Any]:
        """Encrypt data with an encrypt-decrypt KMS key.

        Pass the returned ciphertext unchanged to decrypt-with-kms-key.
        """
        return await client.request("POST", f"{BASE}/{keyId}/encrypt", json={"plaintext": plaintext})

    @registry.tool(
        name="decrypt-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/decrypt"),),
    )
    async def decrypt_with_kms_key(
        keyId: str,
        ciphertext: Annotated[str, Field(description="The ciphertext to decrypt, base64 encoded.")],
    ) -> dict[str, Any]:
        """Decrypt ciphertext with the KMS key that encrypted it.

        The response carries the plaintext. It is masked when
        INFISICAL_REDACT_SECRET_VALUES is enabled.
        """
        result = await client.request("POST", f"{BASE}/{keyId}/decrypt", json={"ciphertext": ciphertext})
        return redact(result, should_redact, PLAINTEXT_KEYS)

    @registry.tool(
        name="list-kms-signing-algorithms",
        toolset="kms",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{keyId}}/signing-algorithms"),),
    )
    async def list_kms_signing_algorithms(keyId: str) -> dict[str, Any]:
        """List the signing algorithms a sign-verify KMS key supports."""
        return await client.request("GET", f"{BASE}/{keyId}/signing-algorithms")

    @registry.tool(
        name="get-kms-public-key",
        toolset="kms",
        min_mode="read-only",
        endpoints=(("GET", f"{BASE}/{{keyId}}/public-key"),),
    )
    async def get_kms_public_key(keyId: str) -> dict[str, Any]:
        """Get the public key of an asymmetric sign-verify KMS key."""
        return await client.request("GET", f"{BASE}/{keyId}/public-key")

    @registry.tool(
        name="sign-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/sign"),),
    )
    async def sign_with_kms_key(
        keyId: str,
        data: Annotated[str, Field(description="The data to sign, base64 encoded.")],
        signingAlgorithm: Annotated[SigningAlgorithm, SIGNING_ALGORITHM_FIELD],
        isDigest: Annotated[bool | None, IS_DIGEST_FIELD] = None,
    ) -> dict[str, Any]:
        """Sign data with a sign-verify KMS key."""
        return await client.request(
            "POST",
            f"{BASE}/{keyId}/sign",
            json={"data": data, "signingAlgorithm": signingAlgorithm, "isDigest": isDigest},
        )

    @registry.tool(
        name="verify-signature-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/verify"),),
    )
    async def verify_signature_with_kms_key(
        keyId: str,
        data: Annotated[
            str,
            Field(
                description=(
                    "The signed data, base64 encoded. For data larger than 1MB pass its digest "
                    "instead and set isDigest."
                )
            ),
        ],
        signature: Annotated[str, Field(description="The signature to verify, base64 encoded.")],
        signingAlgorithm: Annotated[SigningAlgorithm, SIGNING_ALGORITHM_FIELD],
        isDigest: Annotated[bool | None, IS_DIGEST_FIELD] = None,
    ) -> dict[str, Any]:
        """Verify a signature against data with a sign-verify KMS key."""
        return await client.request(
            "POST",
            f"{BASE}/{keyId}/verify",
            json={
                "data": data,
                "signature": signature,
                "signingAlgorithm": signingAlgorithm,
                "isDigest": isDigest,
            },
        )

    @registry.tool(
        name="generate-mac-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/generate-mac"),),
    )
    async def generate_mac_with_kms_key(
        keyId: str,
        data: Annotated[str, Field(description="The data to MAC, base64 encoded.")],
    ) -> dict[str, Any]:
        """Generate an HMAC for data with a generate-verify-mac KMS key."""
        return await client.request("POST", f"{BASE}/{keyId}/generate-mac", json={"data": data})

    @registry.tool(
        name="verify-mac-with-kms-key",
        toolset="kms",
        min_mode="write",
        endpoints=(("POST", f"{BASE}/{{keyId}}/verify-mac"),),
    )
    async def verify_mac_with_kms_key(
        keyId: str,
        data: Annotated[str, Field(description="The data the MAC was generated for, base64 encoded.")],
        mac: Annotated[str, Field(description="The MAC to verify, base64 encoded.")],
    ) -> dict[str, Any]:
        """Verify an HMAC for data with a generate-verify-mac KMS key."""
        return await client.request("POST", f"{BASE}/{keyId}/verify-mac", json={"data": data, "mac": mac})

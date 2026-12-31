import io
import json
import tarfile
from base64 import b64encode
from collections.abc import Callable
from hashlib import sha256
from operator import attrgetter
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
import requests
from click.testing import CliRunner
from pytest_subprocess import FakeProcess

from dangerzone import container_utils
from dangerzone.updater import cli as updater_cli
from dangerzone.updater import cosign, errors, registry, signatures
from dangerzone.updater.cosign import _COSIGN_BINARY
from dangerzone.updater.signatures import (
    Signature,
    get_blob_from_archive,
    get_log_index_from_signatures,
    get_remote_digest_and_logindex,
    get_remote_signatures,
    load_and_verify_signatures,
    load_unambiguous_json,
    store_signatures,
    upgrade_container_image,
    verify_signature,
    verify_signatures,
)

ASSETS_PATH = Path(__file__).parent / "assets"
TEST_PUBKEY_PATH = ASSETS_PATH / "test.pub.key"
INVALID_SIGNATURES_PATH = ASSETS_PATH / "signatures" / "invalid"
VALID_SIGNATURES_PATH = ASSETS_PATH / "signatures" / "valid"
TAMPERED_SIGNATURES_PATH = ASSETS_PATH / "signatures" / "tampered"

RANDOM_DIGEST = "aacc9b586648bbe3040f2822153b1d5ead2779af45ff750fd6f04daf4a9f64b4"


@pytest.fixture
def valid_signature() -> dict[str, Any]:
    # Use next() as we don't really care which signature we get.
    signature_file_path = next(VALID_SIGNATURES_PATH.glob("**/*.json"))
    with open(signature_file_path, "r") as signature_file:
        signatures = json.load(signature_file)
        return signatures.pop()


@pytest.fixture
def tampered_signature() -> dict[str, Any]:
    signature_file_path = next(TAMPERED_SIGNATURES_PATH.glob("**/*.json"))
    with open(signature_file_path, "r") as signature_file:
        signatures = json.load(signature_file)
        return signatures.pop()


@pytest.fixture
def signature_other_digest(valid_signature: dict[str, Any]) -> dict[str, Any]:
    signature = valid_signature.copy()
    signature["Bundle"]["Payload"]["digest"] = "sha256:123456"
    return signature


def for_each_signature(path: Path):  # type: ignore
    """
    Decorator that patches the signature path
    and parametrize pytest to run for each of the files within the given path
    """

    def wrapped(func: Callable):  # type: ignore
        patched_func = patch("dangerzone.updater.signatures.SIGNATURES_PATH", path)(
            func
        )
        files = list(path.glob("**/*.json"))
        return pytest.mark.parametrize(
            "file", files, ids=map(attrgetter("name"), files)
        )(patched_func)

    return wrapped


@for_each_signature(VALID_SIGNATURES_PATH)
def test_load_valid_signatures(file: Path) -> None:
    signatures = load_and_verify_signatures(file.stem, TEST_PUBKEY_PATH)
    assert isinstance(signatures, list)
    assert len(signatures) > 0


@for_each_signature(INVALID_SIGNATURES_PATH)
def test_load_invalid_signatures(file: Path) -> None:
    with pytest.raises(errors.SignatureError):
        load_and_verify_signatures(file.stem, TEST_PUBKEY_PATH)


@for_each_signature(TAMPERED_SIGNATURES_PATH)
def test_load_tampered_signatures(file: Path) -> None:
    with pytest.raises(errors.SignatureError):
        load_and_verify_signatures(file.stem, TEST_PUBKEY_PATH)


def test_get_log_index_from_signatures() -> None:
    signatures = [{"Bundle": {"Payload": {"logIndex": 1}}}]
    assert get_log_index_from_signatures(signatures) == 1


def test_get_log_index_from_signatures_empty() -> None:
    signatures: list[dict[str, Any]] = []
    assert get_log_index_from_signatures(signatures) == 0


def test_get_log_index_from_malformed_signatures() -> None:
    signatures: list[dict[str, Any]] = [{"Bundle": {"Payload": {"logIndex": "foo"}}}]
    assert get_log_index_from_signatures(signatures) == 0


def test_get_log_index_from_missing_log_index() -> None:
    signatures: list[dict[str, Any]] = [{"Bundle": {"Payload": {}}}]
    assert get_log_index_from_signatures(signatures) == 0


def test_upgrade_container_without_signatures(mocker: Any) -> None:
    # Need to patch here, because if we pass signatures=[]
    # it will be considered empty and trigger a download anyway ([] is Falsey)
    mocker.patch("dangerzone.updater.signatures.get_remote_signatures", return_value=[])
    with pytest.raises(errors.SignatureVerificationError):
        upgrade_container_image(
            "sha256:123456",
            "ghcr.io/freedomofpress/dangerzone/v1",
            TEST_PUBKEY_PATH,
        )


def test_upgrade_container_lower_log_index(mocker: Any) -> None:
    image_digest = "4da441235e84e93518778827a5c5745d532d7a4079886e1647924bee7ef1c14d"
    signatures = load_and_verify_signatures(
        image_digest,
        TEST_PUBKEY_PATH,
        bypass_verification=True,
        signatures_path=VALID_SIGNATURES_PATH,
    )

    # Mock to avoid losing time on test failures
    mocker.patch("dangerzone.container_utils.container_pull")
    mocker.patch(
        "dangerzone.updater.registry.get_manifest",
        side_effect=requests.ConnectionError("offline"),
    )
    # The log index of the incoming signatures is 168652066
    mocker.patch(
        "dangerzone.updater.signatures.get_last_log_index",
        return_value=168652067,
    )

    with pytest.raises(errors.InvalidLogIndex):
        upgrade_container_image(
            image_digest,
            "ghcr.io/freedomofpress/dangerzone/v1",
            TEST_PUBKEY_PATH,
            signatures=signatures,
        )


def test_get_remote_signatures_error(fp: FakeProcess, mocker: Any) -> None:
    image = "ghcr.io/freedomofpress/dangerzone/v1"
    digest = "123456"
    fp.register_subprocess(
        [_COSIGN_BINARY, "download", "signature", f"{image}@sha256:{digest}"],
        returncode=1,
    )
    with pytest.raises(errors.NoRemoteSignatures):
        get_remote_signatures(image, digest)


def test_get_remote_signatures_empty(fp: FakeProcess, mocker: Any) -> None:
    image = "ghcr.io/freedomofpress/dangerzone/v1"
    digest = "123456"
    fp.register_subprocess(
        [_COSIGN_BINARY, "download", "signature", f"{image}@sha256:{digest}"],
        stdout=json.dumps({}),
    )
    with pytest.raises(errors.NoRemoteSignatures):
        get_remote_signatures(image, digest)


def test_get_remote_signatures_cosign_error(mocker: Any, fp: FakeProcess) -> None:
    image = "ghcr.io/freedomofpress/dangerzone/v1"
    digest = "123456"

    fp.register_subprocess(
        [_COSIGN_BINARY, "download", "signature", f"{image}@sha256:{digest}"],
        returncode=1,
        stderr="Error: no signatures associated",
    )
    with pytest.raises(errors.NoRemoteSignatures):
        get_remote_signatures(image, digest)


def test_store_signatures_with_different_digests(
    valid_signature: dict[str, Any],
    signature_other_digest: dict[str, Any],
    mocker: Any,
    tmp_path: Any,
) -> None:
    """Test that store_signatures raises an error when a signature's digest doesn't match."""
    signatures = [valid_signature, signature_other_digest]
    image_digest = "sha256:123456"

    # Mock the signatures path
    signatures_path = tmp_path / "signatures"
    signatures_path.mkdir()
    mocker.patch("dangerzone.updater.signatures.SIGNATURES_PATH", signatures_path)

    # Mock get_log_index_from_signatures
    mocker.patch(
        "dangerzone.updater.signatures.get_log_index_from_signatures",
        return_value=100,
    )

    # Mock get_last_log_index
    mocker.patch(
        "dangerzone.updater.signatures.get_last_log_index",
        return_value=50,
    )

    # Call store_signatures
    with pytest.raises(errors.SignatureMismatch):
        store_signatures(signatures, image_digest, TEST_PUBKEY_PATH)

    # Verify that the signatures file was not created
    assert not (signatures_path / f"{image_digest}.json").exists()

    # Verify that the log index file was not created
    assert not (signatures_path / "last_log_index").exists()


def test_stores_signatures_updates_last_log_index(
    valid_signature: dict[str, Any], mocker: Any, tmp_path: Any
) -> None:
    """Test that store_signatures updates the last log index file."""
    signatures = [valid_signature]
    # Extract the digest from the signature
    image_digest = Signature(valid_signature).manifest_digest

    # Mock the signatures path
    signatures_path = tmp_path / "signatures"
    signatures_path.mkdir()
    mocker.patch("dangerzone.updater.signatures.SIGNATURES_PATH", signatures_path)

    # Create an existing last_log_index file with a lower value
    with open(signatures_path / "last_log_index", "w") as f:
        f.write("50")

    # Mock get_log_index_from_signatures to return a higher value
    mocker.patch(
        "dangerzone.updater.signatures.get_log_index_from_signatures",
        return_value=100,
    )

    # Call store_signatures
    store_signatures(signatures, image_digest, TEST_PUBKEY_PATH)

    # Verify that the log index file was updated
    assert (signatures_path / "last_log_index").exists()
    with open(signatures_path / "last_log_index", "r") as f:
        assert f.read() == "100"


def test_get_remote_digest_and_logindex_when_remote_image_available(
    mocker: Any, valid_signature: dict[str, Any]
) -> None:
    """
    Test that is_update_available returns True when a new image is available
    and all checks pass
    """
    signature = Signature(valid_signature)
    # Mock is_new_remote_image_available to return True and digest
    mocker.patch(
        "dangerzone.updater.registry.get_manifest_digest",
        return_value=signature.manifest_digest,
    )
    mocker.patch(
        "dangerzone.updater.signatures.get_remote_signatures",
        return_value=[signature.signature],
    )

    # Call is_update_available
    digest, log_index, _ = get_remote_digest_and_logindex(
        "ghcr.io/freedomofpress/dangerzone",
        TEST_PUBKEY_PATH,
    )

    # Verify the result
    assert digest == signature.manifest_digest
    assert log_index == signature.log_index


def test_verify_signature(valid_signature: dict[str, Any]) -> None:
    """Test that verify_signature raises an error when the payload digest doesn't match."""
    verify_signature(
        valid_signature,
        Signature(valid_signature).manifest_digest,
        TEST_PUBKEY_PATH,
    )


def test_verify_signature_tampered(tampered_signature: dict[str, Any]) -> None:
    """Test that verify_signature raises an error when the payload digest doesn't match."""
    # Call verify_signature and expect an error
    with pytest.raises(errors.SignatureError):
        verify_signature(
            tampered_signature,
            Signature(tampered_signature).manifest_digest,
            TEST_PUBKEY_PATH,
        )


def test_verify_signatures_empty_list() -> None:
    with pytest.raises(errors.SignatureVerificationError):
        verify_signatures([], "1234", TEST_PUBKEY_PATH)


def test_verify_signatures_not_0() -> None:
    pass


def _archive_with_blob(path: Path, digest: str, content: bytes) -> tarfile.TarFile:
    with tarfile.open(path, "w") as archive:
        info = tarfile.TarInfo(f"./blobs/sha256/{digest}")
        info.size = len(content)
        archive.addfile(info, io.BytesIO(content))
    return tarfile.open(path)


@pytest.mark.parametrize("prefix", ["sha256:", ""])
def test_get_blob_from_archive(tmp_path: Path, prefix: str) -> None:
    digest = sha256(b"blob").hexdigest()
    with _archive_with_blob(tmp_path / "container.tar", digest, b"blob") as archive:
        assert get_blob_from_archive(prefix + digest, archive) == b"blob"


def test_get_blob_from_archive_tampered(tmp_path: Path) -> None:
    digest = sha256(b"blob").hexdigest()
    with (
        _archive_with_blob(tmp_path / "container.tar", digest, b"tampered") as archive,
        pytest.raises(errors.InvalidImageArchive),
    ):
        get_blob_from_archive("sha256:" + digest, archive)


@pytest.mark.parametrize(
    "document",
    [
        '{"manifests": [1], "Manifests": [2]}',
        '{"Manifests": [2], "manifests": [1]}',
        # Go folds U+017F (LATIN SMALL LETTER LONG S) to "s".
        '{"manifests": [1], "manifest\\u017f": [2]}',
        '{"manifests": [{"digest": "a", "Digest": "b"}]}',
    ],
)
def test_load_unambiguous_json(document: str) -> None:
    with pytest.raises(errors.InvalidImageArchive):
        load_unambiguous_json(document)


@pytest.fixture
def multiarch_env(
    mocker: Any, tmp_path: Path, valid_signature: dict[str, Any]
) -> SimpleNamespace:
    arch_digest = "a" * 64
    manifest = {
        "mediaType": registry.IMAGE_INDEX_MEDIA_TYPE,
        "manifests": [
            {"digest": f"sha256:{arch_digest}", "platform": {"architecture": "amd64"}}
        ],
    }
    manifest_bytes = json.dumps(manifest).encode()
    multi_digest = sha256(manifest_bytes).hexdigest()

    def _sig(digest: str, log_index: int) -> dict[str, Any]:
        payload = json.dumps(
            {"critical": {"image": {"docker-manifest-digest": f"sha256:{digest}"}}}
        )
        bp = {**valid_signature["Bundle"]["Payload"], "logIndex": log_index}
        return {
            **valid_signature,
            "Payload": b64encode(payload.encode()).decode(),
            "Bundle": {**valid_signature["Bundle"], "Payload": bp},
        }

    last_index = tmp_path / "last_log_index"
    last_index.write_text("200")
    sigs = {
        multi_digest: [_sig(multi_digest, 100)],
        arch_digest: [_sig(arch_digest, 200)],
    }
    manifest_resp = mocker.Mock(content=manifest_bytes)
    mocker.patch.object(signatures, "SIGNATURES_PATH", tmp_path)
    mocker.patch.object(signatures, "LAST_LOG_INDEX", last_index)
    mocker.patch.object(signatures, "get_architecture", return_value="amd64")
    verify = mocker.patch.object(cosign, "verify_blob")
    list_digests = mocker.patch.object(container_utils, "list_image_digests")
    pull = mocker.patch.object(container_utils, "container_pull")
    mocker.patch.object(registry, "get_manifest", return_value=manifest_resp)
    mocker.patch.object(
        signatures, "get_remote_signatures", side_effect=lambda _, d: sigs[d]
    )
    return SimpleNamespace(
        digest=multi_digest,
        last_index=last_index,
        pull=pull,
        manifest=manifest_resp,
        verify=verify,
        list_digests=list_digests,
    )


@pytest.mark.parametrize(
    ("local_digests", "expected_msg", "expected_pulls"),
    [
        pytest.param(["sha256:local"], "is already up to date", 0, id="up-to-date"),
        pytest.param([], "has been upgraded", 1, id="reinstall-empty-storage"),
    ],
)
def test_cli_upgrade_after_load_archive(
    mocker: Any,
    multiarch_env: SimpleNamespace,
    local_digests: list[str],
    expected_msg: str,
    expected_pulls: int,
) -> None:
    multiarch_env.list_digests.return_value = local_digests
    mocker.patch("dangerzone.startup.StartupLogic.run")
    mocker.patch("dangerzone.shutdown.ShutdownLogic.run")

    result = CliRunner().invoke(updater_cli.run, ["upgrade"])

    assert result.exit_code == 0, result.output
    assert expected_msg in result.output
    assert multiarch_env.pull.call_count == expected_pulls
    assert multiarch_env.last_index.read_text() == "200"


def test_upgrade_rejects_downgrade(multiarch_env: SimpleNamespace) -> None:
    multiarch_env.last_index.write_text("300")
    with pytest.raises(errors.InvalidLogIndex):
        upgrade_container_image(multiarch_env.digest, pubkey=TEST_PUBKEY_PATH)
    multiarch_env.pull.assert_not_called()


def test_upgrade_rejects_substituted_manifest(multiarch_env: SimpleNamespace) -> None:
    multiarch_env.manifest.content += b" "
    with pytest.raises(errors.InvalidLogIndex):
        upgrade_container_image(multiarch_env.digest, pubkey=TEST_PUBKEY_PATH)
    multiarch_env.pull.assert_not_called()


def test_upgrade_rejects_invalid_arch_signature(multiarch_env: SimpleNamespace) -> None:
    multiarch_env.verify.side_effect = [None, errors.SignatureVerificationError("bad")]
    with pytest.raises(errors.SignatureVerificationError):
        upgrade_container_image(multiarch_env.digest, pubkey=TEST_PUBKEY_PATH)
    multiarch_env.pull.assert_not_called()

import json
import logging
import os
import re
import subprocess
import sys
import tarfile
from base64 import b64decode, b64encode
from collections.abc import Callable
from dataclasses import dataclass
from functools import reduce
from hashlib import sha256
from pathlib import Path, PurePath
from tempfile import NamedTemporaryFile, TemporaryDirectory

import requests

from .. import container_utils as runtime
from ..util import get_architecture, get_resource_path, replace_control_chars
from . import cosign, errors, registry
from .log_index import LAST_KNOWN_LOG_INDEX

try:
    import platformdirs
except ImportError:
    import appdirs as platformdirs  # type: ignore[no-redef]


log = logging.getLogger(__name__)


def appdata_dir() -> Path:
    return Path(platformdirs.user_data_dir("dangerzone"))


def is_container_tar_bundled() -> bool:
    """Check if a container.tar file is bundled with this installation.

    The default dangerzone package does not include a bundled container image,
    requiring users to download it from the registry. The dangerzone-full
    package includes the container.
    """
    return get_resource_path("container.tar").exists()


DEFAULT_PUBKEY_LOCATION = get_resource_path("freedomofpress-dangerzone.pub")
SIGNATURES_PATH = appdata_dir() / "signatures"
LAST_LOG_INDEX = SIGNATURES_PATH / "last_log_index"


def is_container_image_installed() -> bool:
    """Check if a Dangerzone container image is installed locally.

    Both the LAST_LOG_INDEX state file and an actual image in Podman storage
    must be present. The state file alone is not enough: Podman storage can
    be wiped independently (e.g. `podman system reset`), leaving the file
    behind without an image to run.
    """
    if not LAST_LOG_INDEX.exists():
        return False
    try:
        return bool(runtime.list_image_digests())
    except Exception:  # noqa: BLE001
        # If we cannot reach Podman (not installed, machine not running, etc.),
        # treat the image as missing. The caller will then prompt the user to
        # download it, which will surface the real Podman issue if any.
        return False


DANGERZONE_MANIFEST = "dangerzone.json"


@dataclass
class Signature:
    """Utility class to interact with signatures"""

    signature: dict

    @property
    def payload(self) -> dict:
        return json.loads(self.payload_bytes)

    @property
    def payload_bytes(self) -> bytes:
        return b64decode(self.signature["Payload"])

    @property
    def manifest_digest(self) -> str:
        full_digest = self.payload["critical"]["image"]["docker-manifest-digest"]
        return full_digest.replace("sha256:", "")

    @property
    def log_index(self) -> int:
        return self.signature["Bundle"]["Payload"]["logIndex"]

    @property
    def bundle(self) -> dict:
        return self.signature["Bundle"]

    @property
    def bundle_payload(self) -> dict:
        return self.bundle["Payload"]

    def to_bundle(self) -> dict:
        """Convert a cosign-download signature to the format expected by cosign bundle."""

        bundle = self.bundle
        payload = self.bundle_payload
        sig = self.signature

        return {
            "base64Signature": sig["Base64Signature"],
            "Payload": sig["Payload"],
            "cert": sig["Cert"],
            "chain": sig["Chain"],
            "rekorBundle": {
                "SignedEntryTimestamp": bundle["SignedEntryTimestamp"],
                "Payload": {
                    "body": payload["body"],
                    "integratedTime": payload["integratedTime"],
                    "logIndex": payload["logIndex"],
                    "logID": payload["logID"],
                },
            },
            "RFC3161Timestamp": sig["RFC3161Timestamp"],
        }


def verify_signature(signature: dict, image_digest: str, pubkey: Path) -> None:
    """
    Ensure that the given signature matches the public key and image digest
    passed as argument.

    Raises in case of errors.
    """
    # FIXME Also verify the identity/docker-reference field against
    # `container_utils.expected_image_name()`
    # e.g. ghcr.io/freedomofpress/dangerzone/v1

    sig_obj = Signature(signature)
    try:
        payload_digest = sig_obj.manifest_digest
    # Catch any error here, so that we can report it as a verification error.
    except Exception as e:  # noqa: BLE001
        raise errors.SignatureVerificationError(
            f"Unable to extract the payload digest from the signature: {e}"
        )
    if payload_digest != image_digest:
        raise errors.SignatureMismatch(
            "The given signature does not match the expected image digest "
            f"({payload_digest}, {image_digest})"
        )

    # Note: Pass delete=False here to avoid deleting the file before usage.
    # The file is read outside of the context manager otherwise it fails
    # on Windows, where the files can't be opened concurrently.
    #
    # Using a O_TEMPORARY flag mentioned in [0] is not practical here as how
    # cosign opens the file is not configurable.
    #
    # Hence the os.remove calls after calling cosign.verify_blob.
    #
    # [0] https://docs.python.org/3/library/tempfile.html#tempfile.NamedTemporaryFile
    with (
        NamedTemporaryFile(mode="w", delete=False) as signature_file,
        NamedTemporaryFile(mode="bw", delete=False) as payload_file,
    ):
        json.dump(sig_obj.to_bundle(), signature_file)
        signature_file.flush()

        payload_file.write(sig_obj.payload_bytes)
        payload_file.flush()

    try:
        cosign.verify_blob(pubkey, signature_file.name, payload_file.name)
        log.debug("Signature verified")
    finally:
        os.remove(signature_file.name)
        os.remove(payload_file.name)


def _get_arch_log_index(image_str: str, remote_digest: str, pubkey: Path) -> int | None:
    try:
        manifest_bytes = registry.get_manifest(
            registry.replace_image_digest(image_str, remote_digest)
        ).content
        # Bind manifest bytes to the already-verified multi-arch digest.
        if sha256(manifest_bytes).hexdigest() != remote_digest:
            log.warning("Fetched manifest digest does not match %s", remote_digest)
            return None
        arch_digest = registry.get_digest_for_arch(
            image_str, get_architecture(), load_unambiguous_json(manifest_bytes)
        )
        validate_digest(arch_digest)
        arch_signatures = get_remote_signatures(image_str, arch_digest)
    except (requests.RequestException, ValueError, errors.UpdaterError) as e:
        log.debug("Could not resolve arch signatures for %s: %s", remote_digest, e)
        return None

    verify_signatures(arch_signatures, arch_digest, pubkey)
    return get_log_index_from_signatures(arch_signatures)


def check_signatures_and_logindex(
    image_str: str,
    remote_digest: str,
    pubkey: Path,
    signatures: list[dict],
) -> tuple[int, int]:
    """Check the validity of the signatures and ensure the log indexes are only going upwards"""
    verify_signatures(signatures, remote_digest, pubkey)

    incoming_log_index = get_log_index_from_signatures(signatures)
    last_log_index = get_last_log_index()

    if incoming_log_index < last_log_index:
        # Archives record the arch manifest's log index, signed after the multi-arch index.
        arch_log_index = _get_arch_log_index(image_str, remote_digest, pubkey)
        if arch_log_index is not None:
            incoming_log_index = max(incoming_log_index, arch_log_index)

    if incoming_log_index < last_log_index:
        raise errors.InvalidLogIndex(
            f"The incoming log index ({incoming_log_index}) is "
            f"lower than the last known log index ({last_log_index})"
        )
    return last_log_index, incoming_log_index


def verify_signatures(
    signatures: list[dict],
    image_digest: str,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
) -> None:
    if len(signatures) < 1:
        raise errors.SignatureVerificationError("No signatures found")

    for signature in signatures:
        # Will raise on errors
        verify_signature(signature, image_digest, pubkey)


def get_last_log_index() -> int:
    SIGNATURES_PATH.mkdir(parents=True, exist_ok=True)
    if not LAST_LOG_INDEX.exists():
        return LAST_KNOWN_LOG_INDEX

    with open(LAST_LOG_INDEX) as f:
        return int(f.read())


def get_log_index_from_signatures(signatures: list[dict]) -> int:
    """Get the max log index from a list of signatures."""

    def _reducer(accumulator: int, signature: dict) -> int:
        try:
            logIndex = int(signature["Bundle"]["Payload"]["logIndex"])
        except (KeyError, ValueError):
            log.debug("Discarding invalid logindex")
            return accumulator
        return max(accumulator, logIndex)

    return reduce(_reducer, signatures, 0)


def write_log_index(log_index: int) -> None:
    last_log_index_path = SIGNATURES_PATH / "last_log_index"

    with open(last_log_index_path, "w") as f:
        f.write(str(log_index))


def _get_images_only_manifest(input: dict) -> dict:
    """Filter out all the non-images from a loaded manifest"""
    output = input.copy()
    output["manifests"] = [
        manifest
        for manifest in input["manifests"]
        if manifest["annotations"].get("kind")
        in ("dev.cosignproject.cosign/imageIndex", "dev.cosignproject.cosign/image")
    ]
    return output


OCI_DIGEST_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def validate_digest(digest: str) -> None:
    """Ensure that the digest is properly formatted."""
    if not OCI_DIGEST_RE.fullmatch(digest.removeprefix("sha256:")):
        digest_safe = replace_control_chars(digest)
        raise errors.InvalidImageArchive(f"Invalid blob digest: {digest_safe}")


def _get_blob_path(digest: str) -> PurePath:
    """Return the in-archive path of the blob with the given digest."""
    validate_digest(digest)
    return PurePath() / "blobs" / "sha256" / digest.replace("sha256:", "")


def get_member_from_archive(archive: tarfile.TarFile, name: str) -> bytes:
    """Read a single member of a tarball into memory."""
    try:
        fileobj = archive.extractfile(f"./{name}")
    except KeyError as e:
        raise errors.InvalidImageArchive(f"Missing file in archive: {name}") from e
    if fileobj is None:
        raise errors.InvalidImageArchive(f"Not a regular file in archive: {name}")
    with fileobj as f:
        return f.read()


def reject_unambiguous_keys(obj: dict | list) -> None:
    """Ensure that no JSON object has keys that differ only in case.

    We must read the unsigned parts of an archive (e.g., `index.json`) exactly like
    the container runtime will. Go's JSON decoder matches object keys
    case-insensitively and lets the last match win, so `{"manifests": [...],
    "Manifests": [...]}` means one thing to us and another to Podman.

    NOTE: We use `str.casefold()` instead of `str.lower()`, because Go also folds
    some non-ASCII characters to ASCII ones, e.g., U+017F (ſ) to "s". See also
    CVE-2026-27896.
    """
    if isinstance(obj, dict):
        folded_keys = {key.casefold() for key in obj}
        if len(folded_keys) != len(obj.keys()):
            raise errors.InvalidImageArchive(
                "Found ambiguous JSON keys in image manifest"
            )
        for value in obj.values():
            reject_unambiguous_keys(value)
    elif isinstance(obj, list):
        for value in obj:
            reject_unambiguous_keys(value)


def load_unambiguous_json(content: str | bytes) -> dict:
    obj = json.loads(content)
    reject_unambiguous_keys(obj)
    return obj


ALLOWED_ARCHIVE_DIRS = {".", "./blobs", "./blobs/sha256"}
ALLOWED_ARCHIVE_FILES = {f"./{DANGERZONE_MANIFEST}", "./index.json", "./oci-layout"}
ARCHIVE_BLOB_RE = re.compile(r"^\./blobs/sha256/[0-9a-f]{64}$")


def validate_archive_members(archive: tarfile.TarFile) -> None:
    """Ensure that the archive contains only an OCI layout."""
    seen = set()
    for member in archive.getmembers():
        name = replace_control_chars(member.name)
        if name in seen:
            raise errors.InvalidImageArchive(f"Duplicate archive member: {name}")
        seen.add(name)

        if member.isdir() and name in ALLOWED_ARCHIVE_DIRS:
            continue
        if member.isfile() and (
            name in ALLOWED_ARCHIVE_FILES or ARCHIVE_BLOB_RE.fullmatch(name)
        ):
            continue
        raise errors.InvalidImageArchive(f"Unexpected archive member: {name}")


def _get_signature_filename(input: dict) -> PurePath:
    for manifest in input["manifests"]:
        if manifest["annotations"].get("kind") == "dev.cosignproject.cosign/sigs":
            return _get_blob_path(manifest["digest"])
    raise errors.SignatureExtractionError()


def upgrade_container_image_airgapped(
    container_tar: Path,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
    bypass_logindex: bool = False,
) -> tuple[str, str]:
    """
    Verify the given archive against its self-contained signatures, then
    upgrade the image and retag it to the expected tag.

    The logic supports "dangerzone archives" only, which have a
    `dangerzone.json` file at the root of the tarball.

    This function is used on airgapped scenarios, as well as when loading
    the bundled container.tar file (e.g. for new releases, until a new
    container image is available in the registry)

    See `prepare_airgapped_archive` for more details on how to build such
    archives.

    :return: A two-member tuple with the loaded image name and digest
    """

    with tarfile.open(container_tar, "r") as archive:
        validate_archive_members(archive)

        # First, check the archive type
        files = archive.getnames()

        has_dangerzone_manifest = f"./{DANGERZONE_MANIFEST}" in files
        if not has_dangerzone_manifest:
            raise errors.InvalidImageArchive()

        # Sanity check, ensuring that the dangerzone.json file is the same
        # as the index.json with only the images remaining.
        # This is to avoid situations where signatures are checked but the
        # index.json differs, in which case the validity of the signatures
        # wouldn't mean anything.
        manifest = get_member_from_archive(archive, DANGERZONE_MANIFEST)
        index = get_member_from_archive(archive, "index.json")
        dz_manifest = load_unambiguous_json(manifest)
        index_manifest = load_unambiguous_json(index)

        expected_manifest = _get_images_only_manifest(dz_manifest)
        if expected_manifest != index_manifest:
            raise errors.InvalidDangerzoneManifest()

        image_digest_with_prefix = expected_manifest["manifests"][0]["digest"]

        # We only retrieve this to ensure the digest matches.
        get_blob_from_archive(image_digest_with_prefix, archive)

        signature_filename = _get_signature_filename(dz_manifest)

        sigs = get_member_from_archive(archive, signature_filename.as_posix())
        image_name, signatures = convert_oci_images_signatures(
            json.loads(sigs), archive
        )
        log.info(f"Found image name: {image_name}")

    if not bypass_logindex:
        # Only upgrade if the log index is higher than the last known one
        incoming_log_index = get_log_index_from_signatures(signatures)
        last_log_index = get_last_log_index()

        if incoming_log_index < last_log_index:
            raise errors.InvalidLogIndex(
                "The log index is not higher than the last known one"
            )

    if len(expected_manifest["manifests"]) > 1:
        raise errors.InvalidDangerzoneManifest(
            f"Contains more than one manifest: {expected_manifest['manifests']}"
        )

    image_digest = image_digest_with_prefix.replace("sha256:", "")
    validate_digest(image_digest)
    verify_signatures(signatures, image_digest, pubkey)
    runtime.load_image_tarball(container_tar)

    # Apply the tag manually here, since images downloaded with `cosign download`
    # do not come with the tags attached.
    runtime.tag_image_by_digest(image_digest, image_name)
    store_signatures(signatures, image_digest, pubkey)

    return (image_name, image_digest)


def get_blob_from_archive(digest: str, archive: tarfile.TarFile) -> bytes:
    """Read the blob with the given digest from the given archive and return its content."""
    relpath = _get_blob_path(digest)
    blob = get_member_from_archive(archive, relpath.as_posix())
    computed_digest = sha256(blob).hexdigest()
    if digest.removeprefix("sha256:") != computed_digest:
        raise errors.InvalidImageArchive()
    return blob


def convert_oci_images_signatures(
    signatures_manifest: dict, archive: tarfile.TarFile
) -> tuple[str, list[dict]]:
    """
    Convert OCI images signatures (from the registry) to
    cosign-compatible signatures.
    """

    def _to_cosign_signature(layer: dict) -> dict:
        bundle = json.loads(layer["annotations"]["dev.sigstore.cosign/bundle"])
        payload_body = json.loads(b64decode(bundle["Payload"]["body"]))

        payload_blob = get_blob_from_archive(layer["digest"], archive)
        payload_b64 = b64encode(payload_blob).decode()

        return {
            "Base64Signature": payload_body["spec"]["signature"]["content"],
            "Payload": payload_b64,
            "Cert": None,
            "Chain": None,
            "Bundle": bundle,
            "RFC3161Timestamp": None,
        }

    layers = signatures_manifest.get("layers", [])
    signatures = [_to_cosign_signature(layer) for layer in layers]

    if not signatures:
        raise errors.SignatureExtractionError()

    payload = json.loads(get_blob_from_archive(layers[0]["digest"], archive))
    image_name = payload["critical"]["identity"]["docker-reference"]

    return image_name, signatures


def get_file_digest(path: Path | None = None, content: bytes | None = None) -> str:
    """Get the sha256 digest of a file or content"""
    if not path and not content:
        raise errors.UpdaterError("No file or content provided")
    if path:
        with path.open("rb") as f:
            content = f.read()
    if content:
        return sha256(content).hexdigest()
    return ""


def load_and_verify_signatures(
    image_digest: str,
    pubkey: Path,
    bypass_verification: bool = False,
    signatures_path: Path | None = None,
) -> list[dict]:
    """
    Load signatures from the local filesystem

    See store_signatures() for the expected format.
    """
    if not signatures_path:
        signatures_path = SIGNATURES_PATH

    pubkey_signatures = signatures_path / get_file_digest(pubkey)
    if not pubkey_signatures.exists():
        msg = (
            f"Cannot find a '{pubkey_signatures}' folder. "
            "You might need to download the image signatures first."
        )
        raise errors.SignaturesFolderDoesNotExist(msg)

    signatures_file = pubkey_signatures / f"{image_digest}.json"

    if not signatures_file.exists():
        msg = (
            f"Cannot find a '{signatures_file}' file. "
            "You might need to download the image signatures first."
        )
        raise errors.LocalSignatureNotFound(msg)

    with open(signatures_file) as f:
        log.debug("Loading signatures from %s", f.name)
        signatures = json.load(f)

    if not bypass_verification:
        verify_signatures(signatures, image_digest, pubkey)

    return signatures


def store_signatures(
    signatures: list[dict],
    image_digest: str,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
    update_logindex: bool = True,
) -> None:
    """
    Store signatures locally in the SIGNATURE_PATH folder, like this:

    ~/.local/share/dangerzone/signatures/
    ├── <pubkey-digest>
    │   ├── <image-digest>.json
    │   ├── <image-digest>.json
    └── last_log_index

    The last_log_index file is used to keep track of the last log index
    processed by the updater.

    The format used in the `.json` file is the one of `cosign download
    signature`, which differs from the "bundle" one used in the code.

    It can be converted to the one expected by cosign verify --bundle with
    the `Signature.to_bundle()` method.

    This function must be used only if the provided signatures have been verified.
    """

    def _get_digest(sig: dict) -> str:
        payload = json.loads(b64decode(sig["Payload"]))
        return payload["critical"]["image"]["docker-manifest-digest"]

    # All the signatures should share the same digest.
    digests = list(map(_get_digest, signatures))
    if len(set(digests)) != 1:
        raise errors.SignatureMismatch("Signatures do not share the same image digest")

    if f"sha256:{image_digest}" != digests[0]:
        raise errors.SignatureMismatch(
            f"Signatures do not match the given image digest (sha256:{image_digest}, {digests[0]})"
        )

    pubkey_signatures = SIGNATURES_PATH / get_file_digest(pubkey)
    pubkey_signatures.mkdir(parents=True, exist_ok=True)

    with open(pubkey_signatures / f"{image_digest}.json", "w") as f:
        log.info(
            f"Storing signatures for {image_digest} in {pubkey_signatures}/{image_digest}.json"
        )
        json.dump(signatures, f)

    if update_logindex:
        write_log_index(get_log_index_from_signatures(signatures))


def verify_local_image(
    image: str | None = None,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
    image_digest: str | None = None,
) -> bool:
    """
    Verifies that a local image has a valid signature
    """
    if not image_digest:
        if image is None:
            image = runtime.expected_image_name()
        log.info(f"Verifying local image {image} against pubkey {pubkey}")
        try:
            image_digest = runtime.get_local_image_digest(image)
        except subprocess.CalledProcessError:
            raise errors.ImageNotFound(f"The image {image} does not exist locally")

    log.debug(f"Image digest: {image_digest}")
    load_and_verify_signatures(image_digest, pubkey)
    return True


def get_remote_signatures(image: str, digest: str) -> list[dict]:
    """Retrieve the signatures from the registry, via `cosign download signatures`."""
    signatures_raw = cosign.download_signature(image, digest)
    signatures = list(filter(bool, map(json.loads, signatures_raw)))
    if len(signatures) < 1:
        raise errors.NoRemoteSignatures("No signatures found for the image")
    return signatures


def prepare_airgapped_archive(
    image_name: str,
    destination: str,
    architecture: str,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
) -> None:
    """
    Prepare a container image tarball to be used in environments without doing
    a {podman,docker} pull.

    Podman and Docker are not able to load archives for which the index.json file
    contains signatures and attestations, so they are removed from the resulting
    index.json.

    The original index.json is copied to dangerzone.json to be able to refer to
    it when verifying the signatures.
    """

    # Find out if this is a multi-arch image or not
    arch_digest = registry.get_digest_for_arch(image_name, architecture)
    arch_image = registry.replace_image_digest(image_name, arch_digest)

    log.info(f"Found an image for architecture '{architecture}' at '{arch_image}'")

    # Get the image from the registry
    with TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        msg = f"Downloading image {arch_image}. \nIt might take a while."
        log.info(msg)
        log.debug(f"Downloading to temporary directory {tmpdir!s}")

        cosign.save(arch_image, tmp_path)
        cosign.verify_local_image(tmp_path, pubkey)

        # Read from index.json, save it as dangerzone.json
        # and then change the index.json contents to only contain images
        with (
            (tmp_path / "index.json").open() as index_file,
            (tmp_path / DANGERZONE_MANIFEST).open("w+") as dzf,
        ):
            original_index_json = json.load(index_file)
            json.dump(original_index_json, dzf)

        new_index_json = _get_images_only_manifest(original_index_json)

        # Write the new index.json to the temp folder
        with open(tmp_path / "index.json", "w") as f:
            json.dump(new_index_json, f)

        with tarfile.open(destination, "w") as archive:
            archive.add(str(tmp_path), arcname=".")


def get_remote_digest_and_logindex(
    image_str: str, pubkey: Path = DEFAULT_PUBKEY_LOCATION
) -> tuple[str, int, list[dict]]:
    """
    Check the remote container registry for updates, downloads and verify
    the signatures and extract log index from them.

    Returns a tuple of (remote_digest, remote_log_index)
    """
    log.info("Get manifest digests")
    remote_digest = registry.get_manifest_digest(image_str)

    log.info("Get remote signatures")
    signatures = get_remote_signatures(image_str, remote_digest)

    log.info("Verify signatures")
    verify_signatures(signatures, remote_digest, pubkey)

    log.info("Getting log index from signatures")
    remote_log_index = get_log_index_from_signatures(signatures)
    return (remote_digest, remote_log_index, signatures)


def upgrade_container_image(
    remote_digest: str,
    image_str: str | None = None,
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
    signatures: list[dict] | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
) -> None:
    """Verify and upgrade the image to the latest, if signed."""
    image_str = image_str or runtime.expected_image_name()

    # Avoid downloading again the signatures if we just did it previously
    if not signatures:
        signatures = get_remote_signatures(image_str, remote_digest)

    local_log_index, remote_log_index = check_signatures_and_logindex(
        image_str,
        remote_digest,
        pubkey,
        signatures,
    )

    # If the local log index is the same as the remote one, and a sandbox image has
    # been installed, there is no need to update.
    if remote_log_index == local_log_index and runtime.list_image_digests():
        raise errors.ImageAlreadyUpToDate()

    runtime.container_pull(image_str, remote_digest, progress_callback)

    # Preserve last_log_index if resolved via the arch-specific manifest.
    store_signatures(signatures, remote_digest, pubkey, update_logindex=False)
    write_log_index(remote_log_index)


def install_local_container_tar(
    pubkey: Path = DEFAULT_PUBKEY_LOCATION,
) -> str:
    """Install a container tarball stored locally, and return its digest."""
    tarball_path = get_resource_path("container.tar")
    log.debug("Installing container image %s", tarball_path)
    # The escape hatch here is made for developers to be able to test
    # new container images without having to sign them, e.g. when
    # working on them.
    if bypass_signature_checks():
        return runtime.load_image_tarball(tarball_path)
    else:
        _, image_digest = upgrade_container_image_airgapped(tarball_path, pubkey)
        return image_digest


def bypass_signature_checks() -> bool:
    if getattr(sys, "dangerzone_dev", False) and os.environ.get(
        "DANGERZONE_BYPASS_SIG_CHECKS"
    ) in ("1", "true"):
        log.warning(
            "Bypassing signature checks because dev mode is detected and the"
            " DANGERZONE_BYPASS_SIG_CHECKS environment variable is set"
        )
        return True
    return False

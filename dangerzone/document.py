import enum
import errno
import logging
import os
import platform
import re
import secrets
import stat
import sys
import tempfile
from io import BytesIO
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import BinaryIO

from . import errors, util

SAFE_EXTENSION = "-safe.pdf"
ARCHIVE_SUBDIR = "unsafe"

log = logging.getLogger(__name__)


class Document:
    """Track the state of a single document.

    The Document class is responsible for holding the state of a single
    document, and validating its info.
    """

    # document conversion state
    STATE_UNCONVERTED = enum.auto()
    STATE_CONVERTING = enum.auto()
    STATE_SAFE = enum.auto()
    STATE_FAILED = enum.auto()

    def __init__(
        self,
        input_filename: str | None = None,
        output_filename: str | None = None,
        suffix: str = SAFE_EXTENSION,
        archive: bool = False,
        data: bytes | None = None,
        stdout: bool = False,
    ) -> None:
        # NOTE: See https://github.com/freedomofpress/dangerzone/pull/216#discussion_r1015449418
        self.id = secrets.token_urlsafe(6)[0:6]

        self._input_filename: str | None = None
        self._output_filename: str | None = None
        self._data: bytes | None = None
        self._archive = False
        self._suffix = suffix

        if input_filename and data:
            raise ValueError("Cannot provide both input_filename and data")
        elif input_filename:
            self.input_filename = input_filename
        elif data:
            self._data = data
            self.announce_id()
        else:
            raise errors.NotSetInputFilenameException()

        if stdout and output_filename is not None:
            raise ValueError("Cannot provide both output_filename and stdout")
        if output_filename is not None:
            self.output_filename = output_filename
        self._stdout = stdout

        self.state = Document.STATE_UNCONVERTED
        self.archive_after_conversion = archive

    @classmethod
    def from_stdin(cls, output_filename: str | None = None) -> "Document":
        data = sys.stdin.buffer.read()
        if not data:
            raise ValueError("No data received from stdin")
        return cls(input_filename=None, output_filename=output_filename, data=data)

    @staticmethod
    def normalize_filename(filename: str) -> str:
        return os.path.abspath(filename)

    @staticmethod
    def validate_input_filename(filename: str) -> None:
        try:
            with open(filename, "rb") as _file:
                pass  # Just ensure the file is possible to open
        except FileNotFoundError as e:
            raise errors.InputFileNotFoundException() from e
        except PermissionError as e:
            raise errors.InputFileNotReadableException() from e

    @staticmethod
    def _is_write_denied(err: OSError) -> bool:
        return isinstance(err, PermissionError) or err.errno == errno.EROFS

    @staticmethod
    def is_dir_writable(path: Path | str) -> bool:
        # Probe with a temp file; os.access(..., os.W_OK) ignores Windows ACLs and RO mounts.
        if not os.path.isdir(path):
            return False
        try:
            with tempfile.TemporaryFile(dir=path, prefix=".dangerzone-"):
                return True
        except OSError:
            return False

    @staticmethod
    def validate_output_dir(path: Path | str) -> str:
        new_path = os.path.abspath(path) if path else ""
        if not new_path or not os.path.exists(new_path):
            raise errors.NonExistantOutputDirException()
        if not os.path.isdir(new_path):
            raise errors.OutputDirIsNotDirException()
        if not Document.is_dir_writable(new_path):
            raise errors.UnwriteableOutputDirException()
        return new_path

    @staticmethod
    def validate_output_filename(filename: str) -> None:
        if not filename.endswith(".pdf"):
            raise errors.NonPDFOutputFileException()

        if platform.system() == "Windows":
            final_filename = PureWindowsPath(filename).name
            illegal_chars_regex = re.compile(r"[\"*/:<>?\\|]")
        else:
            final_filename = PurePosixPath(filename).name
            illegal_chars_regex = re.compile(r"[\\]")

        if platform.system() in ("Windows", "Darwin"):
            match = illegal_chars_regex.search(final_filename)
            if match:
                # filename contains illegal characters
                raise errors.IllegalOutputFilenameException(match.group(0))

        Document.validate_output_dir(Path(filename).parent)

    @staticmethod
    def sanitize_basename(filename: str) -> str:
        # NOTE: Sanitize only the name of the file, just in case the parent folders
        # contain control characters.
        _sanitized_basename = util.replace_control_chars(Path(filename).name)
        return str(Path(filename).parent / _sanitized_basename)

    def validate_default_archive_dir(self) -> None:
        archive_dir = self.default_archive_dir
        if not self.is_dir_writable(archive_dir.parent) or (
            archive_dir.exists()
            and not self._is_dir_link(archive_dir)
            and not self.is_dir_writable(archive_dir)
        ):
            raise errors.UnwriteableArchiveDirException()

    @staticmethod
    def _is_dir_link(path: Path) -> bool:
        """Check if a path is a symlink"""
        if path.is_symlink():
            return True
        if platform.system() == "Windows":
            try:
                return os.lstat(path).st_reparse_tag in (  # type: ignore[attr-defined]
                    stat.IO_REPARSE_TAG_SYMLINK,  # type: ignore[attr-defined]
                    stat.IO_REPARSE_TAG_MOUNT_POINT,  # type: ignore[attr-defined]
                )
            except OSError:
                return False
        return False

    @staticmethod
    def _remove_link(path: Path) -> None:
        try:
            path.unlink()
        except (IsADirectoryError, PermissionError):
            path.rmdir()

    @property
    def input_filename(self) -> str:
        if self._input_filename is None:
            raise errors.NotSetInputFilenameException()
        return self._input_filename

    @input_filename.setter
    def input_filename(self, filename: str) -> None:
        filename = self.normalize_filename(filename)
        self.validate_input_filename(filename)
        self._input_filename = filename
        self.announce_id()

    @property
    def output_filename(self) -> str:
        if self._output_filename is None:
            if self._input_filename is not None:
                output_filename = self.default_output_filename
            else:
                raise errors.NotSetOutputFilenameException()
        else:
            output_filename = self._output_filename

        # Make sure the parent directory does not contain control characters, since
        # those can lead to confusion.
        parent = str(Path(output_filename).parent)
        if util.replace_control_chars(parent) != parent:
            raise errors.ParentDirContainsControlChars

        return output_filename

    @output_filename.setter
    def output_filename(self, filename: str) -> None:
        filename = self.normalize_filename(filename)
        self.validate_output_filename(filename)
        self._output_filename = self.sanitize_basename(filename)

    @property
    def writes_to_stdout(self) -> bool:
        """Whether the safe PDF will be written to stdout.

        This happens if the caller explicitly asked for it, or for data-based
        documents (from stdin) with no output filename.
        """
        return self._stdout or (
            self._data is not None and self._output_filename is None
        )

    @property
    def sanitized_input_filename(self) -> str:
        return util.replace_control_chars(self.input_filename)

    @property
    def sanitized_output_filename(self) -> str:
        return util.replace_control_chars(self.output_filename)

    @property
    def sanitized_archive_dir(self) -> str:
        return util.replace_control_chars(str(self.default_archive_dir))

    @property
    def suffix(self) -> str:
        return self._suffix

    @suffix.setter
    def suffix(self, suf: str) -> None:
        if self._output_filename is None:
            self._suffix = suf
        else:
            raise errors.SuffixNotApplicableException()

    @property
    def archive_after_conversion(self) -> bool:
        return self._archive

    @archive_after_conversion.setter
    def archive_after_conversion(self, enabled: bool) -> None:
        if enabled:
            self.validate_default_archive_dir()
            self._archive = True
        else:
            self._archive = False

    def archive(self) -> None:
        """
        Moves the original document to a subdirectory. Prevents the user from
        mistakenly opening the unsafe (original) document.
        """
        archive_dir = self.default_archive_dir
        old_file_path = Path(self.input_filename)
        new_file_path = archive_dir / old_file_path.name
        log.debug(
            f"Archiving doc {self.id} to"
            f" {util.replace_control_chars(str(new_file_path))}"
        )
        try:
            if self._is_dir_link(archive_dir):
                # If we find a symlink, replace it with a real directory instead.
                log.warning(
                    f"Replacing symbolic link '{self.sanitized_archive_dir}' with a directory"
                )
                self._remove_link(archive_dir)
            Path.mkdir(archive_dir, exist_ok=True)
            # On Windows, moving the file will fail if it already exists.
            new_file_path.unlink(missing_ok=True)
            old_file_path.rename(new_file_path)
        except OSError as e:
            if self._is_write_denied(e):
                raise errors.UnwriteableArchiveDirException() from e
            raise

    @property
    def default_archive_dir(self) -> Path:
        return Path(self.input_filename).parent / ARCHIVE_SUBDIR

    @property
    def default_output_filename(self) -> str:
        _in = Path(self.sanitize_basename(self.input_filename))
        return str(_in.parent / (_in.stem + self.suffix))

    def announce_id(self) -> None:
        log.info(f"Assigning ID '{self.id}' to doc '{self!s}'")

    def open(self) -> BinaryIO:
        """Return a readable binary stream for this document's content."""
        if self._input_filename is not None:
            return open(self._input_filename, "rb")
        elif self._data is not None:
            return BytesIO(self._data)
        else:
            raise errors.NotSetInputFilenameException()

    def write(self, pdf_data: bytes) -> None:
        """Write the safe PDF data to the proper destination.

        If the document should be written to stdout, do so. Otherwise, write to
        the output filename.
        """
        if self.writes_to_stdout:
            sys.stdout.buffer.write(pdf_data)
        else:
            try:
                with open(self.output_filename, "wb") as f:
                    f.write(pdf_data)
            except OSError as e:
                if self._is_write_denied(e):
                    raise errors.UnwriteableOutputDirException() from e
                raise

    def set_output_dir(self, path: str) -> None:
        # keep the same name
        old_filename = os.path.basename(self.output_filename)
        new_path = self.validate_output_dir(path)
        self._output_filename = os.path.join(new_path, old_filename)

    def is_unconverted(self) -> bool:
        return self.state is Document.STATE_UNCONVERTED

    def is_converting(self) -> bool:
        return self.state is Document.STATE_CONVERTING

    def is_failed(self) -> bool:
        return self.state is Document.STATE_FAILED

    def is_safe(self) -> bool:
        return self.state is Document.STATE_SAFE

    def mark_as_converting(self) -> None:
        log.debug(f"Marking doc {self.id} as 'converting'")
        self.state = Document.STATE_CONVERTING

    def mark_as_failed(self) -> None:
        log.debug(f"Marking doc {self.id} as 'failed'")
        self.state = Document.STATE_FAILED

    def mark_as_safe(self) -> None:
        log.debug(f"Marking doc {self.id} as 'safe'")
        self.state = Document.STATE_SAFE

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Document):
            return False
        if self._input_filename is not None and other._input_filename is not None:
            return (
                Path(self.input_filename).absolute()
                == Path(other.input_filename).absolute()
            )
        return self.id == other.id

    def __hash__(self) -> int:
        if self._input_filename is not None:
            return hash(str(Path(self.input_filename).absolute()))
        return hash(self.id)

    def __str__(self) -> str:
        if self._input_filename is not None:
            return self.sanitized_input_filename
        return "<stdin>"

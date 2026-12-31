import errno
import os
import platform
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from dangerzone import errors
from dangerzone.document import ARCHIVE_SUBDIR, SAFE_EXTENSION, Document
from dangerzone.isolation_provider.dummy import Dummy


def test_input_sample_init(sample_pdf: str) -> None:
    Document(sample_pdf)


def test_input_sample_init_archive(sample_pdf: str) -> None:
    Document(sample_pdf, archive=True)


def test_input_file_none() -> None:
    """
    Attempts to read a document's filename when no doc has been set
    """
    with pytest.raises(errors.NotSetInputFilenameException):
        _d = Document()


def test_input_file_non_existing() -> None:
    with pytest.raises(errors.InputFileNotFoundException):
        Document("non-existing-file.pdf")


# XXX: This is not easy to test on Windows, as the file owner can always read it.
# See also:
# https://stackoverflow.com/questions/72528318/what-file-permissions-make-a-file-unreadable-by-owner-in-windows
@pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific")
def test_input_file_unreadable(unreadable_pdf: str) -> None:
    with pytest.raises(errors.InputFileNotReadableException):
        Document(unreadable_pdf)


@pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific")
def test_output_file_unwriteable_dir(sample_pdf: str, tmp_path: Path) -> None:
    # make parent dir unwriteable
    sample_pdf_safe = str(tmp_path / "document-safe.pdf")
    os.chmod(tmp_path, 0o400)
    with pytest.raises(errors.UnwriteableOutputDirException):
        Document(sample_pdf, sample_pdf_safe)


def test_output(tmp_path: Path) -> None:
    out_path = str(tmp_path.joinpath("output.pdf"))
    d = Document(data=b"test")
    d.output_filename = out_path


def test_output_file_not_pdf(tmp_path: Path) -> None:
    docx_file = str(tmp_path / "document.docx")
    d = Document(data=b"test")

    with pytest.raises(errors.NonPDFOutputFileException):
        d.output_filename = docx_file

    assert not os.path.exists(docx_file)


@pytest.mark.skipif(platform.system() != "Windows", reason="Windows-specific")
def test_illegal_output_filename_windows(tmp_path: Path) -> None:
    for char in '"*:<>?':
        with pytest.raises(errors.IllegalOutputFilenameException):
            Document(
                data=b"test", output_filename=str(tmp_path / f"illegal{char}name.pdf")
            )


@pytest.mark.skipif(platform.system() != "Darwin", reason="MacOS-specific")
def test_illegal_output_filename_macos(tmp_path: Path) -> None:
    illegal_name = str(tmp_path / "illegal\\name.pdf")
    with pytest.raises(errors.IllegalOutputFilenameException):
        Document(data=b"test", output_filename=illegal_name)


@pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific")
def test_archive_unwriteable_dir(tmp_path: Path) -> None:
    doc = tmp_path / "doc.pdf"
    Path.touch(doc)
    d = Document(str(doc))

    # make archive directory unreadable
    os.chmod(tmp_path, 0o400)

    with pytest.raises(errors.UnwriteableArchiveDirException):
        d.validate_default_archive_dir()


def test_archive(mocker: MagicMock, tmp_path: Path) -> None:
    original_doc_path = str(tmp_path / "doc.pdf")
    archived_doc_path = str(tmp_path / ARCHIVE_SUBDIR / "doc.pdf")

    # Perform the archival operation two times: one with no archive dir, and one with an
    # archive dir.
    test_strings = ["original file 1", "original file 2"]
    for test_string in test_strings:
        # write some content for later verifying content integrity
        with open(original_doc_path, "w") as f:
            f.write(test_string)

        # archive the document
        d = Document(original_doc_path, archive=True)
        d.archive()

        # original document has been moved to unsafe/doc.pdf
        assert not os.path.exists(original_doc_path)
        assert os.path.exists(archived_doc_path)

        # make sure it is the proper file by comparing its content
        with open(archived_doc_path) as f:
            assert f.read() == test_string


def test_set_output_dir(sample_pdf: str, tmp_path: Path) -> None:
    d = Document(sample_pdf)
    d.set_output_dir(str(tmp_path))
    assert os.path.dirname(d.output_filename) == str(tmp_path)


def test_set_output_dir_non_existant(sample_pdf: str, tmp_path: Path) -> None:
    non_existant_path = str(tmp_path / "fake-dir")
    d = Document(sample_pdf)
    with pytest.raises(errors.NonExistantOutputDirException):
        d.set_output_dir(non_existant_path)


def test_set_output_dir_is_file(sample_pdf: str, tmp_path: Path) -> None:
    # create a file
    file_path = str(tmp_path / "file")
    with open(file_path, "w"):
        pass

    d = Document(sample_pdf)
    with pytest.raises(errors.OutputDirIsNotDirException):
        d.set_output_dir(file_path)


def test_output_filename_sanitization(tmp_path: Path) -> None:
    """Test how the output filename handles sanitization."""
    # Create a file whose name contains control characters.
    input_dir = tmp_path / "dir"  # U+200B ZERO WIDTH SPACE
    input_dir.mkdir()
    input_path = input_dir / "doc\u200b.pdf"
    input_path.touch()

    # Test 1: Check how the default output filename handles sanitization.
    d = Document(str(input_path))

    # For the raw output filename, only the name of the file is sanitized.
    assert d.output_filename == str(input_dir / "doc\ufffd-safe.pdf")
    # For the sanitized output filename, the parents are sanitized as well.
    assert d.sanitized_output_filename == str(tmp_path / "dir" / "doc\ufffd-safe.pdf")
    assert d.output_filename.endswith(SAFE_EXTENSION)

    # Test 2: Check how the custom filenames set by the user work.
    custom_output_filename = str(input_dir / "doc\u200b-custom.pdf")
    d = Document(str(input_path), output_filename=custom_output_filename)

    # We should sanitize the raw filename, even if the user provided it.
    assert d.output_filename == str(input_dir / "doc\ufffd-custom.pdf")
    # ... but we should still sanitize it when printing, just to be on the safe
    # side.
    assert d.sanitized_output_filename == str(tmp_path / "dir" / "doc\ufffd-custom.pdf")

    # Test 3: Check that control characters in the parent directories are
    # rejected.

    # Create a file whose name and parent's name contain control characters.
    input_dir = tmp_path / "dir\u200b"  # U+200B ZERO WIDTH SPACE
    input_dir.mkdir()
    input_path = input_dir / "doc\u200b.pdf"
    input_path.touch()

    # Should raise an exception due to control chars in the parent of the
    # default output dir.
    d = Document(str(input_path))
    with pytest.raises(errors.ParentDirContainsControlChars):
        d.output_filename  # noqa: B018

    # Should raise an exception due to control chars in the parent of the
    # user-specified output dir.
    d.output_filename = str(input_dir / "still_bad.pdf")
    with pytest.raises(errors.ParentDirContainsControlChars):
        d.output_filename  # noqa: B018


def test_set_output_filename_suffix(sample_pdf: str) -> None:
    d = Document(sample_pdf)
    safe_extension = "-trusted.pdf"
    d.suffix = safe_extension
    assert d.output_filename.endswith(safe_extension)

    d.output_filename = "something_else.pdf"
    with pytest.raises(errors.SuffixNotApplicableException):
        d.suffix = "-new-trusted.pdf"


def test_is_unconverted_by_default(sample_pdf: str) -> None:
    d = Document(sample_pdf)
    assert d.is_unconverted()


def test_mark_as_safe(sample_pdf: str) -> None:
    d = Document(sample_pdf)
    d.mark_as_safe()
    assert d.is_safe()
    assert not d.is_failed()
    assert not d.is_unconverted()


def test_mark_as_converting(sample_pdf: str) -> None:
    d = Document(sample_pdf)
    d.mark_as_converting()
    assert d.is_converting()


def test_mark_as_failed(sample_pdf: str) -> None:
    d = Document(sample_pdf)
    d.mark_as_failed()
    assert d.is_failed()
    assert not d.is_safe()
    assert not d.is_unconverted()


def test_init_with_data(sample_pdf: str) -> None:
    """Document can be constructed with raw bytes of data."""
    d = Document(data=b"fake pdf content")
    assert d._data == b"fake pdf content"
    with pytest.raises(errors.NotSetInputFilenameException):
        _ = d.input_filename
    with pytest.raises(errors.NotSetOutputFilenameException):
        _ = d.output_filename

    # Providing both input_filename and data raises ValueError.
    with pytest.raises(ValueError, match="Cannot provide both"):
        Document(input_filename=sample_pdf, data=b"fake pdf content")


def test_open(sample_pdf: str) -> None:
    """Document.open() always returns a readable file handle."""
    payload = b"fake pdf content"
    d = Document(data=payload)
    with d.open() as f:
        assert f.read() == payload

    # Document.open() returns a readable file handle when input_filename is set.
    d = Document(sample_pdf)
    with d.open() as f:
        content = f.read()
        assert len(content) > 0


def test_str(sample_pdf: str) -> None:
    """str() of a document returns the proper representation."""
    d = Document(data=b"fake pdf content")
    assert str(d) == "<stdin>"

    d = Document(sample_pdf)
    assert str(d) == d.input_filename


def test_eq(sample_pdf: str) -> None:
    """A data-based document is never equal to a file-based document."""
    d1 = Document(data=b"content")
    d2 = Document(data=b"content")
    # Different ids (random), so they should NOT be equal
    assert d1 != d2

    d_file = Document(sample_pdf)
    assert d_file != d1

    # Two file-based documents pointing to the same file are equal.
    d_file2 = Document(sample_pdf)
    assert d_file == d_file2


def test_data_output_filename_set(tmp_path: Path) -> None:
    """Data-based document with output_filename works."""
    out = str(tmp_path / "safe.pdf")
    d = Document(data=b"content", output_filename=out)
    assert d.output_filename == os.path.abspath(out)


def test_is_dir_writable_and_validate_output_dir(tmp_path: Path) -> None:
    probe = tmp_path / "probe"
    probe.mkdir()
    assert Document.is_dir_writable(probe) and list(probe.iterdir()) == []
    (probe / "f").touch()
    for bad in (probe / "f", probe / "missing", ""):
        assert not Document.is_dir_writable(bad)
    with pytest.raises(errors.NonExistantOutputDirException):
        Document.validate_output_dir("")


def test_writability_probe_catches_acl_when_os_access_allows(
    sample_pdf: str, tmp_path: Path, mocker: MockerFixture
) -> None:
    mocker.patch("os.access", return_value=True)
    mocker.patch("tempfile.TemporaryFile", side_effect=PermissionError("Access denied"))
    with pytest.raises(
        errors.UnwriteableOutputDirException, match="destination folder"
    ):
        Document(sample_pdf, str(tmp_path / "safe.pdf"))
    doc = Document(sample_pdf)
    with pytest.raises(errors.UnwriteableOutputDirException):
        doc.set_output_dir(str(tmp_path))
    with pytest.raises(errors.UnwriteableArchiveDirException):
        doc.validate_default_archive_dir()


@pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific")
def test_validate_default_archive_dir_unwriteable_existing_subdir(
    tmp_path: Path,
) -> None:
    doc_path = tmp_path / "doc.pdf"
    doc_path.touch()
    archive_dir = tmp_path / ARCHIVE_SUBDIR
    archive_dir.mkdir()
    os.chmod(archive_dir, 0o500)
    try:
        with pytest.raises(errors.UnwriteableArchiveDirException):
            Document(str(doc_path)).validate_default_archive_dir()
    finally:
        os.chmod(archive_dir, 0o700)


@pytest.mark.parametrize(
    "exc", [PermissionError(errno.EACCES, ""), OSError(errno.EROFS, "")]
)
def test_write_and_archive_errors_are_actionable(
    tmp_path: Path, mocker: MockerFixture, exc: OSError
) -> None:
    doc_path = tmp_path / "doc.pdf"
    doc_path.write_bytes(b"%PDF")
    doc = Document(str(doc_path))
    mocker.patch("builtins.open", side_effect=exc)
    with pytest.raises(errors.UnwriteableOutputDirException):
        doc.write(b"%PDF")
    mocker.patch.object(Path, "mkdir", side_effect=exc)
    with pytest.raises(errors.UnwriteableArchiveDirException):
        doc.archive()


@pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific")
def test_convert_to_readonly_dir_reports_actionable_error(readonly_doc: Path) -> None:
    doc = Document(str(readonly_doc))
    errs: list[str] = []
    Dummy().convert(
        doc, None, lambda err, text, _pct: errs.append(text) if err else None
    )
    assert doc.is_failed()
    assert errs == [str(errors.UnwriteableOutputDirException())]

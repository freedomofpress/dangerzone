import logging
import sys

import click
from colorama import Back, Fore, Style

from . import args, errors, shutdown, startup
from .document import ARCHIVE_SUBDIR, SAFE_EXTENSION, Document
from .isolation_provider.container import Container
from .isolation_provider.dummy import Dummy
from .isolation_provider.qubes import Qubes, is_qubes_native_conversion
from .logic import DangerzoneCore
from .podman.errors import SSHKnownHostsError
from .settings import Settings
from .util import get_version


def print_header(s: str) -> None:
    click.echo("", err=True)
    click.echo(Style.BRIGHT + s, err=True)


def _initialize_documents(
    dangerzone: DangerzoneCore,
    filenames: list[str] | None,
    archive: bool,
    output_filename: str | None,
) -> None:
    """Create the Document objects based on the provided CLI arguments."""
    if not filenames:
        raise click.UsageError("Missing argument 'FILENAMES...'")

    if len(filenames) > 1:
        if args.STDIO_DESCRIPTOR in filenames:
            raise click.BadArgumentUsage(
                "Cannot mix input from stdin with other documents"
            )
        if output_filename:
            raise click.BadOptionUsage(
                option_name="--output-filename",
                message="--output-filename can only be used with one input file",
            )

    if filenames == [args.STDIO_DESCRIPTOR]:
        # We are reading a single document from stdin.
        if archive:
            raise click.UsageError("--archive cannot be used with input from stdin")
        if output_filename is None:
            raise click.UsageError(
                "No output file specified for the input from stdin.\n"
                "Use --output-filename <file> to write to a file, or "
                "--output-filename - to write to stdout."
            )
        # A data-based document with no output filename is written to stdout,
        # so treat '-' as "no output filename".
        if output_filename == args.STDIO_DESCRIPTOR:
            output_filename = None
        dangerzone.add_document(Document.from_stdin(output_filename))
        return

    if output_filename == args.STDIO_DESCRIPTOR:
        # We are writing a single file-based document to stdout.
        dangerzone.add_document(Document(filenames[0], stdout=True, archive=archive))
        return

    for filename in filenames:
        dangerzone.add_document(Document(filename, output_filename, archive=archive))


@click.command()
@click.option(
    "--output-filename",
    "-o",
    callback=args.validate_output_filename,
    help=(
        f"Output filename for the safe PDF. Default is the input filename with"
        f" '{SAFE_EXTENSION}' appended. Alternatively, use '{args.STDIO_DESCRIPTOR}' to"
        " write the safe PDF to standard output."
    ),
)
@click.option("--ocr-lang", help="Language to OCR, defaults to none")
@click.option(
    "--archive",
    "archive",
    flag_value=True,
    help=f"Archives the unsafe version in a subdirectory named '{ARCHIVE_SUBDIR}'",
)
@click.option(
    "--unsafe-dummy-conversion", "dummy_conversion", flag_value=True, hidden=True
)
@click.argument(
    "filenames",
    required=False,
    nargs=-1,
    type=click.UNPROCESSED,
    callback=args.validate_input_filenames,
)
@click.option(
    "--debug",
    "debug",
    flag_value=True,
    help="Run Dangerzone in debug mode, to get logs from gVisor.",
)
@click.option(
    "--set-container-runtime",
    required=False,
    help=(
        "The name or full path of the container runtime you want Dangerzone to use."
        " You can specify the value 'default' if you want to take back your choice, and"
        " let Dangerzone use the default runtime for this OS"
    ),
)
@click.option(
    "--linger",
    flag_value=True,
    help=(
        "Do not stop the Podman machine VM that Dangerzone uses to run containers,"
        " after the conversions have completed. This is useful if you want to run"
        " multiple conversions in a row, since the startup of the VM takes some time."
        " If you choose to let the Podman machine linger, you will need to stop it"
        " manually with `dangerzone-machine stop`. This option affects only"
        " Windows/macOS platforms."
    ),
)
@click.version_option(version=get_version(), message="%(version)s")
@errors.handle_document_errors
def run(
    output_filename: str | None,
    ocr_lang: str | None,
    filenames: list[str] | None,
    archive: bool,
    dummy_conversion: bool,
    debug: bool,
    set_container_runtime: str | None = None,
    linger: bool = False,
) -> None:
    """Convert potentially dangerous documents to safe PDFs.

    Documents are converted inside a sandbox, so that any embedded threats
    are neutralized. You can also use OCR to add a searchable text layer
    to the safe PDF, via the --ocr-lang option.

    Pass one or more file paths as arguments, or use '-' to read a document from
    standard input. For single-document conversions, you can write the safe PDF to a
    file with '-o <file>', or to standard output with '-o -'.

    Examples:

    \b
        dangerzone-cli evidence.odt                  # convert to 'evidence-safe.pdf'
        dangerzone-cli doc1.pdf doc2.docx            # convert to 'doc1-safe.pdf' and 'doc2-safe.pdf'
        dangerzone-cli --archive report.docx         # convert to 'report-safe.pdf' and move the original under './unsafe/'
        dangerzone-cli --ocr-lang eng scan.pdf       # add a searchable text layer in English
        dangerzone-cli -o out.pdf in.pdf             # write to 'out.pdf'
        dangerzone-cli -o - in.pdf > out.pdf         # write to stdout and pipe to 'out.pdf'
        dangerzone-cli - -o out.pdf < in.pdf         # read from stdin and write to 'out.pdf'
        dangerzone-cli - -o - < in.pdf > out.pdf     # read from stdin, write to stdout and pipe to 'out.pdf'
    """  # noqa: D301
    setup_logging()
    display_banner()
    settings = Settings(debug=debug)
    if set_container_runtime:
        if set_container_runtime == "default":
            settings.unset_custom_runtime()
            click.echo(
                "Instructed Dangerzone to use the default container runtime for this OS",
                err=True,
            )
        else:
            container_runtime = settings.set_custom_runtime(
                set_container_runtime, autosave=True
            )
            click.echo(
                f"Set the settings container_runtime to {container_runtime}", err=True
            )
        sys.exit(0)

    if getattr(sys, "dangerzone_dev", False) and dummy_conversion:
        dangerzone = DangerzoneCore(Dummy())
    elif is_qubes_native_conversion():
        dangerzone = DangerzoneCore(Qubes())
    else:
        dangerzone = DangerzoneCore(Container(debug=debug))

    _initialize_documents(dangerzone, filenames, archive, output_filename)

    # Validate OCR language
    if ocr_lang:
        valid = False
        for lang in dangerzone.ocr_languages:
            if dangerzone.ocr_languages[lang] == ocr_lang:
                valid = True
                break
        if not valid:
            click.echo("Invalid OCR language code. Valid language codes:", err=True)
            for lang in dangerzone.ocr_languages:
                click.echo(f"{dangerzone.ocr_languages[lang]}: {lang}", err=True)
            sys.exit(1)

    tasks = []
    if dangerzone.isolation_provider.requires_install():
        tasks = [
            startup.WSLInstallTask(),
            startup.MachineStopOthersTask(),
            startup.MachineInitTask(),
            startup.MachineStartTask(),
            startup.UpdateCheckTask(),
            startup.ContainerInstallTask(),
        ]

    try:
        try:
            startup.StartupLogic(tasks=tasks).run()
        except errors.UpdaterDisabledNoContainer:
            click.echo(
                "\n"
                + Fore.RED
                + Style.BRIGHT
                + "No container image found."
                + Style.RESET_ALL
                + " Please initialize Dangerzone by running:\n\n"
                "    dangerzone-image upgrade\n",
                err=True,
            )
            sys.exit(1)
        except SSHKnownHostsError as e:
            raise click.ClickException(str(e)) from e
        print_header("Converting document(s) to safe PDF")
        dangerzone.convert_documents(ocr_lang)
    finally:
        if dangerzone.isolation_provider.requires_install() and not linger:
            task_container_stop = shutdown.ContainerStopTask()
            task_machine_stop = shutdown.MachineStopTask()
            tasks = [task_container_stop, task_machine_stop]
            shutdown.ShutdownLogic(tasks=tasks).run()

    documents_safe = dangerzone.get_safe_documents()
    documents_failed = dangerzone.get_failed_documents()

    if documents_safe != []:
        if len(documents_safe) == 1 and documents_safe[0].writes_to_stdout:
            print_header("Safe PDF written successfully to stdout")
        else:
            print_header("Safe PDF(s) created successfully")
            for document in documents_safe:
                click.echo(document.sanitized_output_filename, err=True)

        if archive:
            print_header(
                f"Unsafe (original) documents moved to '{ARCHIVE_SUBDIR}' subdirectory"
            )

    if documents_failed != []:
        print_header("Failed to convert document(s)")
        for document in documents_failed:
            click.echo(str(document), err=True)
        sys.exit(1)
    sys.exit(0)


args.override_parser_and_check_suspicious_options(run)


def setup_logging() -> None:
    class EndUserLoggingFormatter(logging.Formatter):
        """Prefixes any non-INFO log line with the log level"""

        def format(self, record: logging.LogRecord) -> str:
            if record.levelno == logging.INFO:
                # Bypass formatter: print line directly
                return record.getMessage()
            else:
                return super().format(record)

    if getattr(sys, "dangerzone_dev", False):
        fmt = "[%(levelname)-5s] %(message)s"
        logging.basicConfig(level=logging.DEBUG, format=fmt)
    else:
        # prefix non-INFO log lines with the respective log type
        fmt = "%(levelname)s %(message)s"
        formatter = EndUserLoggingFormatter(fmt=fmt)
        ch = logging.StreamHandler()
        ch.setFormatter(formatter)
        logger = logging.getLogger()
        logger.setLevel(logging.INFO)
        logger.addHandler(ch)


def display_banner() -> None:
    """
    Raw ASCII art example:
    ╭──────────────────────────╮
    │           ▄██▄           │
    │          ██████          │
    │         ███▀▀▀██         │
    │        ███   ████        │
    │       ███   ██████       │
    │      ███   ▀▀▀▀████      │
    │     ███████  ▄██████     │
    │    ███████ ▄█████████    │
    │   ████████████████████   │
    │    ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀    │
    │                          │
    │    Dangerzone v0.1.5     │
    │ https://dangerzone.rocks │
    ╰──────────────────────────╯
    """

    print(
        Back.BLACK + Fore.YELLOW + Style.DIM + "╭──────────────────────────╮",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "           ▄██▄           "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "          ██████          "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "         ███▀▀▀██         "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "        ███   ████        "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "       ███   ██████       "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "      ███   ▀▀▀▀████      "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "     ███████  ▄██████     "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "    ███████ ▄█████████    "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "   ████████████████████   "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Fore.LIGHTYELLOW_EX
        + Style.NORMAL
        + "    ▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀    "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK + Fore.YELLOW + Style.DIM + "│                          │",
        file=sys.stderr,
    )
    left_spaces = (15 - len(get_version()) - 1) // 2
    right_spaces = left_spaces
    if left_spaces + len(get_version()) + 1 + right_spaces < 15:
        right_spaces += 1
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Style.RESET_ALL
        + Back.BLACK
        + Fore.LIGHTWHITE_EX
        + Style.BRIGHT
        + f"{' ' * left_spaces}Dangerzone v{get_version()}{' ' * right_spaces}"
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "│"
        + Style.RESET_ALL
        + Back.BLACK
        + Fore.LIGHTWHITE_EX
        + " https://dangerzone.rocks "
        + Fore.YELLOW
        + Style.DIM
        + "│",
        file=sys.stderr,
    )
    print(
        Back.BLACK
        + Fore.YELLOW
        + Style.DIM
        + "╰──────────────────────────╯"
        + Style.RESET_ALL,
        file=sys.stderr,
    )

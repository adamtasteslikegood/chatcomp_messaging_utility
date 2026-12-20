from __future__ import annotations

__all__ = [
    "MessageHistory",
    "MessageHistoryManager",
    "fail_open",
    "fail_open_wrapper",
    "logger",
]


import argparse
from collections.abc import Iterable
from functools import wraps
import inspect
import json
import logging
import os
import sys
import traceback
from typing import Annotated, Any

import uvicorn
from fastapi import APIRouter, FastAPI, File, UploadFile
from starlette.responses import JSONResponse


def _resolve_log_level(level_name: str | None) -> int:
    if not level_name:
        return logging.INFO
    return getattr(logging, level_name.upper(), logging.INFO)


logger = logging.getLogger(__name__)
logger.setLevel(_resolve_log_level(os.environ.get("LOG_LEVEL", "INFO")))
logger.propagate = False
formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
if logger.handlers:
    logger.handlers[0].setFormatter(formatter)
else:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(formatter)
    logger.addHandler(handler)

DEFAULT_LOG_FILE = "message_history.log"
_raw_log_file = os.environ.get("LOG_FILE")
if _raw_log_file is None:
    _log_file: str | None = DEFAULT_LOG_FILE
elif _raw_log_file.strip().lower() in {"", "none", "false", "off", "0"}:
    _log_file = None
else:
    _log_file = _raw_log_file.strip()

if _log_file and not any(isinstance(h, logging.FileHandler) for h in logger.handlers):
    try:
        _log_parent = os.path.dirname(_log_file)
        if _log_parent:
            os.makedirs(_log_parent, exist_ok=True)
        _file_handler = logging.FileHandler(_log_file, encoding="utf-8")
        _file_handler.setFormatter(formatter)
        logger.addHandler(_file_handler)
    except OSError as _log_err:
        print(f"Warning: could not attach log file '{_log_file}': {_log_err}", file=sys.stderr)

# Alias so existing `log.error(...)` / `log.info(...)` calls use the module logger
log = logger


### Fail Open: If a module is not available, use a default implementation
#  Also if a class method is either not available or fails, use a default implementation
#  Or print Exception as e and Traceback as tb as tb.print_exc() or str(e) to stderr and
#  allow the program to continue
def fail_open(
    e: Exception,
    tb: Any = None,
    *,
    context: str = "",
    default: Any = None,
) -> Any:
    """Log an exception and traceback to stderr/logger and fail open by returning `default`."""
    try:
        if tb is None:
            formatted_tb = "".join(traceback.format_exception(type(e), e, e.__traceback__)).strip()
        elif isinstance(tb, str):
            formatted_tb = tb.strip()
        else:
            formatted_tb = "".join(traceback.format_exception(type(e), e, tb)).strip()

        prefix = f"[{context}] " if context else ""
        message = f"{prefix}Fail-open caught {type(e).__name__}: {e}"
        if formatted_tb and formatted_tb != "NoneType: None":
            message = f"{message}\n{formatted_tb}"

        if logger.handlers:
            logger.error(message)
        else:
            print(message, file=sys.stderr)
    except Exception as inner_err:  # noqa: BLE001
        print(f"fail_open internal logging error: {inner_err} (original: {e})", file=sys.stderr)
    return default


def fail_open_wrapper(
    target: Any = None,
    tb: Any = None,
    *,
    context: str = "",
    default: Any = None,
) -> Any:
    """Fail-open error handler usable both directly (`fail_open_wrapper(exc, tb)`)
    and as a sync/async decorator (`@fail_open_wrapper` or `@fail_open_wrapper(default=...)`).
    """
    if isinstance(target, Exception):
        return fail_open(target, tb, context=context, default=default)

    def _decorate(func):
        func_context = context or getattr(func, "__qualname__", getattr(func, "__name__", "callable"))
        if inspect.iscoroutinefunction(func):
            @wraps(func)
            async def _async_wrapped(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:  # noqa: BLE001
                    return fail_open(exc, traceback.format_exc(), context=func_context, default=default)

            return _async_wrapped

        @wraps(func)
        def _sync_wrapped(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                return fail_open(exc, traceback.format_exc(), context=func_context, default=default)

        return _sync_wrapped

    if callable(target):
        return _decorate(target)
    return _decorate


async def ExceptionHandler(request: Any, exc: Exception) -> JSONResponse:
    """FastAPI/Starlette exception handler that logs via fail_open and returns a 500 JSON response."""
    fail_open(exc, context=f"HTTP {getattr(request, 'url', '')}")
    return JSONResponse(status_code=500, content={"detail": str(exc)})


app = FastAPI()
app.add_exception_handler(Exception, ExceptionHandler)


@app.get("/")
def read_root():
    return {"Hello": "World"}


router = APIRouter()

# Allowed types for arguments and kwargs and methods
#
ALLOWED_TYPES = (int, float, str, bool, list, dict, tuple, None)

@router.post("/files/", summary="Upload a file")
async def create_upload_file(
    file: Annotated[UploadFile, File(description="A file read as UploadFile")],
):
    """Handles file uploads and returns file metadata."""
    # For larger files, consider streaming the contents to disk.
    # contents = await file.read()
    return {"filename": file.filename, "content_type": file.content_type}


class MessageHistory:
    def __init__(self, system_prompt: str | None = None):
        if system_prompt is not None:
            self.history = [{"role": "system", "content": system_prompt}]
        else:
            self.history = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant, specializing in coding.",
                }
            ]

    def add_message(self, role: str, content: str):
        self.history.append({"role": role, "content": content})

    def get_history(self) -> list[dict[str, str]]:
        return self.history

    def clear_history(self):
        self.history = []

    def get_last_message(self) -> dict[str, str] | None:
        return self.history[-1] if self.history else None

    def __getitem__(self, index):
        return self.get_message_by_index(index)

    def __index__(self, item):
        return self.history.index(item)

    def get_message_count(self) -> int:
        return len(self.history)

    def __len__(self) -> int:
        return self.get_message_count()

    def __delitem__(self, msg):
        if msg in self.history:
            self.history.remove(msg)
        else:
            raise IndexError("Message not found")

    def get_messages(self) -> list[dict[str, str]]:
        return self.history

    def get_messages_by_role(self, role: str) -> list[dict[str, str]]:
        return [msg for msg in self.history if msg["role"] == role]

    def get_message_by_index(self, index: int) -> dict[str, str] | None:
        return self.history[index] if 0 <= index < len(self.history) else None

    def remove_message_by_index(self, index: int) -> bool:
        if 0 <= index < len(self.history):
            self.history.pop(index)
            return True
        return False

    def get_system_message(self) -> dict[str, str] | None:
        return self.get_messages_by_role("system")[0] if self.get_messages_by_role("system") else None

    def set_system_message(self, content: str) -> None:
        for msg in self.get_messages_by_role("system"):
            self.__delitem__(msg)
        self.history.insert(0, {"role": "system", "content": content})

    def debug_print(self):
        print(self.history)
        print(f"Message count: {self.get_message_count()}")
        return self.history, self.get_message_count()

    def __call__(self, *args: Any, **kwds: Any) -> Any:
        if args or kwds:
            if len(args) == 1:
                if isinstance(args[0], (list, tuple)):
                    args = args[0]
                elif isinstance(args[0], str):
                    args = [args[0]]
                else:
                    args = [str(args[0])]
            for arg in args:
                try:
                    self.add_message(*arg)
                except TypeError:
                    continue
            for key, value in kwds.items():
                try:
                    self.add_message(key, value)
                except TypeError:
                    continue
        return self.history

    def __str__(self) -> str:
        return str(self.history)

    def __repr__(self) -> str:
        return str(
            f"{[f'role: {message['role']}, content: {message['content']}' for message in self.history]}"
        )



    def __setitem__(self, index, value):
        if 0 <= index < len(self.history):
            self.history[index] = value
        else:
            raise IndexError("Index out of range")


    def __contains__(self, item):
        return item in self.history

    def __del__(self):
        self.history.clear()

    def __iter__(self):
        return iter(self.history)

    def __popitem__(self, index):
        if 0 <= index < len(self.history):
            return self.history.pop(index)
        else:
            raise IndexError("Index out of range")

    def __add__(self, other):
        if isinstance(other, MessageHistory):
            self.history.extend(other.history)
        elif isinstance(other, dict):
            self.history.append(other)
        else:
            raise TypeError("Unsupported type for addition")
        return self

    def __radd__(self, other):
        return self.__add__(other)

    def __mul__(self, other):
        if isinstance(other, int):
            return MessageHistory(self.history * other)
        else:
            raise TypeError("Unsupported type for multiplication")

    def __rmul__(self, other):
        return self.__mul__(other)

    def __instancecheck__(self, instance: Any, /) -> bool:
        return isinstance(instance, MessageHistory)

    def __init_subclass__(cls) -> None:
        return super().__init_subclass__()

    def __format__(self, format_spec: str, /) -> str:
        return super().__format__(format_spec)

    def __getattribute__(self, name: str, /) -> Any:
        return super().__getattribute__(name)

    def __dir__(self) -> Iterable[str]:
        return super().__dir__()

    def __delattr__(self, name: str, /) -> None:
        return super().__delattr__(name)


    def log_message(self, message: Any) -> None:
        logger.info("Message: %s", message)

    def log_messages(self) -> None:
        messages = self.get_messages()
        logger.info("Logging %d message(s) in history:", len(messages))
        for idx, msg in enumerate(messages):
            logger.info("[%d] %s", idx, msg)

    def count_messages(self) -> int:
        return self.get_message_count()

    def log_error(self, message: str) -> None:
        logger.error(message)

    def log_info(self, message: str) -> None:
        logger.info(message)

    def log_exception(self, message: str) -> None:
        logger.exception(message)

    def log_warning(self, message: str) -> None:
        logger.warning(message)

    def log_debug(self, message: str) -> None:
        logger.debug(message)

    def log_critical(self, message: str) -> None:
        logger.critical(message)

# Helper functions for dealing with arguments and kwargsr
## Constants
# Allowed functions for parsing args and kwargs
# from fastapi import FastAPI

app = FastAPI()


ALLOWED_FUNCTIONS = [globals()[name] for name in globals() if callable(globals()[name])]

def _check_parse_args(func, args, kwargs) -> bool | int:
    """Checks and handles errors, helper for parse_args function."""
    try:
        eval_func = eval(f"lambda *args, **kwargs: {func.__name__}(*args, **kwargs)")
        result = True

    except TypeError as e:
        logging.getLogger().error(f"TypeError: {e}")
        result = False

    return result

def _parse_args(func, args, kwargs) -> tuple:
    """
    Helper function for arg_parse(args, kwargs) Parses args and kwargs for a given function.
    Checks if the function is allowed and raises TypeError if not.
    Checks if the func can be called with the given args and kwargs.
    Raises TypeError if not.
    Checks if the args and kwargs are of the correct type.
    Returns True if the args and kwargs are of the correct type, False otherwise.
    Returns a tuple of (False, error) if the args and kwargs are not of the correct type.
    Returns a tuple of (args, kwargs) if the args and kwargs are of the correct type and the function is allowed, and there are no other errors.
    Logs the error and to stderr. Program continues.
    """
    # Check if the function is allowed and raise TypeError if not. Logs the error and to stderr. Program continues.
    error = None
    if func not in ALLOWED_FUNCTIONS:
        error = f"Function {func.__name__} is not allowed"
        return (False, error)
    if not _check_parse_args(func, args, kwargs):
        error = f"Invalid arguments for {func.__name__}"
        return (False, error)
    else:
        for arg in args:
            if not isinstance(arg, ALLOWED_TYPES):
                error = f"Invalid type for argument {arg}"
                return (False, error)
                continue
        for key, value in kwargs.items():
            if not isinstance(value, ALLOWED_TYPES):
                error = f"Invalid type for keyword argument {key}"
                return (False, error)
                continue
        return (args, kwargs)
    return (False, error)

def arg_parser(func, args, kwargs) -> tuple:
    """
    Parses the arguments for the given function and returns a tuple of (args, kwargs) if valid, or (False, error) if invalid.

    Returns:
        tuple: A tuple of (args, kwargs) if valid, or (False, error) if invalid.
    """
    parsed_args, kwargs = _parse_args(func, args, kwargs)
    if not parsed_args:
        return (False, error)
    parser = argparse.ArgumentParser()
    for arg in func.__annotations__:
        parser.add_argument(arg)
    parsed_args = parser.parse_args(args)
    for key, value in kwargs.items():
        setattr(parsed_args, key, value)
    return (parsed_args, kwargs)


"""
Extends MessageHistory to provide functionality for exporting and managing message history.
        Save history to a file or database.
        Load history from a file or database.
        Clear history.
        Debug print history.
        Log history.
"""
class MessageHistoryManager(MessageHistory):
    def __init__(self, message_history: MessageHistory | None = None):
        self.message_history = message_history if message_history is not None else MessageHistory()
        self.file_extension = ".json"
        self.filename = None

    @property
    def history(self) -> list[dict[str, str]]:
        return self.message_history.history

    @history.setter
    def history(self, value: list[dict[str, str]]) -> None:
        self.message_history.history = value

    def __del__(self):
        # Do not clear the underlying MessageHistory when manager is garbage collected
        pass

    # Helper methods
    def _export_history_(self):
        return self.message_history.get_history()

    def _import_history_(self, history):
        self.message_history.history = history
        return self

    def _clear_history_(self):
        self.message_history.clear_history()
        return self

    def _debug_print_(self):
        self.message_history.debug_print()
        return self

    def _get_last_message_(self):
        return self.message_history.get_last_message()

    def _get_message_count_(self):
        return self.message_history.get_message_count()

    def _get_message_by_index_(self, index):
        return self.message_history.get_message_by_index(index)

    def _remove_message_by_index_(self, index):
        return self.message_history.remove_message_by_index(index)

    def _get_messages_by_role_(self, role):
        return self.message_history.get_messages_by_role(role)

    def _get_system_message_(self):
        return self.message_history.get_system_message()

    def _set_system_message_(self, content):
        return self.message_history.set_system_message(content)

    # File operations
    #
    # Set the filename for the output file
    VALID_FILE_EXTENSIONS = [".json", ".csv", ".txt", ".markdown", ".md", ".tsv", ".jsonl", ".html", ".rich text"]
    def _set_file_extension_(self, file_extension):
        if file_extension not in self.VALID_FILE_EXTENSIONS:
            log.error(f"Invalid file extension: {file_extension}. Valid extensions are: {', '.join(self.VALID_FILE_EXTENSIONS)}")
            self.write_error(f"Invalid file extension: {file_extension}. Valid extensions are: {', '.join(self.VALID_FILE_EXTENSIONS)}")
            self.write_output(f"Invalid file extension: {file_extension}. Valid extensions are: {', '.join(self.VALID_FILE_EXTENSIONS)}")
            return self
        self.file_extension = file_extension
        return self

    def _get_file_extension_(self):
        return self.file_extension

    def _set_filename_(self, filename):
        if len(filename.split('.')) > 1:
            self._set_file_extension_(filename.split('.')[-1])
        self.filename = filename
        return self

    def _get_filename_(self):
        return self.filename

    # Save the history to a file in JSON message format
    def _save_history_to_file_(self, file_path: str):
        parent_dir = os.path.dirname(file_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(self.message_history.get_history(), f, indent=2, ensure_ascii=False)
        logger.info("Saved %d message(s) to %s", self.count_messages(), file_path)
        return self

    def save_messages_to_file(self, file_path: str = "messages.json"):
        """Public alias to save the managed message history as JSON."""
        return self._save_history_to_file_(file_path)

    # Load the history from a file in JSON format
    def _load_history_from_file_(self, file_path: str):
        with open(file_path, "r", encoding="utf-8") as f:
            self.message_history.history = json.load(f)
        return self

    def _set_output_file_(self, file_path):
        if self.__getfilename__():
            self.save_path_full = "/".join([self.save_path, file_path.rstrip('/')])
        else:
            if file_path.endswith('/'):
               self.save_path_full = file_path + "message_history" + self.file_extension
            else:
                self._set_file_extension_(file_path.split('/')[:-1].split('.')[-1])
                self.save_path_full = "/".join(file_path.split('/')[:-1]) + "/message_history" + self.file_extension
        return self

    def _get_output_file_(self):
        return self.save_path_full

    def ___(self):
        return self

    # Write error message to stderr
    def _write_error_(self, text):
        print(text, file=sys.stderr)

    # Write text to file and stdout
    def _write_output_(self, text, output_file=None):
        if output_file is None:
            output_file = self._get_output_file_()
        if output_file is not None:
            try:
                with open(output_file, 'w') as f:
                    f.write(text)
            except Exception as e:
                print(f"Error writing to file: {e}")
        print(text)
        return self

    # Methods for Exporting:

    def export_history(self, args, file_path=None, kwargs=None):
        __annotations__ = {"args": "tuple", "kwargs": "dict", "file_path": "str", "valid_positions": ["self", "filename", "format"], "keyword_args": [{"format": "str", "default": "json", "description": "See export_format options"}, {"export_format": "str", "default": "json", "options": ["json", "csv", "txt", "markdown", "md", "tsv", "jsonl", "html", "rich text"], "description": "The format to export the history in. Note: some formats may not be supported. JSON is the default. Markdown is the safe option. Supported formats: json, csv, txt, markdown, md, tsv, jsonl, html, rich text"}]}
        arg_parser = arg_parser(self.export_history, args, kwargs)
        args, kwargs = arg_parser
        args = args[0]
        save_path = file_path
        if not os.isdir(save_path):
            # logs error and creates directory
            try:
                os.makedirs(save_path)
            except FileNotFoundError:
                # logs error and creates directory
                log.error(f"{save_path} is not a directory")
            except Exception as e:
                # logs error
                log.error(e)
            else:
                # logs success
                log.info(f"Directory {save_path} created")
        if self.filename:
            file_path = "/".join([save_path.rstrip("/"), self.filename])
        if file_path:
            self._save_history_to_file_(file_path)
        return self.message_history.get_history()

    def _get_status(self) -> tuple:
        is_initialized = self.message_history is not None
        history_loaded = self.message_history.get_history() is not None
        all_messages_valid = all(isinstance(msg, dict) for msg in self.message_history.get_history())
        # READY chekcs that this code is running in an active process using built-in/standard library values
        is_ready = all_messages_valid and globals()["__name__"] == "__main__"
        return is_initialized, history_loaded, all_messages_valid, is_ready
    # Magic methods

    def output_status(self):
        is_initialized, history_loaded, all_messages_valid, is_ready = self._get_status()
        for var, name, msg in zip([is_initialized, history_loaded, all_messages_valid, is_ready], ["initialized", "history_loaded", "all_messages_valid", "is_ready"], ['OK', 'YES', 'YES', 'READY']):
            color = 'Green' if var else 'Red'
            print(f"{name}={['OK' if var else 'N/A'][0]} color={color}")
        print()


    # Only run the main block if this module is being run as a standalone script
    # If this module is imported, the main block will not be executed
if __name__ == "__main__":
    """
    This module is not intended to be used as a standalone script, except for debugging and testing purposes. This main block prompts the user to enter a file path and loads the message history from the file.
    The file path can be provided as a command line argument.
    The block then runs a loop with choices for the user to interact with the message history, using the MessageHistory class, and the MessageHistoryManager class.
    Logging is enabled by default and logs messages to the console, and errors to stderr. The default log file is {same_path_as_the_input_file}/   message_history.log.
            Log level is set to INFO by default.
            The log level can be changed using the LOG_LEVEL environment variable, or set as a command line argument.
            The four (4) possible command line arguments are:
                FILE: The path to the input file containing the message history.
                LOG_LEVEL: The log level to use (DEBUG, INFO, WARNING, ERROR, CRITICAL).
                LOG_FILE: The path to the log file to use.
                OUTPUT_FILE: The path to the output file to save the message history.
            The log level can be set to DEBUG, INFO, WARNING, ERROR, or CRITICAL.
            The log file path can be set to a custom path using the LOG_FILE environment variable, or set as a command line argument.
            The logging is done using the standard logging module from the Python standard library.
            The OUTPUT_FILE argument is optional, and if not provided, the message history will not be saved to a file.
            MessageHistory is based on the openai-python library, and the chat completions API standard. Messages are in the format of OpenAI's chat completions messages objects. openai-python library openai.ChatCompletionMessageObject. Format: {"role": "user", "content": ""}
            MessageHistory is list[dict{"role": str, "content": str}]
            The expected formats are JSON or a text file containing an array of message objects. messages: {
                        [
                            {
                                "role": "user",
                                "content": ""
                            },
                            {
                                "role": "",
                                "content": ""
                            },
                            ...
                        ]
                    }
            The only other supported input file format is JSON lines, with each line containing a message object with "role" and "content" fields.
            Parameters Precedence: command line arguments > environment variables > default values
    """
    # Parse command line arguments
    import argparse

    # Add .env file support
    from dotenv import load_dotenv

    load_dotenv()

    arg_parser = argparse.ArgumentParser()

    arg_parser.add_argument("input_file", help="Path to the input file")
    arg_parser.add_argument("--output-file", help="Path to the output file")
    arg_parser.add_argument("--log-level", help="Log level", default="info")

    args = arg_parser.parse_args()

    # If there are no command line arguments, skip the rest of the parsing logic and jump to the user input for the input file and set the log level and log file to default values.
    if not args.input_file:
        args.input_file = input("Enter path to input file: ")
        args.log_level = "info"
        args.output_file = input("Enter path to output file: ")

    if not args.input_file:
        raise ValueError("Input file must be specified")


    # Try loading messages from input file, if the file is the output from a previous run the format will be JSON and the history will be loaded from the file using the load_history_from_file method.
    message_history = MessageHistory()

    manager = MessageHistoryManager(message_history)

    try:
        manager.load_history_from_file(args.input_file)
    except:
        with fileinput.input(files=args.input_file) as f:
            for line in f:
                manager.add_message("user", line.strip())
        manager.debug_print()
        if args.output_file:
            manager.write_output()
            manager.save_history_to_file(args.output_file)

            manager._write_error_("Error: output file must be specified when loading from file")

    # Check if the remaining positional arguments are present, and if not check the environment variables for the log file and log level. If neither are present, set the log level to "info" and the log file to "message_history.log".
    if not args.log_file:
        args.log_file = os.environ.get("LOG_FILE", "message_history.log")
    if not args.log_level:
        args.log_level = os.environ.get("LOG_LEVEL", "info")

    """
    # ####################################################################### #
    #### ***NOTE: .env replace any env var exported from the shell***       ###
    ##      if these are set in the .env file and exported since the dotenv  ##
    ##       package is used and already loaded the environment variables    ##
    ##       from the file. The .env values will have replaced any env var   ##
    ##       exported from the shell***                                      ##
    # ####################################################################### #
    """

    # Print a message to the console with the configuration at this point
    print(f"log_file: {args.log_file}, log_level: {args.log_level}")
    print(f"Current working directory: {os.getcwd()}")
    print(f"File loaded: {args.input_file}")
    print(f"Input file loaded [Status: {manager.get_status()}]")
    print(f"Output file: {args.output_file}")
    print()

    # Main Menu for testing the class

    def parse_user_input(user_input):
        if user_input.lower() == 'exit':
            return 'exit'
        # split user input on " " or ", " for func, args, kwargs
        # the first split gives func and args, the second gives kwargs
        # the first value is the func, the second is the args, the rest are kwargs
        # then split kwargs on "=" for key-value pairs
        # Print a message with the expected format if the input is not parseable
        try:
            func, args, kwargs = user_input.split(" ", 1)
            kwargs = dict(pair.split("=") for pair in kwargs.split(", "))
            return func, args, kwargs
        except:
            print(f"Failed to parse input: {user_input}")
            return None, None, None

    while True:
        print("Main Menu:")
        print("Options: ")
        print(f"Manager annotations: {manager.__annotations__}")
        print(f"Manager methods: {[method for method in dir(manager) if callable(getattr(manager, method))]}")
        print(f"Manager attributes: {[attr for attr in dir(manager) if not callable(getattr(manager, attr))]}")
        print()
        print(f"MessageHistory Methods: {[method for method in dir(manager.message_history) if callable(getattr(manager.message_history, method))]}")
        print(f"Manager state: {manager.__dict__}")

        user_input = input("Enter a command: ")
        if user_input.lower() == 'exit':
            break
        # Parse the user input and load a tuple with func, args, kwargs
        try:
            func, args, kwargs = parse_user_input(user_input)
            if func is None or args is None or kwargs is None:
                print(f"Failed to parse input: {user_input}")
                print("Help: Expected format: <func> <args> <kwargs>. Separate args and kwargs with spaces. Use quotes for string arguments. Use ',' to separate multiple args/kwargs. kwargs must be in the format 'key=value'. If a value contains a comma, use quotes around it. If you still have issues, ask google, siri or alexa: 'Order me Python for Everybody' Bill (too): Gates. enter exit to quit")
                continue


            result = func(*args, **kwargs)
            print(f"Result: {result}")
        except Exception as e:
            print(f"Error: {e}")
            print(f"Failed to execute command: {user_input}")
            continue


        manager.add_message(user_input)
        print(f"MessageHistory: {manager.message_history.get_messages()}")
    # Main loop for the program
    while True:
        user_input = input("Enter a message: ")
        if user_input.lower() == 'exit':
            break

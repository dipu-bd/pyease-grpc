# AGENTS.md

`pyease-grpc`: calls a gRPC or gRPC-Web service from Python with plain dictionaries, and without generated code.

## Commands

```bash
uv sync --all-groups
uv run ruff check pyease_grpc             # these three are what CI runs, on every Python
uv run ruff format --check pyease_grpc
uv run pytest
```

`tests/test_end_to_end.py` compiles real `.proto` files and calls a real server. The clients in `example/` need its Docker
server (`docker compose up --build` in that folder).

## Where things are (`pyease_grpc/`)

- `protobuf.py`: a service definition, from a `.proto` file, a string or JSON, and back to JSON (`save`)
- `rpc_session.py`: `request()` for gRPC-Web through `requests`, `call()` for native gRPC
- `rpc_response_web.py`, `rpc_response_native.py`, `rpc_trailer.py`: the answers, and the status as an exception
- `_protocol.py`: frames, the descriptor pool, and everything that differs between versions of protobuf
- `generator.py`: the `pyease-grpc` command, which writes the JSON of a `.proto` file

## Rules

- **Support Python 3.8 and protobuf 3.19 up to the newest.** Never raise either for convenience. What differs between versions
  of protobuf is handled in `_protocol.py` only, by trying the other name or option.
- **`grpcio-tools` is not a dependency.** Only reading a `.proto` needs it, so import it inside the function. Loading JSON must work
  without it.
- **All definitions share the default descriptor pool.** Register every file of a set before looking up a message, or references
  between files fail.
- `save()` parses the descriptor again after the pool has it, or custom options are lost.
- A service is found by its name without the package, so two with the same name in one set collide.
- A public name goes in `__all__` of `__init__.py`. `README.md` is the page on PyPI, so its links are absolute.

## Commits and releases

- **Never commit or push unless the user asks for it in that moment.** Draft the message instead: an imperative subject without a
  type prefix, no AI attribution.
- The version is `__version__` in `pyease_grpc/__init__.py`. After that commit, `python release_tags.py push` pushes the tag, which
  releases to GitHub and PyPI.

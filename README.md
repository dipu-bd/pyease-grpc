# pyease-grpc

[![Lint](https://github.com/dipu-bd/pyease-grpc/actions/workflows/lint.yml/badge.svg)](https://github.com/dipu-bd/pyease-grpc/actions/workflows/lint.yml)
[![Release](https://github.com/dipu-bd/pyease-grpc/actions/workflows/release.yml/badge.svg)](https://github.com/dipu-bd/pyease-grpc/actions/workflows/release.yml)
[![PyPI version](https://img.shields.io/pypi/v/pyease-grpc.svg?logo=python)](https://pypi.org/project/pyease-grpc)
[![Python version](https://img.shields.io/pypi/pyversions/pyease-grpc.svg)](https://pypi.org/project/pyease-grpc)
[![GitHub License](https://img.shields.io/github/license/dipu-bd/pyease-grpc)](https://github.com/dipu-bd/pyease-grpc/blob/master/LICENSE)
[![Downloads](https://pepy.tech/badge/pyease-grpc/month)](https://pepy.tech/project/pyease-grpc)

Call gRPC and gRPC-Web services from Python with an interface like `requests`. Load a `.proto` file, send a `dict`, and get a `dict` back. You don't need to generate any stubs.

```py
from pyease_grpc import RpcSession

session = RpcSession.from_file("example/server/abc.proto")
response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/SayHello",
    {"name": "world"},
)
print(response.single["reply"])  # Hello, world!
```

- **gRPC-Web:** unary and server streaming calls, with the headers, cookies, proxies and TLS options of `requests`.
- **Native gRPC:** unary, server streaming, client streaming and bidirectional streaming calls.
- **Service definitions:** from a `.proto` file, a string, or a JSON file made ahead of time.

New to gRPC? Read the [introduction to gRPC](https://grpc.io/docs/what-is-grpc/introduction/) first.

## Installation

```
pip install pyease-grpc grpcio-tools
```

`grpcio-tools` is needed only to read `.proto` files. If your program loads a [JSON descriptor](#use-a-json-descriptor) instead, `pip install pyease-grpc` is enough.

## Load a service definition

The examples on this page use [`example/server/abc.proto`](https://github.com/dipu-bd/pyease-grpc/blob/master/example/server/abc.proto):

```proto
syntax = "proto3";

package pyease.sample.v1;

service Greeter {
  rpc SayHello (HelloRequest) returns (HelloResponse);
  rpc LotsOfReplies(HelloRequest) returns (stream HelloResponse);
  rpc LotsOfGreetings(stream HelloRequest) returns (HelloResponse);
  rpc BidiHello(stream HelloRequest) returns (stream HelloResponse);
}

message HelloRequest {
  string name = 1;
}

message HelloResponse {
  string reply = 1;
}
```

Create a session from the file:

```py
from pyease_grpc import RpcSession

session = RpcSession.from_file("example/server/abc.proto")
```

If the file imports others, list the folders to search. Include the folder of the file itself:

```py
session = RpcSession.from_file(
    "example/server/abc.proto",
    include_paths=["example/server", "example"],
)
```

To load a definition from a string, use `Protobuf.from_proto`:

```py
from pyease_grpc import Protobuf, RpcSession

protobuf = Protobuf.from_proto(
    """
    syntax = "proto3";
    package time.v1;
    service Clock { rpc Now (NowRequest) returns (NowResponse); }
    message NowRequest { string zone = 1; }
    message NowResponse { int64 seconds = 1; }
    """,
    filename="clock",
)
clock = RpcSession(protobuf)
```

### Use a JSON descriptor

Compiling a `.proto` file takes time and needs `grpcio-tools`. You can compile it once, save the result as JSON, and ship that file with your program:

```
pyease-grpc -I example/server example/server/abc.proto --output abc_fds.json
```

Repeat `-I` for each folder to search for imports. Without `--output`, the JSON is printed.

You can also do this from Python:

```py
from pyease_grpc import Protobuf, RpcSession

Protobuf.from_file("example/server/abc.proto").save_file("abc_fds.json")

session = RpcSession(Protobuf.restore_file("abc_fds.json"))
```

If you already have the JSON as a `dict`, use `RpcSession.from_descriptor(data)`.

## Call a gRPC-Web server

Use `session.request`. gRPC-Web supports unary and server streaming calls only.

**Unary**

```py
from pyease_grpc import RpcSession, RpcUri

session = RpcSession.from_file("example/server/abc.proto")
response = session.request(
    RpcUri(
        base_url="http://localhost:8586",
        package="pyease.sample.v1",
        service="Greeter",
        method="SayHello",
    ),
    {"name": "world"},
)
print(response.single["reply"])
```

Instead of an `RpcUri`, you can pass the full address as a string, as in the first example.

**Server streaming**

`iter_payloads()` gives you each message as it arrives:

```py
response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/LotsOfReplies",
    {"name": "world"},
)
for payload in response.iter_payloads():
    print(payload["reply"])
```

**Options**

`request` also accepts `headers`, `timeout` (in seconds), `cookies`, `auth`, `proxies`, `verify` and `cert`. Apart from `timeout`, which is also sent to the server, they work as they do in `requests`. To set something for every call, change `session.session`, which is a normal `requests.Session`:

```py
session.session.headers["user-agent"] = "my-app/1.0"

response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/SayHello",
    {"name": "world"},
    headers={"authorization": "Bearer my-token"},
    timeout=10,
)
```

## Call a native gRPC server

Use `session.call`. The address is `host:port`, without `http://`.

**Unary**

```py
from pyease_grpc import RpcSession, RpcUri

session = RpcSession.from_file("example/server/abc.proto")
uri = RpcUri(
    base_url="localhost:50050",
    package="pyease.sample.v1",
    service="Greeter",
    method="SayHello",
)
with session.call(uri, {"name": "world"}, timeout=10) as response:
    print(response.single["reply"])
```

The `with` block closes the connection at the end. Without it, call `response.close()` yourself.

**Server streaming**

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "LotsOfReplies")
with session.call(uri, {"name": "world"}) as response:
    for payload in response.iter_payloads():
        print(payload["reply"])
```

**Client streaming**

Pass a list, or any other iterable, of messages:

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "LotsOfGreetings")
names = [{"name": "A"}, {"name": "B"}, {"name": "C"}]
with session.call(uri, names) as response:
    print(response.single["reply"])
```

**Bidirectional streaming**

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "BidiHello")
names = [{"name": "A"}, {"name": "B"}, {"name": "C"}]
with session.call(uri, names) as response:
    for payload in response.iter_payloads():
        print(payload["reply"])
```

**TLS and other channel options**

The connection is not encrypted by default. To use TLS, or to share one connection between calls, pass your own channel. Closing a response also closes its channel, so for a shared channel close only the channel, when you are done:

```py
import grpc

with grpc.secure_channel("grpc.example.com:443", grpc.ssl_channel_credentials()) as channel:
    uri = RpcUri("grpc.example.com:443", "pyease.sample.v1", "Greeter", "SayHello")
    for name in ["A", "B"]:
        response = session.call(uri, {"name": name}, channel=channel)
        print(response.single["reply"])
```

## Read the response

| Member            | What it gives you                                                       |
| ----------------- | ----------------------------------------------------------------------- |
| `single`          | The last message, or `None` if there were none. Use it for unary calls. |
| `payloads`        | A list of all messages. It waits for the stream to end.                 |
| `iter_payloads()` | The messages one by one, as they arrive.                                |
| `close()`         | Releases the connection.                                                |
| `headers`         | The response headers (gRPC-Web only).                                   |
| `response`        | The `requests.Response` (gRPC-Web only).                                |
| `channel`         | The `grpc.Channel` (native only).                                       |

Messages follow the [Protobuf JSON format](https://protobuf.dev/programming-guides/json/):

- Field names in responses are in `camelCase`. In requests you can use either `camelCase` or the original name.
- 64-bit integers come back as strings, for example `"9007199254740993"`.
- `bytes` fields are base64 strings, in both directions.
- Enum values are names, for example `"BLUE"`. Requests also accept the number.
- Fields that were not set are filled with their default. An `optional` field, a `oneof` field or a nested message that was not set is left out.
- Unknown fields in a request are ignored.

## Handle errors

An error from the server is raised as a `grpc.RpcError`. It may come when you make the call or when you read the response, so keep both inside the `try`:

```py
import grpc
from pyease_grpc import RpcSession, RpcUri

session = RpcSession.from_file("example/server/abc.proto")
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "SayHello")

try:
    response = session.call(uri, {"name": "error"})
    print(response.single["reply"])
except grpc.RpcError as e:
    print(e.code())     # StatusCode.INVALID_ARGUMENT
    print(e.details())  # Name `error` is not supported
```

Both kinds of call can raise:

| Error                                     | Reason                                                  |
| ----------------------------------------- | ------------------------------------------------------- |
| `grpc.RpcError`                           | The server answered with a status other than `OK`.      |
| `ValueError`                              | The service, method or package is not in the definition. |
| `google.protobuf.json_format.ParseError`  | A value in the request does not fit its field.          |

`session.request` can also raise:

| Error                                      | Reason                                                 |
| ------------------------------------------ | ------------------------------------------------------ |
| `requests.exceptions.HTTPError`            | The HTTP status is 400 or higher.                      |
| `requests.exceptions.Timeout`              | The server took longer than `timeout`.                 |
| `requests.exceptions.ConnectionError`      | The server could not be reached.                       |
| `requests.exceptions.InvalidHeader`        | The response ended before the next message or trailer.  |
| `requests.exceptions.ContentDecodingError` | The response ended in the middle of a message.         |
| `NotImplementedError`                      | The response is compressed, which is not supported.    |

For `session.call`, a timeout or a failed connection is a `grpc.RpcError` with the code `DEADLINE_EXCEEDED` or `UNAVAILABLE`.

## Run the example server

You need [Docker](https://docs.docker.com/get-started/get-docker/) and [uv](https://docs.astral.sh/uv/). Clone this repository, then start the server:

```
cd example
docker compose up --build
```

It opens two ports:

- `localhost:50050` for native gRPC
- `http://localhost:8586` for gRPC-Web, through Envoy

In another terminal, run the example clients from the root of the repository:

```
uv run python example/test.py
uv run python example/test_call.py
```

`test.py` uses gRPC-Web and `test_call.py` uses native gRPC.

## Development

Install the package with its development tools:

```
uv sync --all-groups
```

Run the same checks as CI:

```
uv run ruff check pyease_grpc
uv run ruff format --check pyease_grpc
uv run pytest
```

Use `uv run ruff format pyease_grpc` to format the code, and `uv build` to build the package.

## License

[MIT](https://github.com/dipu-bd/pyease-grpc/blob/master/LICENSE)

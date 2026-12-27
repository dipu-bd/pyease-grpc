<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/dipu-bd/pyease-grpc/master/.github/assets/logo-dark.svg">
    <img alt="pyease-grpc" src="https://raw.githubusercontent.com/dipu-bd/pyease-grpc/master/.github/assets/logo-light.svg" width="440">
  </picture>
</p>

<p align="center">
  <b>Call gRPC and gRPC-Web services from Python, the way you use <code>requests</code>.</b><br>
  Load a <code>.proto</code> file, send a <code>dict</code>, get a <code>dict</code> back. No stubs to generate.
</p>

<p align="center">
  <a href="https://pypi.org/project/pyease-grpc"><img alt="PyPI version" src="https://img.shields.io/pypi/v/pyease-grpc?color=0e8a7d"></a>
  <a href="https://pypi.org/project/pyease-grpc"><img alt="Python version" src="https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fdipu-bd%2Fpyease-grpc%2Fmaster%2Fpyproject.toml&color=0e8a7d"></a>
  <a href="https://github.com/dipu-bd/pyease-grpc/actions/workflows/lint.yml"><img alt="Tests" src="https://img.shields.io/github/actions/workflow/status/dipu-bd/pyease-grpc/lint.yml?branch=master&label=tests"></a>
  <a href="https://pepy.tech/projects/pyease-grpc"><img alt="Downloads" src="https://img.shields.io/pypi/dm/pyease-grpc?color=e8912d"></a>
  <a href="https://github.com/dipu-bd/pyease-grpc/blob/master/LICENSE"><img alt="License" src="https://img.shields.io/github/license/dipu-bd/pyease-grpc?color=16323a"></a>
</p>

<p align="center">
  <a href="#installation">Installation</a> |
  <a href="#load-a-service">Load a service</a> |
  <a href="#grpc-web">gRPC-Web</a> |
  <a href="#native-grpc">Native gRPC</a> |
  <a href="#responses">Responses</a> |
  <a href="#errors">Errors</a> |
  <a href="#try-it-locally">Try it locally</a>
</p>

```py
from pyease_grpc import RpcSession

session = RpcSession.from_file("example/server/abc.proto")
response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/SayHello",
    {"name": "world"},
)
print(response.single["reply"])  # Hello, world!
```

- **No code generation.** Point it at a `.proto` file and start calling.
- **gRPC-Web included.** Call servers behind a gRPC-Web proxy such as Envoy, which `grpcio` alone cannot do.
- **Plain Python data.** Requests and responses are dictionaries.
- **Familiar options.** Headers, cookies, proxies, timeouts and TLS work as they do in `requests`.
- **Light to ship.** Compile your `.proto` to JSON once, and your program no longer needs the compiler.

| Kind of call            | gRPC-Web: `session.request` | Native gRPC: `session.call` |
| ----------------------- | :-------------------------: | :-------------------------: |
| Unary                   |             Yes             |             Yes             |
| Server streaming        |             Yes             |             Yes             |
| Client streaming        |             No              |             Yes             |
| Bidirectional streaming |             No              |             Yes             |

The gRPC-Web protocol itself has no client or bidirectional streaming. New to all this? Start with the [introduction to gRPC](https://grpc.io/docs/what-is-grpc/introduction/).

## Installation

```sh
pip install pyease-grpc grpcio-tools
```

`grpcio-tools` is needed only to read `.proto` files. If your program loads a [JSON descriptor](#skip-the-compiler-with-json) instead, `pip install pyease-grpc` is enough.

## Load a service

```py
from pyease_grpc import RpcSession

session = RpcSession.from_file("example/server/abc.proto")
```

<details>
<summary><b>See <code>abc.proto</code></b>, the service used on this page</summary>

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

</details>

<details>
<summary><b>The file imports other files</b></summary>

List the folders to search. Include the folder of the file itself:

```py
session = RpcSession.from_file(
    "example/server/abc.proto",
    include_paths=["example/server", "example"],
)
```

</details>

<details>
<summary><b>The definition is in a string</b></summary>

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

</details>

### Skip the compiler with JSON

Compiling a `.proto` file takes time and needs `grpcio-tools`. Do it once, and ship the result with your program:

```sh
pyease-grpc -I example/server example/server/abc.proto --output abc_fds.json
```

```py
from pyease_grpc import Protobuf, RpcSession

session = RpcSession(Protobuf.restore_file("abc_fds.json"))
```

Repeat `-I` for each folder to search for imports. Without `--output`, the JSON is printed. From Python, `Protobuf.from_file(...).save_file("abc_fds.json")` does the same, and `RpcSession.from_descriptor(data)` takes the JSON as a `dict`.

## gRPC-Web

Pass the full address and the message to `session.request`:

```py
response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/SayHello",
    {"name": "world"},
)
print(response.single["reply"])
```

For a streaming call, `iter_payloads()` gives you each message as it arrives:

```py
response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/LotsOfReplies",
    {"name": "world"},
)
for payload in response.iter_payloads():
    print(payload["reply"])
```

<details>
<summary><b>Headers, timeout, cookies, proxies and TLS</b></summary>

`request` also accepts `headers`, `timeout` (in seconds), `cookies`, `auth`, `proxies`, `verify` and `cert`. Apart from `timeout`, which is also sent to the server, they work as they do in `requests`.

To set something for every call, change `session.session`, which is a normal `requests.Session`:

```py
session.session.headers["user-agent"] = "my-app/1.0"

response = session.request(
    "http://localhost:8586/pyease.sample.v1.Greeter/SayHello",
    {"name": "world"},
    headers={"authorization": "Bearer my-token"},
    timeout=10,
)
```

</details>

<details>
<summary><b>Build the address from its parts</b></summary>

```py
from pyease_grpc import RpcUri

uri = RpcUri(
    base_url="http://localhost:8586",
    package="pyease.sample.v1",
    service="Greeter",
    method="SayHello",
)
response = session.request(uri, {"name": "world"})
```

</details>

## Native gRPC

Use `session.call` with an `RpcUri`. The address is `host:port`, without `http://`:

```py
from pyease_grpc import RpcUri

uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "SayHello")
with session.call(uri, {"name": "world"}, timeout=10) as response:
    print(response.single["reply"])
```

The `with` block closes the connection at the end. Without it, call `response.close()` yourself.

To stream messages to the server, pass a list or any other iterable. To read a stream, use `iter_payloads()`. This call does both:

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "BidiHello")
names = [{"name": "A"}, {"name": "B"}, {"name": "C"}]
with session.call(uri, names) as response:
    for payload in response.iter_payloads():
        print(payload["reply"])
```

<details>
<summary><b>Server streaming only</b></summary>

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "LotsOfReplies")
with session.call(uri, {"name": "world"}) as response:
    for payload in response.iter_payloads():
        print(payload["reply"])
```

</details>

<details>
<summary><b>Client streaming only</b></summary>

```py
uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "LotsOfGreetings")
names = [{"name": "A"}, {"name": "B"}, {"name": "C"}]
with session.call(uri, names) as response:
    print(response.single["reply"])
```

</details>

<details>
<summary><b>TLS and shared connections</b></summary>

The connection is not encrypted by default. To use TLS, or to share one connection between calls, pass your own channel. Closing a response also closes its channel, so for a shared channel close only the channel, when you are done:

```py
import grpc

with grpc.secure_channel("grpc.example.com:443", grpc.ssl_channel_credentials()) as channel:
    uri = RpcUri("grpc.example.com:443", "pyease.sample.v1", "Greeter", "SayHello")
    for name in ["A", "B"]:
        response = session.call(uri, {"name": name}, channel=channel)
        print(response.single["reply"])
```

</details>

## Responses

| Member            | What it gives you                                                       |
| ----------------- | ----------------------------------------------------------------------- |
| `single`          | The last message, or `None` if there were none. Use it for unary calls. |
| `payloads`        | A list of all messages. It waits for the stream to end.                 |
| `iter_payloads()` | The messages one by one, as they arrive.                                |
| `close()`         | Releases the connection.                                                |
| `headers`         | The response headers (gRPC-Web only).                                   |
| `response`        | The `requests.Response` (gRPC-Web only).                                |
| `channel`         | The `grpc.Channel` (native only).                                       |

<details>
<summary><b>How values are converted</b></summary>

Messages follow the [Protobuf JSON format](https://protobuf.dev/programming-guides/json/):

- Field names in responses are in `camelCase`. In requests you can use either `camelCase` or the original name.
- 64-bit integers come back as strings, for example `"9007199254740993"`.
- `bytes` fields are base64 strings, in both directions.
- Enum values are names, for example `"BLUE"`. Requests also accept the number.
- Fields that were not set are filled with their default. An `optional` field, a `oneof` field or a nested message that was not set is left out.
- Unknown fields in a request are ignored.

</details>

## Errors

An error from the server is raised as a `grpc.RpcError`. It may come when you make the call or when you read the response, so keep both inside the `try`:

```py
import grpc

uri = RpcUri("localhost:50050", "pyease.sample.v1", "Greeter", "SayHello")
try:
    response = session.call(uri, {"name": "error"})
    print(response.single["reply"])
except grpc.RpcError as e:
    print(e.code())     # StatusCode.INVALID_ARGUMENT
    print(e.details())  # Name `error` is not supported
```

<details>
<summary><b>All errors</b></summary>

Both kinds of call can raise:

| Error                                    | Reason                                                   |
| ---------------------------------------- | -------------------------------------------------------- |
| `grpc.RpcError`                          | The server answered with a status other than `OK`.       |
| `ValueError`                             | The service, method or package is not in the definition. |
| `google.protobuf.json_format.ParseError` | A value in the request does not fit its field.           |

`session.request` can also raise:

| Error                                      | Reason                                                |
| ------------------------------------------ | ----------------------------------------------------- |
| `requests.exceptions.HTTPError`            | The HTTP status is 400 or higher.                     |
| `requests.exceptions.Timeout`              | The server took longer than `timeout`.                |
| `requests.exceptions.ConnectionError`      | The server could not be reached.                      |
| `requests.exceptions.InvalidHeader`        | The response ended before the next message or trailer. |
| `requests.exceptions.ContentDecodingError` | The response ended in the middle of a message.        |
| `NotImplementedError`                      | The response is compressed, which is not supported.   |

For `session.call`, a timeout or a failed connection is a `grpc.RpcError` with the code `DEADLINE_EXCEEDED` or `UNAVAILABLE`.

</details>

## Try it locally

The examples on this page call a small server that comes with the repository. To run it, you need [Docker](https://docs.docker.com/get-started/get-docker/) and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/dipu-bd/pyease-grpc
cd pyease-grpc/example
docker compose up --build
```

It listens on `localhost:50050` for native gRPC, and on `http://localhost:8586` for gRPC-Web through Envoy. Then, in another terminal, run the example clients from the root of the repository:

```sh
uv run python example/test.py       # gRPC-Web
uv run python example/test_call.py  # native gRPC
```

## Contributing

Bug reports and pull requests are welcome on [GitHub](https://github.com/dipu-bd/pyease-grpc/issues). Set up the project and run the same checks as CI:

```sh
uv sync --all-groups
uv run ruff check pyease_grpc
uv run ruff format --check pyease_grpc
uv run pytest
```

## License

[MIT](https://github.com/dipu-bd/pyease-grpc/blob/master/LICENSE)

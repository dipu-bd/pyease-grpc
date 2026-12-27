"""Compile real .proto files with grpcio-tools, and call a real gRPC server with the result."""

from concurrent.futures import ThreadPoolExecutor
import json
import sys

import grpc
import pytest

from pyease_grpc import Protobuf, RpcSession, RpcUri, generator

GREETER = """
syntax = "proto3";
package pyease.e2e.v1;

import "google/protobuf/timestamp.proto";
import "e2e_common.proto";

service Greeter {
  rpc SayHello (HelloRequest) returns (HelloResponse);
  rpc LotsOfReplies (HelloRequest) returns (stream HelloResponse);
  rpc LotsOfGreetings (stream HelloRequest) returns (HelloResponse);
  rpc BidiHello (stream HelloRequest) returns (stream HelloResponse);
}

message HelloRequest {
  string name = 1 [(pyease.e2e.common.label) = "who"];
  pyease.e2e.common.Mood mood = 2;
}

message HelloResponse {
  string reply = 1;
  google.protobuf.Timestamp time = 2;
}
"""

COMMON = """
syntax = "proto3";
package pyease.e2e.common;

import "google/protobuf/descriptor.proto";

extend google.protobuf.FieldOptions {
  string label = 50701;
}

enum Mood {
  UNKNOWN = 0;
  HAPPY = 1;
}
"""


@pytest.fixture(scope="module")
def proto_dir(tmp_path_factory):
    folder = tmp_path_factory.mktemp("protos")
    (folder / "e2e_greeter.proto").write_text(GREETER)
    (folder / "e2e_common.proto").write_text(COMMON)
    return folder


@pytest.fixture(scope="module")
def greeter(proto_dir):
    return Protobuf.from_file(str(proto_dir / "e2e_greeter.proto"))


def test_from_file_loads_services_and_imports(greeter):
    assert set(greeter.services["Greeter"]) == {"SayHello", "LotsOfReplies", "LotsOfGreetings", "BidiHello"}
    assert "pyease.e2e.v1.HelloRequest" in greeter.messages
    assert "google.protobuf.Timestamp" in greeter.messages


def test_from_file_with_include_paths(proto_dir, tmp_path):
    (tmp_path / "e2e_outside.proto").write_text(
        'syntax = "proto3";\npackage pyease.e2e.outside;\nimport "e2e_common.proto";\n'
        "message Holder { pyease.e2e.common.Mood mood = 1; }\n"
    )
    proto = Protobuf.from_file(
        str(tmp_path / "e2e_outside.proto"),
        include_paths=[str(proto_dir), str(tmp_path)],
    )
    assert "pyease.e2e.outside.Holder" in proto.messages


def test_from_proto():
    proto = Protobuf.from_proto(
        'syntax = "proto3";\npackage pyease.e2e.text;\nmessage Note { string text = 1; }\n',
        filename="e2e_text",
    )
    assert "pyease.e2e.text.Note" in proto.messages


def test_saved_descriptor_can_be_restored(greeter):
    saved = json.loads(json.dumps(greeter.save()))
    restored = Protobuf.restore(saved)
    assert set(restored.services["Greeter"]) == set(greeter.services["Greeter"])


def test_save_keeps_custom_options(greeter):
    files = {file["name"]: file for file in greeter.save()["file"]}
    name_field = files["e2e_greeter.proto"]["messageType"][0]["field"][0]
    assert name_field["options"]["pyease.e2e.common.label"] == "who"


def test_command_line_writes_descriptor(proto_dir, tmp_path, monkeypatch):
    output = tmp_path / "out" / "greeter.json"
    monkeypatch.setattr(
        sys, "argv", ["pyease-grpc", "-I", str(proto_dir), "-o", str(output), str(proto_dir / "e2e_greeter.proto")]
    )
    generator.main()
    assert "Greeter" in Protobuf.restore_file(str(output)).services


@pytest.fixture(scope="module")
def server_address(greeter):
    request_type = greeter.messages["pyease.e2e.v1.HelloRequest"]
    response_type = greeter.messages["pyease.e2e.v1.HelloResponse"]

    def hello(request, _):
        return response_type(reply=f"Hello, {request.name}!")

    def replies(request, _):
        for i in range(3):
            yield response_type(reply=f"{request.name} {i}")

    def greetings(requests, _):
        return response_type(reply=", ".join(r.name for r in requests))

    def bidi(requests, _):
        for request in requests:
            yield response_type(reply=request.name.upper())

    codec = {"request_deserializer": request_type.FromString, "response_serializer": response_type.SerializeToString}
    handlers = {
        "SayHello": grpc.unary_unary_rpc_method_handler(hello, **codec),
        "LotsOfReplies": grpc.unary_stream_rpc_method_handler(replies, **codec),
        "LotsOfGreetings": grpc.stream_unary_rpc_method_handler(greetings, **codec),
        "BidiHello": grpc.stream_stream_rpc_method_handler(bidi, **codec),
    }
    server = grpc.server(ThreadPoolExecutor(4))
    server.add_generic_rpc_handlers((grpc.method_handlers_generic_handler("pyease.e2e.v1.Greeter", handlers),))
    port = server.add_insecure_port("127.0.0.1:0")
    server.start()
    yield f"127.0.0.1:{port}"
    server.stop(None)


@pytest.mark.parametrize(
    "method,data,replies",
    [
        ("SayHello", {"name": "Ann"}, ["Hello, Ann!"]),
        ("LotsOfReplies", {"name": "Ann"}, ["Ann 0", "Ann 1", "Ann 2"]),
        ("LotsOfGreetings", [{"name": "Ann"}, {"name": "Bo"}], ["Ann, Bo"]),
        ("BidiHello", [{"name": "Ann"}, {"name": "Bo"}], ["ANN", "BO"]),
    ],
)
def test_native_call(greeter, server_address, method, data, replies):
    uri = RpcUri(server_address, package="pyease.e2e.v1", service="Greeter", method=method)
    with RpcSession(greeter) as session:
        response = session.call(uri, data, timeout=10)
        assert [payload["reply"] for payload in response.payloads] == replies

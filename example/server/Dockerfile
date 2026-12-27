FROM python:3.12-alpine

WORKDIR /app

RUN pip install "requests>=2.25.0" "protobuf>=3.19.0" "grpcio-tools<=1.78.0"

COPY . .

EXPOSE 50050
# The stubs are not in git, and docker-compose mounts this folder over /app, so make them on start
CMD [ "sh", "-c", "python3 -m grpc_tools.protoc -I . --python_out=. --pyi_out=. --grpc_python_out=. abc.proto && exec python3 server.py" ]

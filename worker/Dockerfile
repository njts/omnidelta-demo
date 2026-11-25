FROM golang:1.19-alpine AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
RUN CGO_ENABLED=0 go build -o /out/worker .

FROM alpine:3.23

RUN adduser -D -H -s /sbin/nologin worker
COPY --from=build /out/worker /usr/local/bin/worker
COPY worker.yaml /etc/crumb/worker.yaml
USER worker
EXPOSE 8081
ENTRYPOINT ["/usr/local/bin/worker", "-config", "/etc/crumb/worker.yaml"]

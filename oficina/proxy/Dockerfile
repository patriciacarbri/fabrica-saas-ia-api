FROM alpine:3.23
RUN apk add --no-cache tinyproxy
COPY tinyproxy.conf /etc/tinyproxy/
USER tinyproxy
CMD ["tinyproxy", "-d", "-c", "/etc/tinyproxy/tinyproxy.conf"]

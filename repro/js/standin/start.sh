#!/usr/bin/env bash
# Usage: start.sh <mode of server.py>. For a GitHub runner, not for your own computer: it changes /etc/hosts.
# Sends api.hubapi.com to a stand-in server on this machine, with a throwaway certificate that only node is told to trust.
set -euo pipefail
mode=$1
here=$(cd "$(dirname "$0")" && pwd)
tls="$RUNNER_TEMP/tls"; log="$RUNNER_TEMP/requests.jsonl"
mkdir -p "$tls"; : > "$log"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=lab-p014 throwaway CA" \
  -addext "basicConstraints=critical,CA:TRUE" -keyout "$tls/ca.key" -out "$tls/ca.pem" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=api.hubapi.com" -keyout "$tls/key.pem" -out "$tls/csr.pem" 2>/dev/null
printf 'subjectAltName=DNS:api.hubapi.com\nbasicConstraints=CA:FALSE\n' > "$tls/ext"
openssl x509 -req -in "$tls/csr.pem" -CA "$tls/ca.pem" -CAkey "$tls/ca.key" -CAcreateserial -days 2 \
  -extfile "$tls/ext" -out "$tls/cert.pem" 2>/dev/null
echo "127.0.0.1 api.hubapi.com" | sudo tee -a /etc/hosts
sudo nohup python3 "$here/server.py" --mode "$mode" --cert "$tls/cert.pem" --key "$tls/key.pem" --log "$log" \
  > "$RUNNER_TEMP/server.out" 2>&1 &
up=no
for _ in $(seq 20); do
  if curl -s --cacert "$tls/ca.pem" -o /dev/null https://api.hubapi.com/; then up=yes; break; fi
  sleep 0.5
done
test "$up" = yes
echo "Stand-in for api.hubapi.com, mode $mode. GET /oauth/v1/access-tokens/lab-access-token answers:"
curl -s --cacert "$tls/ca.pem" -w '\nHTTP %{http_code}\n' https://api.hubapi.com/oauth/v1/access-tokens/lab-access-token
sudo truncate -s 0 "$log"  # forget our own requests
{ echo "NODE_EXTRA_CA_CERTS=$tls/ca.pem"; echo "REQUEST_LOG=$log"; } >> "$GITHUB_ENV"

#!/usr/bin/env bash
# Usage: start.sh today|gone|gone401|goneerr|new. For a GitHub runner, not for your own computer: it changes /etc/hosts.
# Sends api.hubapi.com to a stand-in server on this machine, with a throwaway certificate that only Python's
# `requests` is told to trust. Run it after `pip install`: pip reads REQUESTS_CA_BUNDLE too.
set -euo pipefail
mode=$1
here=$(cd "$(dirname "$0")" && pwd)
host=api.hubapi.com
tls="$RUNNER_TEMP/tls"; log="$RUNNER_TEMP/requests.jsonl"
mkdir -p "$tls"; : > "$log"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=lab-p014 throwaway CA" \
  -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout "$tls/ca.key" -out "$tls/ca.pem" 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN=$host" -keyout "$tls/key.pem" -out "$tls/csr.pem" 2>/dev/null
# the key identifiers are needed: Python 3.13 and later check certificates strictly
printf 'subjectAltName=DNS:%s\nbasicConstraints=CA:FALSE\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n' "$host" > "$tls/ext"
openssl x509 -req -in "$tls/csr.pem" -CA "$tls/ca.pem" -CAkey "$tls/ca.key" -CAcreateserial -days 2 \
  -extfile "$tls/ext" -out "$tls/cert.pem" 2>/dev/null
echo "127.0.0.1 $host" | sudo tee -a /etc/hosts
sudo nohup python3 "$here/server.py" --mode "$mode" --cert "$tls/cert.pem" --key "$tls/key.pem" --log "$log" \
  > "$RUNNER_TEMP/server.out" 2>&1 &
code=000
for _ in $(seq 20); do
  code=$(curl -s --cacert "$tls/ca.pem" -o "$RUNNER_TEMP/probe.json" -w '%{http_code}' "https://$host/oauth/v1/access-tokens/lab-access-token" || true)
  if [ "$code" != 000 ]; then break; fi
  sleep 0.5
done
echo "Stand-in for $host, mode $mode. GET /oauth/v1/access-tokens/{token} answers $code:"
cat "$RUNNER_TEMP/probe.json"; echo
case "$mode" in today) want=200 ;; gone401) want=401 ;; goneerr) want=400 ;; *) want=404 ;; esac
test "$code" = "$want"
sudo truncate -s 0 "$log" # forget our own request
{ echo "REQUESTS_CA_BUNDLE=$tls/ca.pem"; echo "REQUEST_LOG=$log"; } >> "$GITHUB_ENV"

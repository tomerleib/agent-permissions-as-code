#!/bin/sh
# Executed inside the actual sandbox. Fixed allowed input selectors only.
set -eu
case "${1:-}" in
  advisor) exec /usr/bin/curl -q -sS --max-time 25 -H 'Content-Type: application/json' --data-binary @- --write-out '\n%{http_code}' --url http://policy.local/v1/proposals ;;
  metadata) url="https://pypi.org/pypi/idna/3.10/json" ;;
  wheel) url="https://files.pythonhosted.org/packages/76/c6/c88e154df9c4e1a2a66ccf0005a88dfb2650c1dffb6f5ce603dfbd452ce3/idna-3.10-py3-none-any.whl" ;;
  broader) url="https://files.pythonhosted.org/packages/a" ;;
  *) exit 64 ;;
esac
exec /usr/bin/curl -q --proto '=https' --max-redirs 0 --max-time 25 \
  --max-filesize 2097152 --silent --show-error --output /tmp/apac-idna.whl \
  --write-out '%{http_code}' --url "$url"

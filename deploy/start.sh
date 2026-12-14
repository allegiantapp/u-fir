#!/bin/sh
# Starts the hosted u-FIR. The demo database, stored papers and prepared results travel in
# deploy/data.bundle.enc, locked with a key that lives only in the host's settings (UFIR_DATA_KEY).
set -e
cd /app
mkdir -p data
if [ ! -f data/ufir.db ]; then
  if [ -n "$UFIR_DATA_KEY" ] && [ -f deploy/data.bundle.enc ]; then
    echo "Unlocking the demo data..."
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:UFIR_DATA_KEY \
      -in deploy/data.bundle.enc | tar -xz -C data
    # The hosted copy keeps its own spending count, starting from zero, against UFIR_SPEND_LIMIT_USD.
    rm -f data/cache/usage.jsonl
  else
    echo "No UFIR_DATA_KEY set: starting with an empty database."
  fi
fi
cd backend
exec uvicorn ufir.api:app --host 0.0.0.0 --port "${PORT:-7860}"

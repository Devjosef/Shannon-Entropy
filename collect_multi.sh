#!/bin/bash
cd "$(dirname "$0")" || exit 1

if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
else
    echo "Error: .env file missing"
    exit 1
fi

TOKEN="$FINNHUB_API_KEY"
if [ -z "$TOKEN" ]; then
    echo "Error: FINNHUB_API_KEY not set in .env"
    exit 1
fi

if [ ! -x ./accumulator ]; then
    echo "Error: ./accumulator not built (g++ -std=c++17 -o accumulator accumulator.cpp)"
    exit 1
fi

read -r -a SYMBOLS <<< "${SYMBOLS:-SPY QQQ AAPL TSLA}"
MAX_LOOPS=${MAX_LOOPS:-50}
BACKOFF=${BACKOFF:-60}          # seconds to skip a symbol after HTTP 429

declare -A skip_until           # per symbol backoff deadline (epoch seconds)

mkdir -p tests
[ -f tests/raw_log.csv ] || echo "PollTime,Symbol,HttpCode,Body" > tests/raw_log.csv

echo "Starting data collection for ${#SYMBOLS[@]} symbols, $MAX_LOOPS loops... (Ctrl+C to stop)"

count=0
while [ "$count" -lt "$MAX_LOOPS" ]; do
    # Random symbol order each loop (breaks the fixed rotation)
    mapfile -t ORDER < <(printf '%s\n' "${SYMBOLS[@]}" | shuf)

    for sym in "${ORDER[@]}"; do
        now=$(date +%s)
        if [ "${skip_until[$sym]:-0}" -gt "$now" ]; then
            echo "$(date '+%H:%M:%S') $sym in backoff, skipping"
            continue
        fi

        RESP=$(curl -s -w $'\n%{http_code}' "https://finnhub.io/api/v1/quote?symbol=$sym&token=$TOKEN")
        CODE="${RESP##*$'\n'}"
        DATA="${RESP%$'\n'*}"

        echo "$(date '+%Y-%m-%d %H:%M:%S'),$sym,$CODE,\"${DATA//\"/\"\"}\"" >> tests/raw_log.csv

        if [ "$CODE" = "429" ]; then
            echo "Rate limit hit for $sym, backing off ${BACKOFF}s for this symbol"
            skip_until[$sym]=$(( $(date +%s) + BACKOFF ))
        elif [ "$CODE" != "200" ]; then
            echo "API error for $sym (HTTP $CODE): $DATA"
            sleep 5
        else
            if ./accumulator "$DATA" "$sym" > /dev/null; then
                echo "$(date '+%H:%M:%S') $sym data saved"
            else
                echo "Failed to save data for $sym: $DATA"
            fi
            sleep $((15 + RANDOM % 10))     # 15-24 s jitter
        fi
    done

    count=$((count + 1))
    echo "Loop $count/$MAX_LOOPS completed. Waiting before next round..."
    sleep $((25 + RANDOM % 11))             # 25-35 s jitter
done

echo "Done! Check tests/*_live_data.csv"
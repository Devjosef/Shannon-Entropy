#!/bin/bash
set -u

cd "$(dirname "$0")" || exit 1

if [ ! -x ./accumulator ]; then
    echo "Error: ./accumulator not built (g++ -std=c++17 -Wall -Wextra -Wpedantic -I/opt/homebrew/include src/accumulator.cpp -o accumulator)"
    exit 1
fi

read -r -a SYMBOLS <<< "${SYMBOLS:-BTCUSDT ETHUSDT SOLUSDT}"
MAX_LOOPS=${MAX_LOOPS:-50}
BACKOFF=${BACKOFF:-60}
API_BASE="${BINANCE_API_BASE:-https://api.binance.com}"

BACKOFF_SYMS=()
BACKOFF_UNTIL=()

get_backoff_until() {
    local target="$1"
    local idx=0
    local count=${#BACKOFF_SYMS[@]}
    while [ "$idx" -lt "$count" ]; do
        if [ "${BACKOFF_SYMS[$idx]}" = "$target" ]; then
            printf '%s\n' "${BACKOFF_UNTIL[$idx]}"
            return 0
        fi
        idx=$((idx + 1))
    done
    printf '0\n'
}

set_backoff_until() {
    local target="$1"
    local deadline="$2"
    local idx=0
    local count=${#BACKOFF_SYMS[@]}
    while [ "$idx" -lt "$count" ]; do
        if [ "${BACKOFF_SYMS[$idx]}" = "$target" ]; then
            BACKOFF_UNTIL[$idx]="$deadline"
            return 0
        fi
        idx=$((idx + 1))
    done
    BACKOFF_SYMS+=("$target")
    BACKOFF_UNTIL+=("$deadline")
}

mkdir -p data/raw
RAW_LOG="data/raw/raw_log.csv"
[ -f "$RAW_LOG" ] || echo "PollTimeUtc,Symbol,HttpCode,Body" > "$RAW_LOG"

shuffle_symbols() {
    awk 'BEGIN { srand(); i = 0 } { a[++i] = $0 } END {
        for (k = i; k > 1; k--) {
            j = int(rand() * k) + 1
            tmp = a[k]; a[k] = a[j]; a[j] = tmp
        }
        for (k = 1; k <= i; k++) print a[k]
    }'
}

echo "Starting Binance collection for ${#SYMBOLS[@]} symbols, $MAX_LOOPS loops... (Ctrl+C to stop)"

count=0
while [ "$count" -lt "$MAX_LOOPS" ]; do
    ORDER=()
    while IFS= read -r line; do
        [ -n "$line" ] && ORDER+=("$line")
    done < <(printf '%s\n' "${SYMBOLS[@]}" | shuffle_symbols)

    for raw_sym in "${ORDER[@]}"; do
        sym=$(printf '%s' "$raw_sym" | tr '[:lower:]' '[:upper:]')
        now=$(date +%s)
        until_ts=$(get_backoff_until "$sym")
        if [ "$until_ts" -gt "$now" ]; then
            echo "$(date -u '+%H:%M:%SZ') $sym in backoff, skipping"
            continue
        fi

        RESP=$(curl -sS --connect-timeout 10 --max-time 20 -w $'\n%{http_code}' \
            "${API_BASE}/api/v3/ticker/price?symbol=${sym}" 2>&1 || true)
        CODE="${RESP##*$'\n'}"
        DATA="${RESP%$'\n'*}"
        CLEAN_DATA=$(printf '%s' "$DATA" | tr '\r\n' '  ')
        TS_UTC=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

        echo "$TS_UTC,$sym,$CODE,\"${CLEAN_DATA//\"/\"\"}\"" >> "$RAW_LOG"

        if [ "$CODE" = "429" ] || [ "$CODE" = "418" ]; then
            echo "Rate limit hit for $sym (HTTP $CODE), backing off ${BACKOFF}s for this symbol"
            set_backoff_until "$sym" "$(( $(date +%s) + BACKOFF ))"
        elif [ "$CODE" != "200" ]; then
            echo "API error for $sym (HTTP $CODE): $CLEAN_DATA"
            sleep 5
        else
            if ./accumulator "$DATA" "$sym" > /dev/null; then
                echo "$(date -u '+%H:%M:%SZ') $sym data saved"
            else
                echo "Failed to save data for $sym: $CLEAN_DATA"
            fi
            sleep $((5 + RANDOM % 6))
        fi
    done

    count=$((count + 1))
    echo "Loop $count/$MAX_LOOPS completed. Waiting before next round..."
    sleep $((10 + RANDOM % 11))
done

echo "Done! Check data/raw/*_live_data.csv"

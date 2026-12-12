#!/usr/bin/env bash
# Build the debug APK. Maven Central answers 429 from shared CI egress, and
# Flutter retries that failure after 100ms, which is still inside the limit.
# Wait longer between whole builds when the log shows status code 429.
set -euo pipefail

max_attempts="${ANDROID_APK_ATTEMPTS:-3}"
log="${ANDROID_APK_LOG:-/tmp/android-apk-build.log}"
sleep_cmd="${ANDROID_APK_SLEEP:-sleep}"

attempt=1
while true; do
  set +e
  flutter build apk --debug 2>&1 | tee "$log"
  status="${PIPESTATUS[0]}"
  set -e
  if [ "$status" -eq 0 ]; then
    exit 0
  fi
  if ! grep -q "status code 429" "$log"; then
    exit "$status"
  fi
  if [ "$attempt" -ge "$max_attempts" ]; then
    echo "Android debug APK build still hit Maven Central HTTP 429 after ${attempt} attempts." >&2
    exit "$status"
  fi
  wait_seconds=$((attempt * 90))
  echo "Maven Central returned 429. Waiting ${wait_seconds}s before attempt $((attempt + 1))." >&2
  "$sleep_cmd" "$wait_seconds"
  attempt=$((attempt + 1))
done

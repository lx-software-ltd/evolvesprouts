#!/usr/bin/env bash
# Shell for the debug APK step. The workflow command stays
# `flutter build apk --debug`; this wrapper only adds a wait when Maven
# Central answers 429. Flutter's own retry is 100ms, which is still inside
# the limit. Argument 1, when GitHub Actions passes it, is that command.
set -euo pipefail

max_attempts="${ANDROID_APK_ATTEMPTS:-3}"
log="${ANDROID_APK_LOG:-/tmp/android-apk-build.log}"
sleep_cmd="${ANDROID_APK_SLEEP:-sleep}"
command_file="${1:-}"

attempt=1
while true; do
  set +e
  if [ -n "$command_file" ]; then
    bash --noprofile --norc -e -o pipefail "$command_file" 2>&1 | tee "$log"
  else
    flutter build apk --debug 2>&1 | tee "$log"
  fi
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

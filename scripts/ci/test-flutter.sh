#!/usr/bin/env bash
# Run Flutter tests for every app that has a pubspec.
set -euo pipefail
shopt -s globstar nullglob

run_flutter_test() {
  local attempt=1
  local log
  local status
  while [ "$attempt" -le 3 ]; do
    log="$(mktemp)"
    set +e
    flutter test >"$log" 2>&1
    status=$?
    set -e
    cat "$log"
    if [ "$status" -eq 0 ]; then
      rm -f "$log"
      return 0
    fi
    if [ "$attempt" -lt 3 ] && grep -q "Hash of downloaded file" "$log"; then
      echo "sqlite3 download failed its hash check; retrying (${attempt})"
      rm -f "$log"
      attempt=$((attempt + 1))
      sleep 10
      continue
    fi
    rm -f "$log"
    return "$status"
  done
}

for spec in apps/*/pubspec.yaml; do
  dir="$(dirname "$spec")"
  test_files=("$dir"/test/**/*_test.dart)
  if [ "${#test_files[@]}" -eq 0 ]; then
    echo "ERROR: $dir has a pubspec.yaml but no test/**/*_test.dart files"
    exit 1
  fi
  echo "Testing Flutter in $dir"
  (cd "$dir" && flutter pub get && run_flutter_test)
done

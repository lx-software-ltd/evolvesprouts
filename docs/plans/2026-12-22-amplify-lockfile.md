# Plan: Align the Amplify lockfile with Flutter 3.50.1

**Status**: Done
**Zone**: yellow

## Goal

This change will keep the Amplify 2.17.0 Flutter bump mergeable. Dependabot
wrote `apps/evolvesprouts_app/pubspec.lock` with `dart: ">=3.13.0 <4.0.0"`.
CI runs Flutter 3.50.1, which ships Dart 3.14.0, and `flutter pub get`
rewrites that SDK bound to `>=3.14.0`. The lockfile check then fails.
Regenerating the lockfile with Flutter 3.50.1 will record the Dart 3.14
bound so the committed lockfile matches CI.

## Non-goals

No Dart source change. No `pubspec.yaml` constraint change beyond the
Dependabot Amplify bump already on the branch. No Flutter SDK upgrade.

## Files

- `docs/plans/2026-12-22-amplify-lockfile.md`
- `docs/plans/README.md`
- `apps/evolvesprouts_app/pubspec.lock`

## Invariants this change preserves

Amplify packages stay on 2.17.0. The Flutter CI pin stays 3.50.1. The
lockfile check still fails when `pubspec.lock` drifts from `pubspec.yaml`.

## Done when

`flutter pub get` in `apps/evolvesprouts_app` leaves `pubspec.lock`
unchanged. `flutter analyze` and `flutter test` pass in that directory.

## Rollback

Revert the pull request.

## Open questions

None.

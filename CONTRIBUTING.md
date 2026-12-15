# Contributing

## Bug reports
Use the GitHub bug report form. Required: app/package, patch name, app version, Morphe patcher version, repository bundle version, APK source URL, Android version, device model, actual/expected behavior, reproduction steps, and screenshot or screen recording. Error logs are optional.

The issue bot marks incomplete reports as Waiting for reporter and lists missing fields. Edit the original issue to add them. Reports still incomplete after 7 days close automatically.

## Feature requests
Use the GitHub feature request form and include the app/package, requested behavior, and use case.

## Pull requests
1. Keep each PR focused and explain the reason.
2. Run ./gradlew :patches:buildAndroid :patches:generatePatchesList --no-daemon.
3. Run python -m unittest discover -s .github/scripts -p 'test_*.py' when changing automation.
4. State whether the patch was build-only, emulator-tested, or physical-device-tested. A successful build is not proof of runtime compatibility.
5. Never commit tokens, signing keys, private data, or APK binaries.

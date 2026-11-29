// Test-build flag: makes sign-in skippable in release builds so testers can reach the sensor logger.
// False since Week 5 (W5-8): the real OTP sign-in is the only way in.
export const DEV_SKIP_SIGN_IN = false;

// Forces has_barometer to false to exercise the landing-scan fallback on a phone that has one.
// Read only through hasBarometer(), which ignores it outside __DEV__ builds.
export const DEV_FORCE_NO_BAROMETER = false;

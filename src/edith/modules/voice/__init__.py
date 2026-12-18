"""Voice: speech ports, sessions and challenge-response authentication.

**Phase 9.** Not yet implemented.

Owns: the speech-to-text and text-to-speech ports, voice session management, audio
streaming and the voice challenge flow.

Boundary: voice is an additional authentication factor layered on normal authorization,
never a substitute for it. A fixed spoken phrase and a voiceprint are not sufficient on
their own; the design requires challenge-response, replay protection, rate limiting,
device binding and short-lived sessions. Raw recordings and biometric templates are not
retained without explicit consent and a defined retention policy.
"""

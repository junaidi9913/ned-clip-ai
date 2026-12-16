# Documentation index

This folder contains documentation for the NED Clip AI project at repository root.

## NED Clip AI

- [Private deployment](PRIVATE_DEPLOYMENT.md) — safe network exposure and deployment.
- [Persistent jobs](PERSISTENT_JOBS.md) — background queue and persistence behavior.
- [Implementation plan](IMPLEMENTATION_PLAN.md) — current engineering plan.
- [Production roadmap](PRODUCTION_ROADMAP.md) — future work and release goals.
- [Local AI editor](LOCAL_AI_EDITOR.md) — experimental browser-only editor.

## NED Voice AI

Voice documentation is kept inside the project folder to keep the two applications separate:

- [Project overview and status](../ned-voice-ai/README.md)
- [Server deployment guide](../ned-voice-ai/laras/README.md)
- [REST API guide](../ned-voice-ai/backend/API_README.md)
- [Android architecture](../ned-voice-ai/android/ARCHITECTURE.md)
- [Android model integration gate](../ned-voice-ai/android/MODEL_INTEGRATION_GATE.md)
- [Android porting assessment](../ned-voice-ai/android/PORTING_ASSESSMENT.md)
- [Voice engine architecture](../ned-voice-ai/docs/ARCHITECTURE.md)

## Status convention

- **Source exists** means implementation files are present.
- **CI passed** means only the checks in that workflow passed.
- **Deployed** means the service was actually launched on its target host.
- **Device verified** means tested on a physical Android device.
- **Quality verified** means real generated audio/video was inspected.

Never treat these statuses as interchangeable.

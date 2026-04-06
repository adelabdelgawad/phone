# Implementation Plan: Real SIP Registration & Calling via SimpleUser

## Task Type
- [x] Frontend

---

## Architecture Decisions

### ADR-001: SimpleUser over raw UserAgent
- **Problem**: Raw `UserAgent` + `Registerer` has a timing race — `register()` fires before `onConnect`, causing silent registration failure on Grandstream.
- **Decision**: Replace `SipClient` with SimpleUser-based wrapper.
- **Rationale**: SimpleUser defers registration to the `onConnect` callback (correct timing), has built-in reconnection (3 attempts, 4s backoff), and manages media lifecycle properly.

### ADR-002: DOM audio element, not `new Audio()`
- **Problem**: `new Audio()` creates a detached element — browsers block autoplay on detached elements unreliably.
- **Decision**: Render `<audio ref={audioRef}>` in PhonePage JSX, pass ref to SimpleUser via `media.remote.audio`.
- **Rationale**: Pre-existing DOM element satisfies browser autoplay policies after user gesture (Call/Accept click).

### ADR-003: RFC 4733 DTMF via RTCDTMFSender
- **Decision**: Set `sendDTMFUsingSessionDescriptionHandler: true`.
- **Rationale**: In-band RTP DTMF is what Grandstream's PJSIP WebRTC endpoint expects. More reliable than SIP INFO for IVR navigation.

### ADR-004: No STUN servers for LAN deployment
- **Decision**: `iceServers: []` in peer connection config.
- **Rationale**: Softphone and UCM are on the same LAN (10.23.91.x). ICE host candidates work directly. Removing Google STUN eliminates 2-5s timeout on call setup.

### ADR-005: Add "incoming" to call state machine
- **Decision**: `CallStatus = "idle" | "calling" | "ringing" | "incoming" | "connected" | "ended"`
- **Rationale**: Separates "user dialed out and remote is ringing" from "someone is calling us". Enables correct UI per state without checking two pieces of state.

### ADR-006: Mute yes, hold deferred
- **Decision**: Implement mute (local audio track toggle). Defer hold (requires SIP re-INVITE).
- **Rationale**: Mute is a single line of WebRTC API. Hold adds significant SIP complexity for marginal Phase 1 value.

---

## WebSocket & SIP Configuration

```
Server: ws://10.23.91.10:8088/ws
SIP URI: sip:3601@10.23.91.10
Auth username: 3601
Auth password: GrandStream
Transport: WebSocket with "sip" subprotocol (handled by SIP.js Transport)
ICE: No STUN (LAN), iceGatheringTimeout: 1500ms
DTMF: RFC 4733 via RTCDTMFSender
Reconnection: 3 attempts, 4s delay (SimpleUser defaults)
```

---

## Call State Machine

```
idle ──[user presses Call]────────→ calling
idle ──[incoming INVITE]──────────→ incoming

calling ──[remote alerts]─────────→ ringing
calling ──[user cancels]──────────→ ended → idle (1.5s)
calling ──[remote rejects]────────→ ended → idle

ringing ──[remote answers]────────→ connected
ringing ──[user cancels]──────────→ ended → idle

incoming ──[user accepts]─────────→ connected
incoming ──[user rejects]─────────→ idle
incoming ──[caller cancels]───────→ idle

connected ──[either hangs up]─────→ ended → idle
```

---

## Key Files

| File | Operation | Description |
|------|-----------|-------------|
| `src/lib/sip/client.ts` | **Rewrite** | Replace raw UserAgent with SimpleUser wrapper |
| `src/components/phone/PhonePage.tsx` | **Rewrite** | Add audio ref, new state machine, mute, timer, mic check |
| `src/components/phone/CallControls.tsx` | **Modify** | Accept full CallStatus, add mute button, incoming Accept/Reject |
| `src/components/phone/CallControls.module.css` | **Modify** | Add mute button styles |
| `src/components/phone/DialDisplay.tsx` | **Modify** | Show caller info during calls |
| `src/components/phone/DialKey.tsx` | **Modify** | Add disabled prop |
| `src/components/phone/DialKey.module.css` | **Modify** | Add disabled style |
| `src/components/phone/PhonePage.module.css` | **Modify** | Add timer, incoming panel styles |
| `src/types/index.ts` | **No change** | SettingsPayload already has wsPort |

---

## Implementation Steps

### Step 1 — Rewrite SIP client with SimpleUser

Replace `/src/lib/sip/client.ts` entirely.

```typescript
// New API surface:
export type SipStatus = "disconnected" | "connecting" | "registered" | "unregistered" | "error";
export type CallStatus = "idle" | "calling" | "ringing" | "incoming" | "connected" | "ended";

export interface SipCallbacks {
  onSipStatus: (status: SipStatus, error?: string) => void;
  onCallStatus: (status: CallStatus, info?: string) => void;
}

export class SoftphoneClient {
  constructor(callbacks: SipCallbacks) {}
  
  connect(settings: SettingsPayload, audioElement: HTMLAudioElement): Promise<void>
  disconnect(): Promise<void>
  call(target: string): Promise<void>
  hangup(): Promise<void>
  answer(): Promise<void>
  decline(): Promise<void>
  sendDtmf(tone: string): Promise<void>
  mute(): void
  unmute(): void
  isMuted(): boolean
}
```

SimpleUser config:
```typescript
const simpleUser = new SimpleUser(`ws://${settings.host}:${settings.wsPort}/ws`, {
  aor: `sip:${settings.username}@${settings.host}`,
  media: {
    constraints: { audio: true, video: false },
    remote: { audio: audioElement },
  },
  userAgentOptions: {
    authorizationUsername: settings.username,
    authorizationPassword: settings.password,
    sessionDescriptionHandlerFactoryOptions: {
      peerConnectionConfiguration: {
        iceServers: [],
      },
    },
  },
  sendDTMFUsingSessionDescriptionHandler: true,
  delegate: {
    onRegistered: () => callbacks.onSipStatus("registered"),
    onUnregistered: () => callbacks.onSipStatus("unregistered"),
    onServerConnect: () => callbacks.onSipStatus("connecting"),
    onServerDisconnect: (error) => callbacks.onSipStatus("error", error?.message),
    onCallReceived: () => {
      // Access simpleUser.session to get caller ID
      callbacks.onCallStatus("incoming", callerUri);
    },
    onCallCreated: () => callbacks.onCallStatus("calling"),
    onCallAnswered: () => callbacks.onCallStatus("connected"),
    onCallHangup: () => callbacks.onCallStatus("ended"),
  },
});

await simpleUser.connect();
await simpleUser.register();
```

**Validate**: Import SimpleUser, build succeeds, no TS errors.

### Step 2 — Update PhonePage with audio element and new state machine

Key changes to PhonePage.tsx:
- Add `<audio ref={audioRef} autoPlay playsInline />` in JSX (hidden, for remote audio)
- Create SoftphoneClient in useEffect, pass `audioRef.current`
- State: `sipStatus`, `callStatus`, `callerInfo`, `isMuted`, `callDuration`
- Call duration timer: `setInterval` when `callStatus === "connected"`, clear otherwise
- Mic permission check before first `client.call()` using `navigator.mediaDevices.getUserMedia`
- Redirect to `/settings` if no localStorage settings
- Keyboard listener: DTMF only when connected, digits accumulation when idle
- Pass full `callStatus` to CallControls (no more collapsing ringing→calling)

**Validate**: Phone page renders, connects to Grandstream, shows "Registered".

### Step 3 — Update CallControls for full state machine + mute

Expand CallControls to handle all 6 call states:

| State | UI |
|-------|-----|
| `idle` | Call button (enabled if digits), Hangup (disabled) |
| `calling` | Cancel button (enabled) |
| `ringing` | Cancel button (enabled), "Ringing..." label |
| `incoming` | Accept (green) + Reject (red) buttons |
| `connected` | Hangup + Mute toggle |
| `ended` | All disabled, "Call ended" |

New props: `callStatus`, `callerInfo`, `isMuted`, `onMute`, `onAnswer`, `onDecline`

**Validate**: Buttons enable/disable correctly per state.

### Step 4 — Update DialDisplay and DialKey

**DialDisplay**: Accept `callStatus` and `callerInfo` props. Show:
- idle/ended: dialed digits
- calling/ringing: dialed number
- incoming: caller ID
- connected: caller info + duration

**DialKey**: Add `disabled` prop. Disabled during calling/ringing/incoming/ended. Enabled during idle (digit entry) and connected (DTMF).

**Validate**: Display shows correct info per state, keys disabled appropriately.

### Step 5 — Update PhonePage styles

Add to PhonePage.module.css:
- `.timer` — call duration display (MM:SS)
- Incoming call panel animation (pulsing border)
- Mute button active state

**Validate**: Full visual flow works — register → dial → call → connected → hangup.

### Step 6 — End-to-end test with Grandstream

1. Start backend: `uvicorn app.main:app --reload --port 8000`
2. Start frontend: `npm run dev`
3. Go to Settings, enter: host=10.23.91.10, SIP port=5060, WS port=8088, ext=3601, pw=GrandStream
4. Save, go to Phone page
5. Verify: SIP badge shows "Registered", extension shows online on Grandstream admin
6. Dial another extension, press Call → verify ring and audio
7. Call from another phone to 3601 → verify incoming call UI, accept, audio both ways
8. Test DTMF during call (dial into IVR)
9. Test mute toggle
10. Test hangup from both sides
11. Test network reconnection (disconnect WiFi briefly)

---

## Risks and Mitigation

| Risk | Mitigation |
|------|------------|
| SimpleUser still fails to register | Check browser console for SIP messages. Verify `authorizationUsername` matches exactly. Try adding `supportedOptionTags: ["outbound"]` to userAgentOptions. |
| No audio after call connects | Verify `<audio>` element has `autoPlay` and is in DOM before SimpleUser construction. Check `peerConnection.getReceivers()` has tracks. |
| Mic permission denied | Check `navigator.permissions.query({name: "microphone"})` before call. Show clear error with instructions to reset in browser settings. |
| ICE gathering timeout on LAN | Set `iceGatheringTimeout: 1500` (down from 5000). With `iceServers: []`, gathering completes in <100ms. |
| DTMF not working on IVR | Verify `sendDTMFUsingSessionDescriptionHandler: true`. Check SDP has `telephone-event` payload type. |
| Browser blocks WebRTC on non-HTTPS | Dev server on `localhost` is treated as secure context. For non-localhost, must use HTTPS. |

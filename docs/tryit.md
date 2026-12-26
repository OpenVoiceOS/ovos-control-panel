# Try it

<!-- agent-hint
covers: the Try it page, its test sentence, the voice test and the live activity
source: ovos_webui/pages/tryit/, ovos_webui/events.py
generated: no
verify: grep -q "recognizer_loop:wakeword" ovos_webui/events.py && grep -q "MAX_EVENTS = 100" ovos_webui/events.py
see: intents.md, skills.md
-->

The Try it page sends a sentence to the device and shows what the device does
with it. Use it to test a skill or a voice without the microphone.

![The Try it page](img/tryit-wide.png)

![The same page on a phone](img/tryit-mobile.png)

## Common tasks

- **Test a skill.** Type a sentence, press **Send it** and read the answer.
- **Hear the voice.** Press **Speak it out loud**.
- **See what the device hears.** Say the wake word near the device, reload the
  page and read **Live activity**.

## Ask the device

The sentence goes on the message bus as `recognizer_loop:utterance`. The
listener sends the same message after it turns your speech into text. The page
then shows:

- the skill that handled the sentence;
- each sentence that the device said as an answer;
- or that no skill knew what to do with it.

The device also speaks the answer. The page waits eight seconds for it, and
takes one test at a time.

## Hear the voice

**Speak it out loud** sends a `speak` message. The sound comes out of the device,
not out of your browser.

## Live activity

The page shows the voice traffic that the panel kept: the wake word, the
listening, what the device heard and what it said. It asks for more every two
seconds, and stops after an answer with no events
([issue #233](https://github.com/OpenVoiceOS/ovos-control-panel/issues/233)).
Reload the page to see later events. **Pause updates** stops the list.

The panel keeps the last 100 events as text. It keeps no audio.

## This page needs a token

A test sentence is a command to the device. Both buttons and the live feed need
the access token, also on `127.0.0.1`. See [Security](security.md).

## If it doesn't work

"No skill knew what to do with that" means that no skill matched. Say it in a
different way, or look at the [Skills](skills.md) page. See also
[Troubleshooting](troubleshooting.md).

---
[← Dashboard](dashboard.md) · [Home](index.md) · [Next →](controls.md)

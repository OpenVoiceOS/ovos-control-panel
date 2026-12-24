# Intents

<!-- agent-hint
covers: the Intents page: the dry run, the active skills and the list of intents
source: ovos_webui/intents.py, ovos_webui/pages/intents/
generated: no
verify: grep -q "intent.service.intent.get" ovos_webui/intents.py && grep -q "ovos.intent.list" ovos_webui/intents.py && grep -q "ovos.intent.describe" ovos_webui/intents.py
see: tryit.md, skills.md
-->

The Intents page shows what the device understands. Use it to find out why a
sentence does not reach the skill that you expect.

![The Intents page](img/intents-wide.png)

![The same page on a phone](img/intents-mobile.png)

## Try a sentence

Type a sentence and press **Test**. The page shows the skill, the intent, what
matched it and the handler. The device does not answer and does not run the
skill. When nothing matches, the page says so. When the intent service does not
answer, the page says so.

## Active skills

The list shows the skills that can handle what you say next, the most recent
first. Such a skill can answer a follow-up without the wake word. Press
**Deactivate** to remove a skill. Type a skill id and press **Activate** to add
one. This changes what the device does.

## All intents

The list shows each intent on the device, with its skill, its language and how
it matches. An intent that is off has an **off** mark. Filter by skill id and
press **Reload**. **Definition** shows the full registration.

## This page needs a token

The page needs the access token. Set one on the [Setup](setup.md) page or the
[Control panel page](security.md#the-token). See [Security](security.md).

---
[← Translate a skill](translate.md) · [Home](index.md) · [Next →](transformers.md)

# Set up this device

<!-- agent-hint
covers: the Setup page, its six steps and a distribution's own guide
source: ovos_webui/pages/setup/, ovos_webui/static/app.js
generated: no
verify: python3 docs/check_examples.py
see: getting-started.md, security.md
-->

The Setup page takes a new device to a first conversation. You can change
everything that it sets later, on the other pages.

![The Setup page](img/setup-wide.png)

![The same page on a phone](img/setup-mobile.png)

## The steps

1. **Access token.** Type a token and press **Set token**.
2. **Your language.** Choose a language and press **Save**. The panel writes
   `lang` into your configuration.
3. **Ears and voice.** The page lists the plugins that OpenVoiceOS recommends
   for that language. Press **Install** on each one that you need. A panel that
   runs next to the assistant first checks what the install would change. See
   [Before an install](plugins.md#before-an-install).
4. **Hear it speak.** Press **Speak it out loud**. The device says a test
   sentence.
5. **Try a question.** A link opens the [Try it](tryit.md) page.
6. **Say your wake word.** Press **Listen for my wake word**, then say it. The
   page reports when the device hears it.

An install needs the access token. See [Security](security.md).

## A distribution's own guide

Without configuration, the page shows the panel's own steps. A distribution can
choose its own steps in `mycroft.conf`, as it chooses the
[menu and the look](pages.md#configuration):

```json
{
  "webui": {
    "setup": {
      "steps": ["language", "voice", "house", "speak", "tryit"],
      "intro": "house.setup.intro"
    }
  }
}
```

- **The panel's own steps** are `token`, `language`, `voice`, `speak`, `tryit`
  and `wake`. Leave out the steps that the device does not need. Put them in the
  order that you want.
- **A described page as a step.** Any other id is a page described in a
  [`controlpanel.json`](guide-pages.md), such as `house` in the example. The
  guide draws its blocks under the heading of the page. The blocks talk to the
  skill or plugin with the same checks as on the page itself.
- **`intro`** is a label from the strings of one of those pages, for the line
  at the top. It can also be `{"key": ..., "label": ...}` with its English text.

The guide holds at most 12 steps. The panel leaves out a step that it cannot
show, such as an unknown id or a page that is turned off. The About page names
it. When the panel can show none of the steps, the guide is the panel's own.

`GET /api/setup/guide` gives the same steps to
[another user interface](for-other-uis.md#the-setup-guide).

## If it doesn't work

See [Troubleshooting](troubleshooting.md).

---
[← Getting started](getting-started.md) · [Home](index.md) · [Next →](dashboard.md)

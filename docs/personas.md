# Personas

<!-- agent-hint
covers: the Personas page: make, edit, test and select a persona
source: ovos_webui/personas.py, ovos_webui/pages/personas/
generated: no
verify: grep -q "PERSONA_TIMEOUT = 30.0" ovos_webui/personas.py ovos_webui/pages/personas/api.py && grep -q "\"intents\", \"persona\", \"default_persona\"" ovos_webui/personas.py ovos_webui/pages/personas/api.py
see: plugins.md
-->

A persona decides who answers your questions. It tries a list of answer sources,
in order, until one of them can answer. The page makes and edits personas. It
needs the `ovos-persona` package, which you install from a terminal.

![The Personas page](img/personas-wide.png)

![The same page on a phone](img/personas-mobile.png)

## Common tasks

- **Make a persona:** press **Make a new persona**, add answer sources and press
  **Save**.
- **Select the persona that answers:** choose it and press **Use this persona**.
- **Test a persona:** save it, then ask a question under **Try it**.

## Choose or make one

The **Persona** list picks the persona to edit. **Delete this persona** removes
it and keeps a backup.

## Name

- **File name:** letters, digits, dot, dash and underscore.
- **Shown name:** the name that people see.
- **Catch phrase:** optional.
- **Memory:** an optional memory plugin.

## Answer sources, in order

Add the answer sources and put them in order with **Up**, **Down** and
**Remove**. The first one that can answer wins. The page marks a source that is
not installed. Install it on the [Plugins](plugins.md) page.

**Advanced settings** is a JSON box for a source that needs a key or a model
name.

## Save and try

**Save** checks that the persona has a name and at least one answer source,
with no source twice. It does not refuse a source that is not installed.

**Try it** sends your question to the saved persona, so save your edits first.
The panel waits 30 seconds for the answer.

## Make a persona answer

**Use this persona** writes the persona name into
`intents.persona.default_persona` in your configuration. The persona service
reads the persona files when it starts, so restart the OpenVoiceOS services
after you make a persona. Restart them also when the old persona still answers
after a change.

`ovos-persona` 0.10.0a1 and newer reads `intents.ovos-persona-pipeline-plugin`
before `intents.persona`. When your configuration has that section, set
`default_persona` there.

## If it doesn't work

See [Troubleshooting](troubleshooting.md).

---
[← Transformers](transformers.md) · [Home](index.md) · [Next →](plugins.md)

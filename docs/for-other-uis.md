# For other user interfaces

<!-- agent-hint
covers: how another user interface draws a controlpanel.json, through the panel API or straight from the bus
source: ovos_webui/described.py, ovos_webui/service.py
generated: no
verify: grep -q "@r.api.post(\"/query\")" ovos_webui/described.py && grep -q "@r.privileged.post(\"/form\")" ovos_webui/described.py && grep -q "@r.api.get(\"/provider\")" ovos_webui/described.py && grep -q "@r.privileged.post(\"/module/test\")" ovos_webui/described.py
see: controlpanel-json.md, security.md
-->

A `controlpanel.json` is data, not code, so a different user interface can draw
it: Home Assistant, a phone app or a text screen. The format is in the
[reference](controlpanel-json.md).

There are two ways in:

- **Through the panel.** The panel finds, checks and translates the page. You
  draw it and send through the API of the panel. This is the simple way when the
  panel runs on the device.
- **Straight from the package and the bus.** You read the file yourself and talk
  to the skill over the message bus. Then you make the checks that the panel
  makes.

## Through the panel

Send the access token as `Authorization: Bearer <token>`. When a token is set,
each request needs it, and the panel answers `401` without it. A `POST` with no
`Authorization` header and no header that shows its origin gets `403`. A route
marked **token** answers `403` when the device has no token.

### The pages

`GET /api/pages` lists the pages of the menu: `id`, `path`, `title`, `group`,
`package`, `version` and `described`. A `described` page comes from a
`controlpanel.json`, and you can draw it.

`GET /api/cp/<id>/page?lang=da` gives the page as the panel checked it:

```json
{
  "lang": "da",
  "page": {
    "id": "jamband",
    "blocks": [
      {"type": "text", "ref": "b0", "text": {"key": "jamband.intro"}},
      {"type": "list", "ref": "b1", "query": "ovos.jamband.jams.list", "items": "jams",
       "key": "id", "title": "{name}", "actions": [{"ref": "b1.a0", "label": {"key": "common.play"}, ...}]}
    ],
    "en": {"jamband.intro": "Play along with ..."}
  },
  "strings": {"jamband.title": "Jam band", "jamband.intro": "Spil med ..."}
}
```

Each part that you can act on has a `ref`. A label is `{"key"}`. Look it up in
`strings`, then in `page.en`, then in the common words of the panel
(`common.play`). The panel does not fill in labels, because a label can hold
values from an answer. See [Templates](controlpanel-json.md#templates).

### Asking and acting

Each described page answers on the same routes, with its id in the path. An
unknown page, or a page turned off in `webui.pages.disabled`, answers `404`.

| Request | Body | Does |
| --- | --- | --- |
| `POST /api/cp/<id>/query` | `{"ref": "b1", "params": {"period": "week"}}` | Asks the `query` of a status, a list or a job. `params` are the values of the `choice` blocks. A list that listens returns `{"items": [...]}`. |
| `POST /api/cp/<id>/act` (token) | `{"ref": "b1.a0", "key": "<row key>"}` | Sends an action, or a rename with `"value"`. |
| `POST /api/cp/<id>/act-open` | the same | Sends an action marked `"privileged": false`. |
| `POST /api/cp/<id>/act-install` | the same | Installs a package: an action with `"install": true`, which only a list made from a `packages` block has. The answer is a job's (`state`, `text`). |
| `GET /api/cp/<id>/download?ref=b1.a1&key=...` | | A download. `download-locked` needs the token. |
| `POST /api/cp/<id>/options` | `{"ref": "b3.form", "field": "voice"}` | The `options_from` of a select. |
| `GET /api/cp/<id>/voices?ref=...&field=...&lang=da` | | The voices of a plugin for a language. |
| `GET /api/cp/<id>/form?ref=b3.form` | | The values of a form. A password comes as `{"set": true}`. |
| `POST /api/cp/<id>/form` (token) | `{"ref": "b3.form", "values": {...}}` | Saves a form after it checks each value. |
| `POST /api/cp/<id>/upload` (token) | multipart: `ref`, `file` and the field | An upload. |
| `GET /api/cp/<id>/module?ref=b2.module` | | Whether the plugin of a `module` block is in use. |
| `POST /api/cp/<id>/module` (token) | `{"ref": ..., "as": "module"}` or `"fallback_module"` | Selects the plugin. |
| `POST /api/cp/<id>/module/test` (token) | `{"ref": ..., "text": "...", "lang": "da"}` | Speaks a sentence with the voice in use. |
| `GET /api/cp/<id>/provider?ref=...` | | Whether a media provider is on. |
| `POST /api/cp/<id>/provider` (token) | `{"ref": ..., "enabled": true}` | Turns a media provider on or off. |

A `ww` module takes `"as": "wake_word"` and the `"word"`.
`module/test` answers `409` when the plugin is not the voice in use.

An error is an HTTP status with `{"detail": ...}`. `400` means a value that the
file does not allow, or the `error` of the skill. `401` means that the token is
missing or wrong. `403` means one of these:

- the device has no token;
- a `POST` did not show where it comes from (see
  [Requests from other sites](security.md#requests-from-other-sites));
- a part that needs the token went to `act-open` or `download`.

`504` means that the skill did not answer.

### The Setup guide

`GET /api/setup/guide` gives the steps of the Setup guide, as the distribution
chose them ([webui.setup](setup.md#a-distributions-own-guide)):

```json
{"custom": true, "intro": {"key": "house.setup.intro", "label": "..."},
 "steps": [{"id": "language"},
           {"id": "house", "heading": "Devices in the house", "heading_key": "house.heading",
            "page": {"id": "house", "blocks": [...], "en": {...}}},
           {"id": "tryit"}],
 "problems": []}
```

A step with a `page` is a described page. Draw its blocks as above, and ask and
act under `/api/cp/<id>/`. The other ids are steps of the panel (`token`,
`language`, `voice`, `speak`, `tryit`, `wake`). Draw your own for those, and
skip the rest. `custom` is false when the device has no guide of its own.

### A skill's settings

A skill with only a `settingsmeta.json` also has its form in the API.
`GET /api/skills/<skill id>?lang=da` returns it as `form`, with the texts in that
language. See
[Settings in your language](skills.md#settings-in-your-language).

## Straight from the package and the bus

### Finding the files

The file is `controlpanel.json` at the root of the code of an installed package,
with `locale/<lang>/controlpanel.json` beside it. See
[Where the files go](controlpanel-json.md#where-the-files-go). Look in the
packages that are skills or plugins, and do not import them to find the file.

The pages that the panel brings are in `ovos_webui/bundled/<package>/`, with the
versions that they are for in `for`. A package with more than one page names the
others in `pages` (see
[More than one page](controlpanel-json.md#more-than-one-page)).

Draw the format version that you know (`"controlpanel": 1`). Show an unknown
block as "needs a newer version".

### Talking to the skill

Each part names its message in the file. Send it on the bus and wait up to ten
seconds for the answer, the type with `.response` (`message.response()`).

| Part | Send | Data |
| --- | --- | --- |
| status, list | `query` | the choice values |
| list that listens | nothing: listen to the `listen` messages and keep the latest per `key` | |
| action | `send` | the `data` of the action, the row `key` field and the choice values |
| action with `"answer": false` | `send`, without a wait | the same |
| download | `download` | the row key. The `file.data` field of the answer is base64. |
| rename | `rename.send` | the row key and the new text in `rename.field` |
| form that saves with `send` | `save.send` | the values. `query` reads them. |
| upload | `send`, once per 512 KB part | `upload`, `name`, `part`, `parts`, `data` and the field |

A form that saves in `config` or `settings` does not go to the skill. Write the
values yourself in the section of the plugin in the user `mycroft.conf`, then
send `save.reload` with `{"config": <section>}`. Or write them in the
`settings.json` of the skill. A `module` block reads and writes `tts.module` or
`stt.module` and its fallback. A block of the kind `ww` reads `hotwords`, and
reads and writes `listener.wake_word`.

### The checks you take on

The panel holds a page to its word. Without the panel, do the same:

- send only messages under the `bus` prefix of the page, never under a reserved
  one. A page that the panel brings can also name exact `messages`, under any
  prefix. Send those too. When such a page has no `bus`, send only those;
- send only the data that the file declares, each value checked against its
  field;
- write a form only in the place of the package;
- ask before an action that destroys something;
- show what a skill answers as text, never as HTML;
- keep changes behind your own sign in.

The [JSON Schema](controlpanel.schema.json) checks the shape of a file. The
rules above are what the panel adds.

---
[← Pages](pages.md) · [Home](index.md)

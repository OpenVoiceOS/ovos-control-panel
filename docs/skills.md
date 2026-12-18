# Skills

Skills are what the device can do: tell the time, answer a question, play
music. The Skills page lists the skills on the device, opens one to show what
it does and to change it, and finds new ones to install.

![The Skills page](img/skills-wide.png)

![The same page on a phone](img/skills-mobile.png)

## Common tasks

- **Find out what the device can do**: open **My skills** and scroll, or type
  in the filter.
- **Change how a skill behaves**: open the skill and fill in its settings.
- **Turn a skill off without removing it**: open the skill and press
  **Turn it off**.
- **Install a new skill**: open **Find more**, search, open the result and
  press **Install**.
- **Update or remove a skill**: open the skill and press **Update** or
  **Remove**. A skill with a newer version says so in the list.

## My skills

The list shows every skill installed on the device, with its name, its icon if
it has one, and the one-line description from the skill itself. A badge marks a
skill that is turned off or has an update. The filter finds a skill by name or
by a word in its description.

The list comes from the packages installed on the device and the skill settings
directory. It needs no network.

## A skill, opened

Press a skill to open it. The page shows:

![A skill, opened](img/skills-detail.png)


- the name, the icon and the description
- the author, the version, and links to the source code and to PyPI
- **Try saying**: example sentences the skill answers, in the device's
  language when the skill has them
- **Update**, **Remove**, and **See what it understands**, which opens the
  skill's intents on the [Intents](intents.md) page
- whether the skill is on, with a button to turn it off or back on
- its settings, if it has any

The description, author, icon and examples come from the skill's own
`skill.json` and from its package on PyPI. A skill that ships neither shows what
it can.

**All skills** goes back to the list. The address of an opened skill can be
bookmarked: `/skills#<skill id>` opens that skill directly.

## Find more

**Find more** searches PyPI for skills that load in OpenVoiceOS. Type a name or
a word, such as `weather` or `home assistant`, and press **Search**. A result
that is already installed says so. Open a result to see the same details as an
installed skill before you install it.

PyPI has many packages named `skill-something` that have nothing to do with
OpenVoiceOS. The page leaves out any package that registers no skill and
depends on no OpenVoiceOS package, so those are never offered. `/skills#find`
opens this tab directly.

### What is in the OVOS release

OpenVoiceOS publishes, per channel, which packages belong to its release and
which versions go together ([ovos-releases](https://github.com/OpenVoiceOS/ovos-releases):
`constraints-stable.txt`, `-testing`, `-alpha`). The device's installer
installs against one of them: `skills.installer.constraints`, or the stable one
when nothing is set. The search reads the same file:

- **Show: What is in the OVOS release** (the default) lists what belongs to
  that release, and what is installed.
- **Show: Everything on PyPI** lists all of it, and says that none of it is
  checked: not whether it works with the device's versions, nor whether anyone
  still looks after it.
- Each result says **in the OVOS release** (with the release's name) or
  **not checked**.

When OpenVoiceOS moves a package into or out of its release, the page follows
by itself. If the file cannot be read, everything is shown and the page says
why. The file is read again every six hours.

### Stores

A store is a list of skills and plugins that someone has checked for a kind
of device: a distribution's own (a list of what works on its devices), or a
catalogue you trust. Add one on the **Control panel** page under **Stores**,
with a name and the https address of its list; each becomes a choice under
**Show**, between the OVOS release and everything on PyPI, in the order you
set. The panel comes with none.

- Its results show the store's own name, description and examples, in your
  language when the store has them, and **found working by the store** when
  it says so.
- What the store says is archived, broken or not on PyPI is not shown, nor
  anything the panel would not take as an OVOS package.
- Each result still says whether it is in the OVOS release, and the installer
  still checks the versions before it installs.
- Two list formats are read: a list with texts per language (`package`,
  `kind`, `texts`, `status`) and ovos-klondike-mercantile's (the same two as
  ovos-skill-store). A list is read again every six hours; a store that cannot
  be reached says so.

#### One store for more than one kind of device

A distribution may have more than one kind of device – say one that runs in a
browser and one that runs on a server – and one store for all of them. A
record in the list with texts may then say where it applies, and how it did
there:

```json
{"package": "ovos-stt-plugin-example", "kind": "stt", "status": "works",
 "where": ["server"], "status_by_where": {"server": "works"}, "texts": {}}
```

The distribution sets the kind of device in the store's entry in its
configuration:

```json
{"webui": {"stores": [{"name": "My store", "url": "https://…/skills.json", "device": "server"}]}}
```

That panel then offers only the records whose `where` includes `server`, each
with its `server` result. The kinds are just names the store and the
distribution agree on (lower-case letters, digits, `-` and `_`); the panel
knows none of them. A store without `device`, or a record without `where`, is
not filtered.

Installing a skill changes the software on the device, so it **always needs a
token**. See [security.md](security.md). The skills service rescans about every
thirty seconds and loads a newly installed skill on its own.

## Before an install

When the control panel runs next to the assistant, it first asks pip what the
install would do, without doing it. If the install would downgrade an
OpenVoiceOS package that is already on the device, or would fail, the page
lists that and asks before it goes ahead. This applies to plugins too. See
[plugins.md](plugins.md).

## Settings

A skill keeps its settings in:

```
<XDG config>/<base>/skills/<skill id>/settings.json
```

This is the same path that `ovos-workshop` uses, so a change here is what the
skill reads.

A skill can ship a `settingsmeta.json` or a `settingsmeta.yaml` that describes
its fields. When it does, the page shows a form with a label for each field.
When it does not, the page builds a form from the values already in
`settings.json`, with `ovos_workshop.settings.settings2meta`, and says so.

The form shows settingsmeta's sections with their names as headings, text,
number, password, checkbox and select fields (options as
`"Label|value;Label|value"`), and `label` fields as notes. A password is never
shown: an empty field keeps the one there is.

### Settings in your language

settingsmeta has one text per field, usually in English. A skill can give the
texts in other languages in `locale/<lang>/controlpanel.json`, the same file a
[described page](controlpanel-json.md) uses, by the field's name:

```json
{
  "settings.section.Radio": "Radio",
  "settings.station": "Radiostation",
  "settings.station.hint": "Som stationen selv kalder sig",
  "settings.quality.option.320": "Høj"
}
```

The page uses the reader's language, then English, then the text in
settingsmeta, so settingsmeta stays the plain OVOS standard. The form, with the
texts chosen, is also in `GET /api/skills/<skill_id>?lang=<lang>` as `form`, so
another user interface can draw the same.

A skill with settingsmeta and no page of its own also gets a settings page
from the panel, under **Skill settings** in the menu: the same form as a
[described page](controlpanel-json.md#pages-the-panel-brings), so a device's own
screen (ovos-gui-web, ovos-gui-tui) can show it too.

A skill with a [page of its own](guide-pages.md) can describe its settings there
instead, with a `form` that saves `{"settings": true}`: the same
`settings.json`, with what that format adds (web addresses, required fields,
limits, fields shown only when another is set).

A key that the form does not cover stays in the file. The page names those keys,
and you can edit them with **Edit as JSON**. Keys that start with an underscore
are internal, and the page leaves them alone.

Every save first copies the old `settings.json` into a `.ovos-webui-backups`
directory beside it. The last 20 copies are kept.

The skill id in the address is checked before it reaches the file system. It
must be a plain name: letters, digits, dot, dash and underscore. A name with a
slash, a parent reference, a null byte or a leading dot is refused. The path
that comes out of the check is then checked again against the skills directory.

## Turning a skill off

Off means the skill id is added to `skills.blacklisted_skills` in your
configuration layer: the skill stays installed and keeps its settings, it just
does not load.

Turning a skill on takes effect on its own: the skills service re-reads the
list about every thirty seconds and loads anything no longer blocked. Turning
one off only stops it loading next time, because nothing unloads a skill that
is already running, so it keeps answering until the OVOS services restart. The
page says which of the two happened.

## The old Abilities page

The Abilities page is now part of this page. `/abilities` takes you here.

## If it doesn't work

If a skill you installed is missing from the list, give the skills service half
a minute, then check the [Dashboard](dashboard.md). If Find more finds nothing,
the device may not reach PyPI. For anything else, see
[troubleshooting.md](troubleshooting.md).

---
[← Voice and language](voice-settings.md) · [Home](README.md) · [Intents →](intents.md)

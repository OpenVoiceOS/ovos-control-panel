# Skills

<!-- agent-hint
covers: the Skills page, All about skills, skill settings, stores and the on/off switch
source: ovos_webui/pages/skills/, ovos_webui/skillsio.py, ovos_webui/release.py, ovos_webui/stores.py
generated: no
verify: grep -q "constraints-stable.txt" ovos_webui/release.py && grep -q "TTL = 6 \* 3600" ovos_webui/release.py
see: plugins.md, guide-pages.md
-->

Skills are what the device can do, such as tell the time or play music. These
pages list the skills on the device, change them and find new ones.

The panel has three places for skills, all in the advanced part of the menu:

- **Skills** (`/skills`) lists the installed skills and finds new ones.
- **All about skills** (`/skills-all`) opens one skill, with its details and its
  settings.
- **Skill settings** holds a settings page for each skill that describes its
  settings and has no page of its own.

![The Skills page](img/skills-wide.png)

![The same page on a phone](img/skills-mobile.png)

## Common tasks

- **Find out what the device can do:** open **Skills** and scroll, or type in
  the filter.
- **Turn a skill off and keep it:** press **Turn it off** on its row.
- **Install a skill:** find it under **Find more** and press **Install**.
- **Update or remove a skill:** press **Update** or **Remove** on its row.
- **Change how a skill behaves:** open it on **All about skills** and fill in its
  settings.

## The list

The list shows each installed skill with its name and description, whether it
is on, and a newer version when there is one. The filter finds a skill by its
name or its description. The panel builds the list from the installed packages
and the skill settings folder. To find newer versions it asks PyPI.

## A skill, opened

On **All about skills**, press a skill to open it.

![A skill, opened](img/skills-detail.png)

The page shows:

- the name, the icon and the description;
- the author, the version, and links to the source code and to PyPI;
- **Try saying**: example sentences from the skill, in the language of the
  device when the skill has them;
- **Update**, **Remove**, and **See what it understands**, which opens the
  [Intents](intents.md) page;
- whether the skill is on, with a button to change that;
- its settings.

The details come from the `skill.json` of the skill and from the metadata of
its installed package. For a skill that is not installed, the panel reads both
from PyPI. The address `/skills-all#<skill id>` opens one skill directly.

## Find more

**Find more** finds skills that are not installed.

- On **Skills**, without a search word it lists the skills of the OVOS release.
  With a search word it searches all of PyPI. When a [store](#stores) is set, it
  searches the first store instead.
- On **All about skills**, choose where to look under **Show**. The address
  `/skills-all#find` opens this list.

The page leaves out a PyPI package named `skill-*` that depends on no
OpenVoiceOS, Neon or Mycroft package. It does not check a package named
`ovos-skill-*`.

### The OVOS release

OpenVoiceOS publishes, for each channel, the packages of its release and the
versions that go together
([ovos-releases](https://github.com/OpenVoiceOS/ovos-releases): the
`constraints-<channel>.txt` files). The panel reads the file that the installer
of the device uses, `skills.installer.constraints`, or the stable file when
nothing is set.

- **What is in the OVOS release** lists the packages of that file and the
  installed packages.
- **Everything on PyPI** lists all of them. The page says that nothing checked
  them.
- Each result says **in the OVOS release** or **not checked**.

The panel reads the file again after six hours. When it cannot read the file, it
shows all results.

### Stores

A store is a list of skills and plugins that someone checked for a kind of
device. Add one on the **Control panel** page under **Stores**, with a name and
the https address of its list. The panel comes with no store.

- A store is a choice under **Show**. The stores come before the OVOS release,
  and the first store is selected.
- The results show the name, the description and the examples from the store,
  and **found working by the store** when the store says so.
- The panel leaves out what the store marks as archived, broken or not on PyPI,
  and what it does not accept as an OpenVoiceOS package.
- The panel reads two list formats: a list with texts for each language
  (`package`, `kind`, `texts`, `status`) and the format of
  ovos-klondike-mercantile (`package_name`, `component_type`, `archived`,
  `on_pypi`).
- The panel reads a list again after six hours. At most eight stores are read.

#### One store for more than one kind of device

A record in the list with texts can say where it applies and how it did there:

```json
{"package": "ovos-stt-plugin-example", "kind": "stt", "status": "works",
 "where": ["server"], "status_by_where": {"server": "works"}, "texts": {}}
```

The distribution sets the kind of device on its store entry:

```json
{"webui": {"stores": [{"name": "My store", "url": "https://example.org/skills.json", "device": "server"}]}}
```

That panel then offers only the records whose `where` includes `server`, with
the result for `server`. The panel filters nothing for a store without `device`
or a record without `where`.

## Install a skill

An install changes the software on the device and always needs a token. See
[Security](security.md). The skills service looks for new skills every 30
seconds.

On **All about skills**, a panel that runs next to the assistant first checks
what the install would change. See
[Before an install](plugins.md#before-an-install).

## Settings

A skill keeps its settings in:

```
<XDG config>/<base>/skills/<skill id>/settings.json
```

A skill can describe its fields in `settingsmeta.json` or `settingsmeta.yaml`.
The page then shows a form. Without such a file, the panel builds a form from the
values in `settings.json` with `ovos_workshop.settings.settings2meta`, and says
so.

The form shows the sections of the settingsmeta file, text, number, password,
checkbox and select fields, and notes. The form never shows a password. An empty
password field keeps the password that is there. **Edit as JSON** shows every
value in the file, passwords included.

A key that the form does not cover stays in the file. The page names those keys,
and **Edit as JSON** changes them. A save merges your values into the file, so a
key that you delete in the JSON stays in the file.

Each save first copies the old `settings.json` into `.ovos-webui-backups` beside
it. The panel keeps the last 20 copies.

The panel accepts a skill id only when it is a plain name: letters, digits, dot,
dash and underscore, with no leading dot.

### Settings in your language

A settingsmeta file has one text for each field. A skill can give the texts in
other languages in `locale/<lang>/controlpanel.json`, by the name of the field:

```json
{
  "settings.section.Radio": "Radio",
  "settings.station": "Radiostation",
  "settings.station.hint": "Som stationen selv kalder sig",
  "settings.quality.option.320": "Høj"
}
```

The page uses the language of the reader, then English, then the text in
settingsmeta. `GET /api/skills/<skill id>?lang=<lang>` gives the same form as
`form`, so [another user interface](for-other-uis.md) can draw it.

A skill with a [page of its own](guide-pages.md) can describe its settings
there, with a `form` that saves `{"settings": true}`.

## Turn a skill off

Off means that the skill id is in `skills.blacklisted_skills` in your
configuration. The skill stays installed and keeps its settings.

- A skill that you turn on loads within a minute.
- A skill that you turn off keeps answering until the OpenVoiceOS services
  restart.

The panel learns the id of a skill from its settings folder. Turn a skill off
after it has run once.

## The old address

`/abilities` takes you to the Skills page.

## If it doesn't work

When a skill that you installed is not in the list, wait half a minute and look
at the [Dashboard](dashboard.md). When **Find more** finds nothing, check that
the device can reach PyPI. See also [Troubleshooting](troubleshooting.md).

---
[← Voice and language](voice-settings.md) · [Home](index.md) · [Next →](backup-restore.md)

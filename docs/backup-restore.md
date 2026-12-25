# Backup and restore

<!-- agent-hint
covers: the Backup page, the two kinds of backup, restore and earlier saves
source: ovos_webui/backupio.py, ovos_webui/pages/backup/, ovos_webui/fsutils.py
generated: no
verify: grep -q "MAX_UNPACKED_BYTES = 64 \* 1024 \* 1024" ovos_webui/backupio.py && grep -q "MAX_MEMBERS = 5000" ovos_webui/backupio.py
see: security.md
-->

The Backup page saves the settings of the device to a file and puts them back.

![The Backup and restore page](img/backup-wide.png)

![The same page on a phone](img/backup-mobile.png)

## Common tasks

- **Before a large change:** press **Download settings** and keep the file in a
  different place from the device.
- **Move to a new device:** download a file on the old device, then restore it
  on the new one.
- **Undo one change:** use **Go back to an earlier save**.

## Two kinds of backup

| Button | What the file holds | Passphrase |
| --- | --- | --- |
| **Download settings** | `mycroft.conf` of your user and the `settings.json` of each skill. | Optional. |
| **Download everything** | The settings, plus the other text files of your configuration folder, the text files in the folders of your data folder whose names start with `mycroft`, `ovos`, `openvoiceos` or `emkay`, and a list of the installed skills and plugins. | Required. |

The settings file holds `mycroft.conf` as it is, with the access token and any
keys in it. Keep the file safe.

**Download everything** leaves out models, caches, downloads and hidden files. It
takes only text files of 1 MB or less, and it stops at 32 MB.

The browser locks a file with your passphrase before it saves it, as
`.ovosbackup`. The device never gets the passphrase. Without the passphrase you
cannot open the file.

The file name is `ovos-backup-settings-<time>.tar.gz` or
`ovos-backup-everything-<time>.tar.gz`, with the time in UTC.

## Put a backup back

1. Choose the file. A locked file asks for its passphrase.
2. The page shows what is **In the file**. Nothing changes yet. The panel keeps
   the upload for 30 minutes.
3. Press **Restore this file** and confirm, or press **Choose another file**.

The panel copies each file that it replaces into `.ovos-webui-backups`. It leaves
files that already match. It lists the skills and plugins of the backup that are
not on this device, and it does not install them.

## What a restore refuses

The panel checks the whole archive before it writes. It writes nothing when one
member fails:

- a link or a special file;
- an absolute path, or a path with `..`;
- a file that the kind of backup does not hold;
- a skill id that is not a plain name;
- a member larger than 1 MB, more than 5000 members, or more than 64 MB after
  unpack;
- a file that is not a gzip tar archive;
- a configuration or a settings file that is not a JSON mapping.

The panel accepts an upload of 16 MB or less.

## Go back to an earlier save

Each save from the panel first copies the old file into a `.ovos-webui-backups`
folder beside it. The panel keeps the last 20 copies of each file.

Under **Advanced**, the list **Go back to an earlier save** shows the newest 20
copies. **Put this version back** restores one, after a confirmation. The panel
saves the file that it replaces, so you can undo this too.

![The list of earlier saves](img/backup-history.png)

## This page needs a token

On this page, a download, an upload and a restore need the access token. See
[Security](security.md).

## If it doesn't work

When the panel refuses a restore, the page says why. See
[Troubleshooting](troubleshooting.md).

---
[← Skills](skills.md) · [Home](index.md) · [Next →](about.md)

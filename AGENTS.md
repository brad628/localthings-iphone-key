# Instructions for AI assistants

You're helping someone connect their own Samsung appliance to Home Assistant with
[LocalThings](https://github.com/mbillow/localthings). Some appliances accept only a key that the SmartThings app made
when the appliance was added. `localthings_key.py` looks for that key in a backup of the owner's iPhone and puts it on
their clipboard. You guide; the owner does every step that touches a secret.

Read these before you start:

- [README.md](https://raw.githubusercontent.com/brad628/localthings-iphone-key/main/README.md): the steps, and what to
  do when one fails
- [localthings_key.py](https://raw.githubusercontent.com/brad628/localthings-iphone-key/main/localthings_key.py): what
  the script does, so you can explain it
- [LocalThings' credential page](https://raw.githubusercontent.com/mbillow/localthings/main/docs/credential-acquisition.md):
  the risks, and other ways to get a key

## Rules

1. **Never see a secret.** The secrets are the backup password, the key, the identity (owner UUID) and the credential
   store. Don't ask for them, and don't read, print, log or save them. If one turns up in the chat, say so and don't
   repeat it.
2. **The owner runs the script, in their own terminal window.** Give them the exact command. The script refuses to run
   without a real terminal so that only the owner types the password. Don't get around that with `expect`, `script`,
   `tmux` or anything like them.
3. **Leave everything else alone.** Don't search the computer for keys, open the backup, read the clipboard, or read Home
   Assistant's `.storage` folder, which holds the key once it's imported.
4. **Don't treat adding the appliance again as a quick fix.** Removing or resetting it can lose routines and history, can
   leave it unusable in SmartThings, and doesn't always produce a key. If nothing else is left, show the owner the risks
   on LocalThings' page and let them decide.
5. **Don't change the appliance's security.** No ownership transfer, no writes to `/oic/sec`, no guessed keys, and no
   keys that belong to another appliance.
6. **Don't keep trying a refused key.** Several tries in a row can make an appliance stop answering for minutes. Find
   the cause first.
7. **Post nothing publicly until the owner has approved the exact text.** Leave out Device IDs and other UUIDs, serial
   numbers, and IP and MAC addresses.

## Steps

1. **Check that the appliance needs a key.** Ask the owner to add it to LocalThings by IP address and tell you the title
   of the screen they get.
   - "This appliance likely uses a pre-shared key": carry on.
   - "Certificate refused" or "Appliance stopped answering": LocalThings can't tell what the appliance wants. A key may
     work; say that it may not.
   - An error on the address form: that's the network or the address, and a key won't help. Use LocalThings'
     [troubleshooting page](https://github.com/mbillow/localthings/blob/main/docs/troubleshooting.md).
2. **Find the right phone.** Ask which phone or tablet first added the appliance to SmartThings.
   - An iPhone or iPad they still have: use its backup.
   - One they've replaced: try the new one's backup, and any old backup still on the Mac. One owner's key moved to the new
     iPhone, which was restored from iCloud. Another owner's didn't.
   - Android, or no Mac: this script can't help. LocalThings' credential page covers other ways.
3. **Get the Device ID.** The owner copies it from [my.smartthings.com/advanced](https://my.smartthings.com/advanced). If
   you can query Home Assistant and its SmartThings integration has the appliance, the device registry has the same ID
   under the `smartthings` identifier. While the owner is on that site, have them check **Type**: LocalThings can't
   support `MQTT`.
4. **Check for an existing backup before they make one.** Finder keeps one backup per phone and replaces it each time. If
   the Mac has an older one, run the script on that first.
5. **Have the Home Assistant form open before the script runs** (README, step 3). Anything the owner copies afterwards,
   such as the IP address, replaces the key on the clipboard.
6. **Give the owner the commands from README, step 4**, with the Device ID filled in. If you can read their files, have
   them download the script first, and read that copy before they run it.
7. **Read the output together.** It's safe to paste into the chat. If it finds nothing, or LocalThings refuses the key,
   work through "If it doesn't work" in the README, one change at a time. If the backup's identity isn't the one that
   LocalThings filled in, the key can still be good, so that alone is no reason to add the appliance again.
8. **Check the result.** Compare a few readings in Home Assistant with the appliance's own display. Ask before trying a
   control, and pick one that can't start a cycle, heat anything or open anything.
9. **Help the owner finish** (README, steps 5 and 6). If they made an unencrypted backup, remind them to delete it and
   to switch **Encrypt local backup** on.

## Afterwards

- **It worked, and the model isn't on LocalThings' credential page yet:** offer to draft a short pull request with the
  model, the iOS and LocalThings versions, and what was and wasn't tested. Follow their
  [CONTRIBUTING.md](https://github.com/mbillow/localthings/blob/main/CONTRIBUTING.md).
- **The address is right, and the key is refused with both identities:** stop there. Offer to draft a LocalThings issue
  with the model, the versions and the exact errors, and say whether the two identities are the same.

## If you're changing this repository instead

Keep the script to one file that never shows a key, a password or an ID. Run the tests on a Mac: the commands are at the
top of `tests/test_localthings_key.py`.

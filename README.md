# Get a LocalThings key from an iPhone backup

Some Samsung appliances won't connect to [LocalThings](https://github.com/mbillow/localthings) until you give them a
key. The SmartThings app made that key when the appliance was added, and never shows it. If you use an iPhone and a Mac,
this script looks for the key in a backup of the phone and puts it on your clipboard. The appliance isn't removed, reset
or changed.

- **One Python file, nothing to install.** It works with encrypted and unencrypted backups, and checks every backup on
  the Mac, newest first.
- **It never shows or saves the key or your password.** Its output is safe to share when you ask for help.
- **It comes with [instructions for AI assistants](AGENTS.md)**, so yours can guide you without seeing either one.

This project isn't part of LocalThings or Samsung. Use it only with your own appliances and backups, and read
LocalThings' [credential page](https://github.com/mbillow/localthings/blob/main/docs/credential-acquisition.md) first. It
covers the risks, and other ways to get a key, including from an Android phone.

## Steps

You need this if adding the appliance to LocalThings brings up **"This appliance likely uses a pre-shared key"**.

1. **Get the appliance's Device ID.** Sign in at [my.smartthings.com/advanced](https://my.smartthings.com/advanced),
   select the appliance and copy **Device ID**.
2. **Back up the iPhone to the Mac.** Use the iPhone or iPad that added the appliance to SmartThings. If you've replaced
   it, try the new one. Connect it with a cable, select it in Finder, tick **Encrypt local backup**, choose a password
   and wait for the backup to finish ([Apple's steps](https://support.apple.com/en-us/108796)). A new backup replaces
   that phone's last one, so if the Mac already has one, run the script on it first.
3. **Get the form ready.** In Home Assistant, go to **Settings > Devices & services > Add integration > LocalThings**, or
   choose **Add entry** on the LocalThings page if you already use it. Type the appliance's IP address, choose **Import
   an owner pre-shared key**, and leave that window open.
4. **Run the script** in Terminal, with your Device ID in place of `DEVICE-ID`:

   ```sh
   curl -fLo ~/localthings_key.py https://raw.githubusercontent.com/brad628/localthings-iphone-key/main/localthings_key.py
   python3 -I ~/localthings_key.py DEVICE-ID
   ```

   Type the backup password when it asks. Nothing appears as you type.
   - If macOS offers to install the command line developer tools, accept, then run the second line again.
   - If macOS blocks the backup, the script opens the **Full Disk Access** settings. Switch on Terminal, let it reopen,
     then run the second line again.
5. **Paste into Key** in Home Assistant, leave **Identity** as LocalThings filled it in, and submit. If Identity is
   empty, type **2** in the script to copy the backup's. Once the appliance is added, press Return in Terminal to clear
   the clipboard.
6. **Tidy up.** Switch Full Disk Access off for Terminal again and delete `localthings_key.py`. Keep the appliance in
   SmartThings: if it registers again, its key changes. For
   [one washer](https://github.com/mbillow/localthings/issues/784#issuecomment-6728280949), blocking its internet access
   was enough to cause that.

## With an AI assistant

Paste this:

> Help me get my Samsung appliance's LocalThings key from my iPhone backup. First read and follow
> https://raw.githubusercontent.com/brad628/localthings-iphone-key/main/AGENTS.md

If it can't open links, paste the text of [AGENTS.md](AGENTS.md) instead. You still run the script and type the password
yourself. The assistant shouldn't ask for the password or the key.

## If it doesn't work

| You see | Try this |
| --- | --- |
| **For this appliance: 0** | Check the Device ID. Then try the iPhone that first added the appliance. If that phone is gone, what's left is to remove the appliance from SmartThings and add it again. That can lose routines and history, and doesn't always produce a key, so read LocalThings' [credential page](https://github.com/mbillow/localthings/blob/main/docs/credential-acquisition.md) before you decide. |
| **No credential store in this backup** | SmartThings isn't set up on that phone. Try the phone that added the appliance. |
| LocalThings: **The appliance refused the pre-shared key** | First, check the IP address in your router. Another of your Samsung appliances can answer at a wrong address, and the form still looks right. If the address is right, try the backup's identity once: type **2** in the script and paste it over **Identity**, then type **1** and paste the key again. The two can differ even when the key is good. If that's refused too, the appliance was probably added again later, which changes its key. Back up the phone that added it last. |
| LocalThings: **Appliance stopped answering** | Some appliances do this for a few minutes after several tries. Wait, or cut its power for a minute at the plug or breaker, then try once. |
| The **Full Disk Access** message keeps coming back | Switch on the app you run the script in (Terminal, iTerm, VS Code), then quit and reopen it. |
| You forgot the backup password | Apple explains [how to reset it](https://support.apple.com/en-us/108313). That resets some iPhone settings too, and doesn't unlock older backups. |

## What it does with your data

- It reads one file from the backup, the SmartThings app's credential store, and never changes the backup.
- It downloads three packages from PyPI, fixed by checksum, into a temporary folder that it deletes at the end:
  [iphone_backup_decrypt](https://github.com/jsharkey13/iphone_backup_decrypt), cbor2 and pycryptodome. It sends nothing.
- The key goes only to the clipboard. Your other Apple devices and clipboard history apps can see what's there, so clear
  the history if you keep one. Treat the key like a password: it lets anyone on your network control the appliance.
- The output has no keys, passwords or IDs in it. The command you typed does have the Device ID.

## What's been tested

In December 2026 this script found the key for a `WD53DBA900HZA1` washer-dryer in an encrypted backup of an iPhone (iOS
27.3), on a Mac (macOS 27.4). LocalThings accepted the key, and the readings and the power switch work.

The washer had been set up on the owner's previous iPhone. The new one was restored from iCloud, and the owner is fairly
sure that the washer was never added again. The identity in that backup wasn't the one that LocalThings filled in, and
the key worked with the filled-in one.

For other appliances there are only the [tests](tests), which run on a Mac with made-up backups. If you use the script,
please [say whether it worked](https://github.com/brad628/localthings-iphone-key/issues), without any keys or IDs.

## Credits

Other LocalThings owners found this route and wrote it down, first in
[#739](https://github.com/mbillow/localthings/pull/739), and for encrypted backups in
[#1075](https://github.com/mbillow/localthings/issues/1075). This script automates their steps. It was written with
[Claude Code](https://claude.com/claude-code).

[MIT license](LICENSE)

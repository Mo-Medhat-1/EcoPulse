# Points code: how the kiosk gives points without internet

Draft of 2 Jan 2027. The kiosk has no internet and no clock. It shows a signed 10-digit code; the student types it in the web app; the server checks it later.

## Session
- Starts at the first accepted item. One code per session, recalculated after every accepted item.
- Ends when nobody has stood in front for 10 s, when 60 s pass without an item, or at 20 items. The code then stays on the display for 30 s, or until the next person starts. All four numbers are ASSUMED. The user sensor is not read while the motors run, so the 10 s start again when a code appears.
- The session counter is saved in the board's memory (NVS) and read back **before** the first code is calculated. A power cut can skip a number but never use one twice. If saving fails, the display says "No code".
- After a restart the next item opens a new session. A code somebody copied before the power cut still works. A code nobody had copied is lost, with its points: nothing can show it again.

## Code
`HMAC-SHA256(key, message)`, with a different 32-byte key for each machine. Message, 9 bytes, big-endian:

| Byte | 0 | 1-2 | 3-6 | 7 | 8 |
|---|---|---|---|---|---|
| Field | version = 1 | machine, 1 to 65535 | counter, from 1 | plastic count | metal count |

Take the first 8 bytes of the result as a whole number, mod 10^10, padded to 10 digits. The display shows `12345 67890`. Points are not in the code: the server pays 10 per plastic and 15 per metal.

Machine 0 with the public test key (bytes 0 to 31) is for tests. A board without a secret key uses it and shows `TEST`. The server must never register machine 0.

## Server
1. The student is signed in and the app knows the machine number (for example from a QR sticker): the code does not contain it. Accept a space and Arabic digits.
2. Calculate the code for every counter within **300** of the newest accepted one, before and after, and every count from 1 to 20 items (230 combinations): at most about 138,000 HMACs. Use a synchronous HMAC library; awaiting each call is slow.
3. No match: wrong code. A match on an accepted counter: already used. Otherwise pay and save `(machine, counter)` under a **unique** constraint in the same transaction, so two requests at once cannot both be paid.
4. Limit wrong codes per account, for example 5 an hour (ASSUMED). This is required, see below.

Sessions whose codes nobody types also move the counter. After more than 300 of those in a row new codes stop matching: read the number with the serial command `s` and set it on the server.

## Why 10 digits
It fits one 16-character line and is still quick to type. With 138,000 codes valid at a time, a random guess works about once in 72,000 tries, so guessing is pointless only with the limit in step 4. Six digits would match something about one time in eight.

## Known limits
- **A code belongs to whoever types it first.** Someone can photograph the display.
- **A new person who steps up before the 10 s are over joins the previous session.** Both then hold codes for the same counter, and only the first one typed is paid. The same happens to a student who types a code and then adds more items: type the code at the end.
- The key can be read by someone who opens the machine and copies the flash. One key per machine keeps the damage to that machine.
- Erasing the board restarts the counter at 1 and the server answers "already used". Use `counter` in `ecopulse_provision` to raise it again.

## Files
`tools/points_code.py` reference and verifier, `tools/points_code_vectors.json` test vectors, `tools/check_points_code.py` compares C with Python, `sim/host/run.py` runs the sketch through whole visits, `firmware/ecopulse_provision` writes the key.

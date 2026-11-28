# Frozen games and live tracing

Method notes from diagnosing hangs and from tracing the AI at run time. All addresses are RVAs of `empire.retail.dll` build 2026-04-02 (32-bit). Scripts: `attila-modding/scripts/attila_live.py` (debugger-based catcher), `minidump.py`, `pedis.py`.

## 1. A frozen Attila.exe

1. **Which thread spins?** `Get-Process Attila | % Threads`: one thread has a huge `TotalProcessorTime` and `State=Running`, the rest wait.
2. **Full dump of a 32-bit process.** Task Manager, Details, `Attila.exe`, Create dump file (written to `%TEMP%\Attila.DMP`) works. From a script use the **SysWOW64** copy only: `C:\Windows\SysWOW64\rundll32.exe C:\Windows\SysWOW64\comsvcs.dll, MiniDump <pid> <file> full`. The output file gets an ACL of SYSTEM/Administrators; run `icacls <file> /grant "%USERNAME%:(R)"` before `minidump.py` can read it. A game still in start-up gives ~1.1 GB, a loaded campaign 2-3 GB.
3. `python minidump.py <dmp> --threads | grep -v ntdll` shows the one thread that is not parked in ntdll; `--thread <hex tid>` gives its stack scan.
4. **Prove an infinite loop:** take two dumps a couple of minutes apart (same frames, CPU time still growing). Live sampling without more dumps: `Wow64GetThreadContext` on the thread (Suspend, Get, Resume; 64-bit Python via ctypes) plus `ReadProcessMemory`; histogram `eip`/`esi` to see which loop cycles.
5. The `error-report-*.toml` files in the game's `data` folder are RPFM UI telemetry, not Attila's.

Known hangs: `known-signatures.md`, "Hangs".

## 2. Reading objects in a full dump

- Find an object by its vtable: the vtable RVA is in the object's first dword. Scan the dump's committed memory for `base + vtable_rva` to list every instance (this is how the AI recruit orders, the AI region nodes and the panel objects were found).
- `CA::String` = `{u32 size, u32 capacity, char* data}`; `Dump.castr(addr)` reads it.
- Take field names and order from the engine header (`attila-engine-header`: `python header.py struct NAME`) but **count the offsets yourself** on several objects; hex offsets are easy to misread (one "broken location" theory was wrong because of that).
- A runtime object that the AI rebuilds every turn (65 availability caches in one dump) is empty at a player-turn dump. Catch it live instead.
- `pedis.py dis <start> <end>` takes an **end RVA**, not a length.

## 3. Tracing the running game

`attila_live.py` is the ready-made catcher. For the AI and other turn logic the technique that worked is a small custom tracer built the same way (attach as a debugger to a **new** `Attila.exe`, or `--attach-running`, from 64-bit Python):

| Technique | How | Use |
| --- | --- | --- |
| Logging breakpoint | write `0xCC` at `base+RVA`, on the first-chance `EXCEPTION_BREAKPOINT` log registers and chosen memory, put the original byte back, set `eip` back, set the trap flag (`0x100` in `EFlags`) for one step, re-arm the `int3` on the single-step exception | See which function runs, with what arguments, how often. Filter by an id read from an object (e.g. only hits where `[mobile+0x44]` is the force you care about), count the rest |
| Register or memory override at a call site | same breakpoint, then change a register (`Wow64SetThreadContext`) or write memory before resuming | **Prove a cause before writing a fix**: forcing the register that holds the recruit region to the army's own region made a stuck AI army recruit that very turn. The same override is the prototype of the permanent hook (`attila-twdll`) |
| Hardware write watch | set DR0-DR3 and DR7 in the thread contexts (all threads) to break on a write to one address | Find which code changes a state byte (`order+0x8c`) |
| Scan at attach | on attach, scan committed memory for objects by vtable and note their addresses (offsets of the heap copy of a save record can be found this way and then watched) | State of objects that already exist when you attach |
| State reset | the tracer rewrites a state byte (e.g. an order's wait state `1` to `0`) | Test whether the order itself is healthy once it runs |

Rules learned the hard way:

- **Breakpoints can hang the game.** A breakpoint inside a frequently re-entered path (one at `+c2465c`) never returned from single-step. Prefer a function entry or a call site; remove every breakpoint on detach (never kill the game while breakpoints are armed: the `int3` byte stays in its code).
- Use `--attach-running` and a scan at attach for a game already in a stuck state; use a new instance for start-up traces.
- **Never end the turn from Lua** (`gi:end_turn`) and do not load saves with the `campaign_load` start-up mode: the end-turn autosave then crashes (`+73ff6b`). Load with Continue Campaign and click End Turn.
- Lua `cm:move_to` and `cm:leave_garrison` on an AI army return ok but do nothing; `teleport_to` does not exist in Attila's campaign Lua. The Mordor FactionTurnStart Lua runs **before** the AI's task-management phases.
- Driving the GUI for long unattended runs (clicking End Turn, auto-resolving battles, declining diplomacy) needs screen coordinates that depend on resolution and the mod's UI; keep that driver with your project and make it refuse to click when the game is not the foreground window. The launcher rewrites `used_mods.txt` at start, so test packs must be ticked and ordered in the launcher.
- Saves can be patched for experiments (`attila-esf`, `patch_alloc_region.py`), but the AI re-solves its allocations every turn, so patching an allocation record proved nothing; an in-memory override at the code that writes it did.
- Attila's `crash_report` minidump keeps ~40 KB of the stack and no heap; for a heap use the full dump from Task Manager or the live catcher.

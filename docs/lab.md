# Windows lab results

**v0.1.0 · 26 December 2026 · UK retail executable**

The [native32 host](../src/lab_host.c) calls 15 translated game routines in a fresh 32-bit process. It exercises camera selection, two view and page operations, gamepad clearing, voice channel bookkeeping and ten lighting, ordering and script operations. It does not enter startup, open the CD, create a Direct3D device, play a sound or use a real controller. For the playable version on Windows, see [OpenMagicalRacingTour](https://github.com/CodaLilitari/OpenMagicalRacingTour).

[Build the lab](building.md) · [Startup evidence](bringup.md) · [Function names](../symbols/wdwracing-uk.csv) · [Tracker record](../.recomp.json)

## What ran

The release uses [sp00nznet/pcrecomp at d0e6a59](https://github.com/sp00nznet/pcrecomp/tree/d0e6a59009a848c38bd60d86f5de25010b472ce4). The original baseline used the [earlier checkout at 0498c7f](https://github.com/CodaLilitari/pcrecomp/tree/0498c7fa5c2ddfbdca7243185c75f9be851d62bd). Use separate work directories. A matching receipt binds each run to the private executable, catalog, lift scripts and generated files.

| Question | Result |
| --- | --- |
| How much code was cataloged? | 363,432 of 380,928 bytes in the code range (95.4%). 2,566 entries include 1,494 bodies and 1,072 alternate entries. |
| Did the translation build? | Seven chunks and one dispatch unit compiled. The translator reported zero lift errors and zero unimplemented instructions. It also reported one entry without a terminator and four catch cases. |
| Can a Windows host call the translation? | All 2,566 entries linked. 15 routines × 12 calls produced **528 successful assertions**. |
| Do the 15 routines agree on full CPU state? | 177 of 180 inputs matched. Three differed in the zero flag. |
| What if we add three diagnostic probes? | 197 of 216 matched on the current pin. All 216 ran. 384 expected output fields agreed on each side. |
| Is a wider random sample clean? | No. Of 2,850 inputs, 1,450 matched, 52 differed and 1,348 were skipped. Only 19 of 57 sampled bodies passed every input. |

The 528 assertions and the 384 output fields are separate measurements. The [host](../tools/native_lab.py) loads the original image as data, prepares a private stack and synthetic records, then invokes translated functions through the dispatch table. Its expectations include return and stack behavior. The [comparison script](../tools/race_lab.py) uses Unicorn to execute the original bytes against a second harness running the translation. For each side it checks specific return or memory values against independent expected values. CPU differences are retained even when those values agree.

## Where the two versions differ

| Check | Earlier toolkit | Release toolkit |
| --- | ---: | ---: |
| Named routines and probes, strict matches out of 216 | 201 | 197 |
| Seed 7, strict matches out of 2,850 | 1,451 | 1,450 |
| Seed 7, differences | 51 | 52 |
| Seed 7, skipped inputs | 1,348 | 1,348 |

- **`004268B0`, view selection.** Both versions select the expected view and buffer address. The zero flag differs on structured cases 0, 4 and 8.
- **`00422040`, indexed product.** The newer pin differs on the zero flag in structured cases 6 through 9 and seed-7 case 45. The expected stored product agrees. Signed multiply leaves the zero flag undefined on x86. See the [instruction reference](https://www.felixcloutier.com/x86/imul) and [Intel manuals](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html). Neither set of flag differences establishes a visible game defect. The comparator still counts them.
- **`004537EC`, floating-point status.** EAX differs on all 12 directed inputs and all 50 sampled inputs. Compare the caller's observable status bits before making any change to the runtime.
- **`0044FB50`, unsigned division.** Twelve nonzero-divisor cases return the expected quotient. The random sample also contains a zero divisor where the stop reason differs.

The seed-7 sample selected 60 entries. Three jumps into other bodies were identified separately. Of the other 57, 19 passed all 50 cases, 29 agreed only on a subset, six had no comparable inputs and three had differences. The strict commands exit with status 1 for this baseline. Do not interpret a zero compiler error count or a successful native test run as full game equivalence.

## What the disc contributes

[uk_media.py](../tools/uk_media.py) checks the entire 605,708,288-byte UK disc, reads the executable hash, directory, archive and movie headers, and follows the sound-bank records exactly to their end. It produces counts and format metadata only.

- 179 files. `LEVEL.PKR` has 36 entries in 18 folders. The [Dreamcast project](https://github.com/CodaLilitari/OpenMagicalRacingTour/blob/main/docs/findings.md) compares matched level geometry and artwork, including a selective detail profile.
- Five RPL headers describe 640 × 480, 16-bit pictures with stereo 44.1 kHz audio. The Crystal Dynamics logo is 30 fps, the other four report about 29.97 fps. Playback and perceived quality remain untested here.
- 18 SD3 banks contain 1,972 slots. 18 are empty. All 1,954 populated entries identify mono 16-bit PCM and 1,323 report 11,025 Hz. The other four PKR archives have 49 entries in total. These are separate from the SD3 banks.

The release includes the metadata, separate strict reports from both toolkit revisions, and a native summary. Hashes identify private artifacts used for these runs. A new compiler, checkout path or clock can change a local executable hash. Compare the observations and counts too.

# Development and release

Proof Quest uses PySide6 widgets and Qt Multimedia. Dataset loading, settings, exam generation/history, playback, and the main window have separate source modules. [Dataset format](Dataset-Format.md) owns external content contracts; [User guide](User-Guide.md) owns visible behavior.

`Src/theme.py` owns the Fable palette and shared explanation colors. Orange review panels and blue successful-explanation panels remain distinct from red/green answer marks; sidebar symbols and accessible status names provide non-color cues. Their text contrast is tested above 7:1. Palette review follows [Adobe Color accessibility guidance](https://adobe.design/ideas/inclusive-palettes-with-adobe-color) and [WCAG text-contrast guidance](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum). The header XP counter remains an unboxed, content-sized label; button focus changes border color without changing layout geometry. `Src/mascot.py` renders approved PNG poses from `Assets/Fable/`; `Src/mascot_scene.py` owns event-driven choreography and a click-through confetti layer. Four base poses plus two 4-by-2 atlases provide wink, walk, mug, sip, and cheer keyframes. Unused atlas cells are not played. Artwork remains unchanged; Qt selects atlas source rectangles and mirrors left-facing walks for rightward travel.

Animation renders at 30 fps with timed pose holds, intermediate eye/mug poses, and subtle breathing, walking and hopping transforms. This is pose-based animation, not thirty unique drawings per second. Finishing transitions through an optional 1.8-second cheer, left exit, right entrance with mug, and review idle. A question change triggers a 1.5-second sip without restarting an active sip. Mug clicks queue a brief mug-holding blink after any active sip. Regeneration cancels the prior sequence and returns the fox home; dataset switching/close stops all timers. Layout anchors reserve room without covering questions. Review animation hides on other tabs. Selection winks never depend on answer correctness.

`History.is_personal_best` compares exact score fractions against completed runs in the dataset-specific database before saving the new result. The first positive score qualifies, ties do not, and abandoned runs are excluded. The comparison includes all run sizes and chapter selections; it is a light gamification rule, not a measure of equal exam difficulty. Built-in image-generation prompts are retained in `Assets/Fable/Prompts.txt` and `Assets/Fable/Animation-Prompts.json`; third-party references and rejected drafts are not shipped.

## Environment and checks

Use Python 3.14 with the pinned requirements in the shared development environment or an existing virtual environment. The dependency setup commands are explicit. Builds and tests leave system packages and settings alone.

```powershell
.venv\Scripts\python.exe -m pytest Tests -q
.venv\Scripts\python.exe Scripts\validate_dataset.py Examples\Demo\dataset.json
.venv\Scripts\python.exe Scripts\build.py
.venv\Scripts\python.exe Scripts\check_repository.py
.venv\Scripts\python.exe Scripts\install_local.py
```

Use [Question curation](Question-Curation.md) and `Scripts/audit_choices.py` when maintaining datasets. Heuristic audits flag possible clues; they do not certify academic correctness.

Tests use synthetic data and temporary histories. They cover pool sampling, grading, log resumption, invalid dataset rejection, many chapters, long Unicode text, supplementary-character highlighting, search, and settings round trips. The release smoke test runs the compiled executable on the original demo in an isolated home directory, produces a grading receipt, and exits. A separate private-dataset smoke test may validate real playback without adding private material to Git.

## Windows build and smoke test

PyInstaller stages a Windows x64 bundle under ignored `Out/Package/ProofQuest/`. A native Qt icon packager writes 16–256-pixel fox ICO frames, embedded in the EXE and used by the window. Windows uses an explicit Fable app identity; the local installer refreshes only this app’s shell entries. The build then produces `Dist/ProofQuest-win-x64.zip`, `Dist/ProofQuest-win-x64.msi`, and `Dist/ProofQuest-python.zip`. The portable Windows ZIP’s top-level `ProofQuest/` folder contains the EXE, shared runtime libraries, original demo, Help, notices, manifest, and a public `proofquest.ini` selecting `_internal/Examples/Demo/dataset.json`. Private dataset roots and personal settings are never build inputs.

`Dist/` holds the release packages and edition guide. On Windows, personal use and local testing happen in ignored `Local/ProofQuest/`, deployed by `Scripts/install_local.py`. The ZIP records build metadata and relative source hashes. Keep absolute local paths and raw task logs out of public documentation.

The installer verifies the ZIP before extracting it into temporary ignored staging, then updates managed runtime files. An existing local INI and `Logs/` are preserved. The installer refuses to replace a running EXE. Builds do not modify the personal installation until the install script is invoked.

For migration from the old loose distribution layout, use `python Scripts/install_local.py --migrate-dist-state` once. It rebases the dataset path, copies history using SQLite backup, verifies it, then removes the old Dist history and restores demo defaults there. It refuses to merge independently used local settings/history. After successful migration and verification, retire the old `Dist/ProofQuest/` folder; the portable ZIP is the maintained Windows folder bundle.

Run the packaged smoke test from the root:

```powershell
Local\ProofQuest\ProofQuest.exe --home Out\SmokeHome --dataset Local\ProofQuest\_internal\Examples\Demo\dataset.json --smoke-test Out\Smoke\result.json
```

Use an explicit `--dataset` to test another manifest. `--home` isolates INI/logs from everyday use. `--smoke-test` is an explicit developer command that answers and grades a run, captures the app, checks audio-clock progression when audio is present, then exits.

Smoke playback is muted by default. Add `--audible-audio` for an intentional speaker/headset test, and verify the process's Windows audio-session output separately. The Windows player defaults to Qt's native `windows` media backend because the pinned FFmpeg backend can reject some headset channel layouts while its clock continues. `QT_MEDIA_BACKEND` can explicitly override this for diagnosis; the app does not change persistent environment settings.

Speed changes briefly pause an active stream, set the new rate, then resume from its current position. This avoids a reproduced native Windows backend failure where a live rate change silences output while the clock advances. Paused/stopped playback stays paused/stopped; reselecting the current speed does nothing. The sequence is synchronous so a later user pause cannot be overridden by a queued resume. Volume, mute and output-device selection are preserved. When validating rate changes, measure Windows audio-session output as well as position advancement; the packaged smoke test checks transport continuity but is muted by default.

## Windows MSI and Python edition

Use Windows x64 and Python 3.14 for the Windows build. Install `requirements-dev.txt` before building. On Python 3.13 and later, `python-msilib` supplies the MSI and cabinet APIs used by `Scripts/build_msi.py`. Run `python Scripts/build_msi.py` to rebuild the installer from the audited portable ZIP.

The MSI is per-user under LocalAppData/Programs/ProofQuest, with normal Installed apps removal. The welcome dialog offers **Add a Start menu shortcut**, checked by default. For unattended installs, pass `NOSHORTCUT=1` to skip it. Its stable UpgradeCode identifies this product family; ProductCode changes with the three-part VERSION, and component GUIDs derive from stable paths. Older products are removed inside the upgrade transaction before installing new files, supporting rollback. Newer installed versions block downgrades. Files use HKCU component registration; there are no elevated custom actions. The MSI deliberately omits the portable demo INI: the application creates its own settings and selects the bundled demo on first launch. INI/history are not installer-managed, so repair, upgrade and uninstall preserve them. Close the app before maintenance. A package rebuilt with the same version is a repair, not a new upgrade; increment VERSION for releases.

`Scripts/build_python.py` runs independently on any supported Python platform using the standard library. It packages only the source/resource whitelist, dependencies list, license, Help, original demo and canonical source-layout INI. Its bundled README comes from `Packaging/Python-README.md`. Fixed ZIP metadata and a SHA-256 file inventory make unchanged inputs reproducible. No interpreter, native Qt binaries, private dataset or local environment enters this ZIP. Users install the pinned runtime dependency in a virtual environment. Supported wheel targets and platform testing limits are stated in the distribution README.

Validation covers MSI file-table inventory against the portable ZIP, per-user installation, an older-version upgrade, repair, downgrade rejection, uninstall with user-data preservation, and a demo launch from the installed files. Launch the extracted Python ZIP outside the repository to verify bundled resources and demo defaults.

Installer design follows [Microsoft's installation-context guidance](https://learn.microsoft.com/en-us/windows/win32/msi/installation-context), [upgrade table](https://learn.microsoft.com/en-us/windows/win32/msi/upgrade-table), and [transaction sequencing](https://learn.microsoft.com/en-us/windows/win32/msi/removeexistingproducts-action).

## Linux build and smoke tests

Build the x86-64 release on Ubuntu 24.04 LTS amd64 with CPython 3.14 and `dpkg-deb`. Use the shared `python3.14` installation and its packages alongside Ubuntu's system Python. Build on the intended desktop baseline because the frozen app links to system libraries. The builder also supports a native AArch64 host; that target requires its own build and validation.

```sh
python3.14 -m pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python3.14 -m pytest Tests -q
python3.14 Scripts/build_linux.py
```

The default outputs are `Dist/ProofQuest-linux-x86_64.tar.gz` and `Dist/ProofQuest-linux-amd64.deb`. Use `--output-dir` or `--work-dir` to change the output or intermediate directories. Both packages include the native PyInstaller bundle, Python and Qt, the public demo, Help, artwork, and notices. The tarball extracts into `ProofQuest/` with a public demo INI. The Debian package installs the runtime under `/usr/lib/proofquest` and registers an application-menu entry. `/usr/bin/proofquest` launches the runtime with `--installed`, which selects the user's XDG config and state folders. The app creates its own INI on first launch.

From the repository root, extract and smoke-test the portable package. The test uses the bundled demo. `QT_QPA_PLATFORM=offscreen` allows execution without a desktop session.

```sh
mkdir -p Out/LinuxSmoke/portable
tar -xzf Dist/ProofQuest-linux-x86_64.tar.gz -C Out/LinuxSmoke/portable
QT_QPA_PLATFORM=offscreen Out/LinuxSmoke/portable/ProofQuest/ProofQuest \
  --home Out/LinuxSmoke/portable-home \
  --smoke-test Out/LinuxSmoke/portable-result.json
```

Use a clean Ubuntu 24.04 test environment to install the Debian package and exercise its launcher and data placement. The explicit XDG directories keep test state separate from ordinary user data.

```sh
sudo apt install ./Dist/ProofQuest-linux-amd64.deb
QT_QPA_PLATFORM=offscreen XDG_CONFIG_HOME="$PWD/Out/LinuxSmoke/config" \
  XDG_STATE_HOME="$PWD/Out/LinuxSmoke/state" \
  proofquest --smoke-test "$PWD/Out/LinuxSmoke/debian-result.json"
```

Check that the receipt records a demo run, `config/proofquest/proofquest.ini` exists, and `state/proofquest/Logs/` contains the demo history. Check the menu entry and visual layout in a desktop session. Verify that package upgrades and `sudo apt remove proofquest` preserve the XDG data, and verify audible output separately with an audio-enabled dataset.

## Source and publication boundaries

Run `python Scripts/check_repository.py` after rebuilding. It checks documentation links, tracked private paths, Windows ZIP integrity, Python ZIP source hashes, bundled-demo identity, canonical settings, and executable hashes. Use 64-bit Python on Windows to check the MSI inventory and version. The audit also checks Linux pairs present in `Dist/`. Use `--require-linux x86_64` to require the x86-64 pair, and `--dist` to select another directory containing the release packages. Both installers let the app create its INI on first launch.

To audit the Linux files on their own, run `python3.14 Scripts/linux_distribution.py Dist/ProofQuest-linux-x86_64.tar.gz Dist/ProofQuest-linux-amd64.deb`. The audit checks safe archive paths and links, architecture, package and source manifests, the public-demo inventory, the portable INI, and agreement between the tarball and Debian payload.

Before publication, inspect `git diff --cached --check`, the staged inventory, and `git status`. Keep every personal INI and history out of staging and release assets.

Do not add a remote or push without explicit authorization. Original Proof Quest project files are distributed under the [MIT license](../LICENSE). The public ZIP includes that license alongside third-party notices. Upstream runtime components keep their own licenses and notices; see [third-party notices](../THIRD-PARTY-NOTICES.md).

For statistical exports use `Scripts/analyze.py --database path/to/practice.sqlite3 --out Out/Analysis`. It opens the database read-only and writes question-attempt, topic, and question accuracy CSV files. Abandoned runs remain available in JSONL history but are excluded from accuracy summaries.

Scoring uses attempted answers only. `normalize_result` derives scores from saved result rows without modifying stored history. Unanswered rows are excluded from topic/question aggregates and CSV attempts. Empty submissions have no percentage, record, or completion XP bonus.

## GitHub Releases

The user’s standing instruction is to publish a matching GitHub Release whenever versioned distributables under `Dist/` are updated. Include this in the same task as the package update, commit and push. An explicit request for a local-only or unpublished build overrides this default. Private dataset-only changes do not require a new public application release. The release tag is `v` followed by the exact three-part `VERSION` value.

1. Finish the source and documentation changes, run the relevant tests, rebuild the release packages on their native platforms, and run the package/privacy audit and isolated executable smoke checks. Verify that release-manifest source hashes match the current checkout.
2. Make a detailed release commit, verify a clean worktree, and push it to the intended branch. Create and push a version tag pointing to that exact commit. Never move an existing published tag or silently replace an older release's assets.
3. Use [Draft a new release](https://github.com/AndersonHK/Proof-Quest/releases/new), or the official [GitHub Releases API](https://docs.github.com/en/rest/releases/releases), to create a draft for that tag. Supply a descriptive title, concise changes, installation choices, validation and material limitations. The application source archive generated by GitHub does not replace the prepared Python edition.
4. Attach `Dist/ProofQuest-win-x64.msi`, `Dist/ProofQuest-win-x64.zip`, `Dist/ProofQuest-python.zip`, `Dist/ProofQuest-linux-amd64.deb`, and `Dist/ProofQuest-linux-x86_64.tar.gz` for the Windows and Linux x86-64 release. Generate a SHA-256 checksum list in ignored `Out/` and attach it as `SHA256SUMS.txt`. Upload only audited public files. Keep local datasets, recordings, settings, logs and raw diagnostics private.
5. Verify every uploaded asset's name, size and SHA-256 against the local release files before publishing the draft. Publish a normal release as latest unless a prerelease was explicitly intended.
6. Read back the published release and confirm its public URL, tag commit, published status, assets and hashes. Verify remote branch synchronization and a clean local worktree. Report the release link; retain the detailed publication receipt in ignored `Out/`.

GitHub's web interface, authenticated REST API, or an authorized automation using that API are equivalent supported publication paths. The GitHub CLI is optional and is not installed in this workspace. Keep credentials in the existing credential helper or process memory; never put tokens in scripts, logs, commit messages or release notes.

## Companion dialogue

`Src/companion.py` owns original quips, a last-three-template exclusion queue, authored-hint lookup, and conservative review phrasing. `Src/speech.py` owns free-floating, click-through balloons parented to the central widget; they are not layout children. The header balloon is up to 560 logical pixels wide; its body clears the title while an offset pointer stays beside the mouth. The review balloon is up to 420 logical pixels wide and keeps its normal padding. Its body and pointer move down together to clear the timer controls, retaining a short pointer beside Fable. Both balloons fade their words without reflow using UTF-16-aware Qt text ranges and follow window resizing. They remain overlays and can cover underlying review content while visible. A talking cycle spanning the text reveal uses the image-generated `Assets/Fable/talking.png` atlas. `Talking-Prompt.json` retains its built-in imagegen prompt.

Hint priority is question `hint`, bank `topic_hints[topic]`, then an explicitly general fallback. The answer pool and answer explanation are never used to synthesize a hint. Dataset authors must review hint quality and avoid giving the final answer. Clicks record `hint` events with question ID/index. `History.question_performance` reads completed attempts only, through the current run, with hint-assisted milestones distinguished. Speech caches those facts for the current run and invalidates on regeneration. Automatic review comments and quips avoid their last three template IDs; explicitly requesting a hint can show that same authored note again.

Tone research read more than two dozen click reactions across Bandit, Blood Elf Peasant, Draenei, Goblin Sappers, Goblin Zeppelin and other units in the [Warcraft III unit-quote collection](https://gamefaqs.gamespot.com/pc/589475-warcraft-iii-the-frozen-throne/faqs/18136). The useful patterns were brief mock indignation, self-aware asides, and a friendly return to the task. No game quotes or audio are shipped; Fable’s sixteen quips are original.

## Interface copy

Keep the game's personality. Short reactions such as “Right on target,” playful mascot quips, and earned milestone comments are intentional. Remove formulaic explanation headings and rhetorical scaffolding: “Why this is correct,” “Review this step,” “Here is what makes the answer work,” and reflexive “not X, but Y” framing. A brief reaction may lead directly into the actual explanation. Apply this to question review, the full report, saved history, and mascot copy.

Prefer a concrete statement to announcements of what the next sentence will explain. Remove inflated significance, vague progress metaphors, and repeated reassuring conclusions. Preserve useful instructions, actual statistics, scoring status, ordinary encouragement, and accurate mathematical distinctions. Do not blanket-replace negations or comparisons in question data. Review patterns in context; [Wikipedia’s writing-pattern guide](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) is a reference for editing, not an authorship test.

Quips occupy one line, followed by “Click Fable again for a hint.” on its own line. Shorten quips to fit at the normal font size; do not shrink or truncate them. The text layout uses an explicit line separator. Reveal duration, fully-visible reading time, and fade-out each grow with text length. Reading time begins only after the last word appears. `speech_timing` uses the larger of word count and non-space character count divided by six, supporting unspaced text too: reveal = 0.6 + 0.07×units seconds, reading = 3 + 0.4×units seconds, fade-out = 0.5 + 0.012×units seconds. Talking follows the reveal duration. Navigating or regenerating still dismisses obsolete messages immediately.

## Transcript structure

`Src/transcript_layout.py` maps unchanged spoken source spans into display blocks. Optional heading metadata can group spoken title sentences into one block or insert an unspoken topic label. The player styles heading levels at 24, 19, and 16 points over 14-point body text, retaining semantic Qt heading levels. Source-to-display and Unicode-to-UTF-16 mappings keep word highlighting, search, and sentence seeking accurate. Inserted headings have explicit seek targets and no fabricated word boundaries. Metadata validation rejects overlaps and partial-sentence ranges.

## Narration following

Following starts enabled for each listening session. Wheel/trackpad, scrollbar drag/track actions, and transcript navigation keys detach the view; programmatic highlighting and scrolling do not. The checkbox becomes a warm yellow, bold **Sync to Narration** button. Sync reveals the current word immediately, even while paused or before the first timestamp, without seeking or restarting playback. Existing highlighting continues while the user browses. The saved legacy follow preference is ignored on session startup.

## Active exam time

`Src/exam_timer.py` owns a monotonic clock with waiting, running, paused and finished states. Focus is an independent gate: it suspends accumulation without changing the user's run/pause intent. Window activation/deactivation, minimization and application activation events update that gate. The 250 ms UI timer only refreshes the display; it does not estimate elapsed time from tick counts. Tab changes do not change timing state.

Startup and restored runs wait for explicit exam activity. Internal question rendering and sidebar refreshes do not start timing; user selection (including the already selected sidebar question), answer/clear actions, navigation, mascot clicks and regeneration do. Question selection/navigation and answer/clear actions also resume an explicitly paused ongoing run. `ExamTimer.activity(resume_paused=True)` opts those actions into resumption; mascot clicks only start a waiting run. Tab changes and internal redraws do not resume a pause. The current run's manual-pause flag is stored with its run ID under the dataset's INI key, while elapsed seconds continue to use the existing history field. Closing saves the focused total; reopening never charges closed time. Existing historical seconds are retained because unfocused time cannot be reconstructed retroactively.

The banner remains a text label inside a notification frame. A fixed-width, right-aligned clock and a button sized for every label reserve the right-hand area, preventing text shifts on Pause/Resume/Finished changes. Submitted runs freeze their time and disable the button. Tests use an injected monotonic clock for exact duration, focus, tab, pause, startup, restoration and grading checks, plus UI geometry checks.

## Notification card layout

Fable’s 84-pixel review anchor retains its layout space while hidden, reserving the right margin before grading. The notification frame is vertically centered rather than stretched to the anchor’s height, so showing/hiding the fox neither changes the card width nor forces a taller card. Its own text and controls determine its height.

The notification frame uses six logical pixels of top/bottom layout padding to keep its single-line height close to the original text-only card despite the timer button. Review speech moves its body down by at least 15 logical pixels and, when necessary, farther to leave four pixels below the clock/button bounds. The review pointer moves down with the body, retaining its original short angle beside Fable; home speech remains anchored at the mouth.

# Release validation

Version 0.4.14 adds a native x86-64 portable tarball and Debian package for the Ubuntu 24.04 LTS baseline. The Windows portable ZIP, per-user Windows MSI, and Python-source ZIP are also available. Packages contain the original demo and public resources. Personal settings, histories, and original course material stay outside the packages. Detailed receipts, screenshots and build logs stay in ignored `Out/`. See [Distribution editions](../Dist/README.md) for installation.

## Automated checks

For 0.4.14, 112 tests passed on Windows x64, including checks for the MSI inventory, Linux package contents, and consistency between LF and CRLF source checkouts. The demo passed the grading smoke test at 4/4 from the extracted Windows ZIP. Synthetic media playback advanced its clock at 1× and 1.25×. The detailed behavioral probes below include earlier validation.

The suite covers dataset/schema validation, answer sampling and formatting, attempted-only grading, persistence, dataset switching, Help, Unicode content, packaging boundaries, narration controls, transcript headings and word mapping, Fable's animation/dialogue, and UI layout.

Active-time tests use an injected monotonic clock to verify activity-triggered startup, focus suspension/resumption, pause preservation across tabs and resumption through question/answer activity, restored runs, saved pause intent, finished totals and regeneration. UI checks verify fixed timer/button geometry, reserved mascot space through the full animation round trip, compact card height, timer clearance and a review pointer that moves with its bubble.

Synthetic fixtures include 32 chapters, question text longer than 5,000 characters, and supplementary Unicode characters. Choice-surface audits sample 200 displays per question; academic correctness and semantic distractor quality still require editorial review.

## Runtime and visual checks

The 0.4.14 installed Linux launcher ran as a regular user under Xvfb in a clean Ubuntu 24.04.5 amd64 chroot on WSL1. The demo graded 4/4, and the desktop entry launched via GIO. The package wrote its INI and history database to the selected XDG directories. A simulated upgrade from a lower package version, relaunch, and removal preserved the completed history and settings.

The Linux suite passed 111 tests and skipped the Windows MSI test. The portable executable also graded the bundled demo and played a synthetic tone under X11. A PulseAudio monitor captured nonzero samples at 1× and 1.25×, including after a live rate change. These were virtual output measurements.

- Packaged demo and private-dataset smoke tests exercise answer selection, grading, hint logging, settings/history, and the mascot's review/sip/return sequence. The packaged check explicitly pauses before reselecting a question and before answering, then verifies automatic resumption. Audio-enabled tests also verify muted clock progression through a playback-speed change. Test homes are isolated from personal history.
- A native Windows two-window probe verifies that focus loss excludes time, focus return resumes it, running transcript time counts, and explicit pause remains effective on the transcript tab.
- The approved card and speech layout was visually inspected at native 200% scaling. The single-line card measured 54 logical pixels tall. Fable's space is reserved before grading; the review bubble retains its normal width/padding and lowers its body and short pointer together to clear the timer controls. Speech remains a floating overlay and can cover underlying review text while visible.
- Earlier unmuted Windows audio-session probes reproduced silent output with the FFmpeg backend and with direct native playback-rate changes. The native backend plus pause/change-rate/resume sequence produced nonzero output at each tested speed transition. A moving media clock alone is not evidence of audible output.

## Distribution checks

Release audits verify documentation links, staged private-path exclusions, ZIP integrity, public-demo identity, canonical settings, source/executable hashes, and MSI inventory/version agreement with the portable ZIP. The Python ZIP is checked against its exact public source/resource whitelist and SHA-256 inventory, and launched from a separate extracted folder.

The installer lifecycle was validated when the MSI pipeline was introduced: per-user install, older-version upgrade, repair at the remembered install path, downgrade rejection, and uninstall all behaved as expected. User-created INI/history survived maintenance, and installed payload bytes matched the portable ZIP. The shortcut option is checked in the MSI tables and exercised by default and opt-out installations.

The Linux release audit checks the tarball and Debian package together. Its coverage includes the archive layout, executable architecture, safe links, hashes, demo and settings boundaries, desktop metadata, and equality of the shared runtime payload. See [Development](Development.md#linux-build-and-smoke-tests) for the native build, launch and package lifecycle checks.

## Limits

The earlier behavioral probes used Windows 10 x64. A full Linux desktop session, native Linux AArch64, and macOS remain separate validation targets. Word boundaries come from the dataset's timing metadata and device latency may vary. Windows packages are unsigned. Existing historical elapsed totals are preserved because earlier unfocused intervals cannot be reconstructed retroactively.

See [Development](Development.md) for repeatable commands and [Dataset format](Dataset-Format.md) for validated content contracts. Proof Quest is MIT licensed; external datasets retain their authors' rights and are not distributed with the app.

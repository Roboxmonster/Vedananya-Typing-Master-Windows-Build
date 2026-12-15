# Vedananya Typing Master V2.2 — Windows release candidate source

## V2.2 visual update
- 30 FPS ambient particle animation on the home hero and arcade scenes.
- Faster, smoother rocket and falling-word animation scheduling (33 ms target interval).
- Existing full academy logo remains in the branded header.
- Animation callbacks stop when their canvas is destroyed.

## Implemented in this build
- Offline desktop app; student profiles and SQLite database in `%LOCALAPPDATA%`.
- Timed typing tests, live net WPM/accuracy and self-evaluation.
- Practice passages in English, Bengali and Hindi (Unicode input relies on the Windows language/IME already being enabled).
- Kids Arcade: Word Rocket, Falling Words (30-second round), Alphabet Sprint.
- Teacher portal with password protection, student register, custom passages, examination creation, result review, CSV/Excel/PDF exports, practice certificate PDF, password change and database backup/restore.
- Classroom LAN host on port 8765 and student join flow. The teacher PC hosts the active exam; student PCs submit their results to the host over the local network.
- Logo and application icon derived from the supplied Vedananya logo.

## First-run teacher password
`veda1234` — change it immediately.

## Build a self-contained Windows installer
This repository includes a GitHub Actions workflow. Push the project to a GitHub repository; the workflow builds on a Windows runner and publishes:
- `VedananyaTypingMaster_Setup.exe` — installer (bundles the app and runtime; no Python install required on target PCs)
- `VedananyaTypingMaster_Portable.zip` — portable folder build

The installer is built with PyInstaller + Inno Setup. These tools are used only on the build machine, not required on student PCs.

## Build locally on Windows
1. Install Python 3.11 (64-bit) on the build computer.
2. Run `build_windows.bat`. It creates a virtual environment, installs build libraries, builds the bundled app, and attempts to install Inno Setup with winget before compiling the installer. If winget is unavailable, use the included GitHub Actions workflow.
The resulting installer is under `Output`.

## Compatibility
The first packaged target is Windows 10/11 64-bit. Windows 7/8 require a separately tested legacy build and are not guaranteed by this release pipeline.

## LAN requirements and security
- All classroom PCs must be on the same trusted private LAN.
- Teacher PC must allow inbound TCP port 8765 through Windows Firewall (Private network only).
- The teacher must create/activate an exam and start the LAN server.
- Students use Join Classroom with teacher IP and exam PIN.
- This MVP LAN endpoint is designed for a trusted classroom network, not the public internet. Do not port-forward it to the internet.
- Results are stored on the teacher PC for LAN exams; independent practice results remain on each student PC.

## Known limitations before commercial deployment
- The current LAN exam API uses a short exam PIN and does not yet provide encrypted transport or signed device identities; use only on a trusted private network.
- WPM is an approximate five-character word metric, not a government exam certification standard.
- Hindi/Bengali typing depends on the correct Windows keyboard/IME being installed and selected.
- This is a release-candidate build for local testing, not a fully audited production release. V2.2 adds visual animation improvements; it does not claim that every game has been redesigned into a commercial arcade title. Validate GUI rendering, LAN behaviour, scoring, exports and installer operation on actual Windows PCs before live examinations.

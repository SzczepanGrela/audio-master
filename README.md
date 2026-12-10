# AudioMaster

AudioMaster is a desktop audio-processing application built with Python and
PySide6. It provides a graphical interface for applying common effects and
exporting the result as a WAV or MP3 file.

![AudioMaster running on Linux](docs/audiomaster.png)

## Features

- WAV and MP3 import and export
- volume and noise gate controls
- low-pass and high-pass filters
- sample-rate conversion and mono conversion
- echo and reverb effects
- original and processed audio preview
- background processing with progress reporting and cancellation

AudioMaster processes samples as 16-bit PCM and exports WAV at that bit depth.
An input can be up to 128 MiB and decode to up to 20 million samples across all
channels. The application accepts sample rates up to 192 kHz and up to eight
channels. Processing uses at most four workers. Cancelling or failing an effect
chain restores the previously processed audio.

## Desktop releases

Download the versioned ZIP and `SHA256SUMS` from the
[GitHub releases](https://github.com/SzczepanGrela/audio-master/releases) page.
Run `sha256sum -c SHA256SUMS` on Linux. On Windows, use
`Get-FileHash .\AudioMaster-v0.1.0.zip -Algorithm SHA256` and compare the
displayed value with `SHA256SUMS` for the version you downloaded.

The archive contains the application and its pinned Python dependency list.
Install Python 3.12, 3.13 or 3.14 and the system dependencies below. Extract the
archive, open its directory, and create and activate a virtual environment as
shown in the installation section. Then run:

```bash
python -m pip install --only-binary=:all: -r requirements-release.txt
python main_gui.py
```

GitHub Actions verifies the same archive on Ubuntu 24.04 and Windows x64 before
publishing it. The release includes the app source and does not bundle Python
or FFmpeg.

## Requirements

- Python 3.10 or newer
- FFmpeg (`ffmpeg` and `ffprobe` available in `PATH`)
- PortAudio (required by `sounddevice` on Linux)

On Windows, FFmpeg can be installed with:

```powershell
winget install Gyan.FFmpeg
```

Alternatively, place `ffmpeg.exe` and `ffprobe.exe` in the local `ffmpeg`
directory.

On Ubuntu or Debian, install the system dependencies with:

```bash
sudo apt install ffmpeg libportaudio2
```

On Fedora:

```bash
sudo dnf install ffmpeg portaudio
```

On Arch Linux and derivatives:

```bash
sudo pacman -S ffmpeg portaudio
```

## Installation

Clone the repository and create a virtual environment:

```bash
git clone https://github.com/SzczepanGrela/audio-master.git
cd audio-master
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Or on Linux:

```bash
source .venv/bin/activate
```

Install the Python dependencies and run the application:

```bash
python -m pip install -r requirements.txt
python main_gui.py
```

If FFmpeg cannot be found, AudioMaster displays an error with the missing
dependency. You can also provide explicit executable paths through the
`FFMPEG_BINARY` and `FFPROBE_BINARY` environment variables.

## Authors

- Szczepan Grela
- [Tomasz Kosiński (Tomakao)](https://gitlab.com/Tomakao)

The original project was developed on
[GitLab](https://gitlab.com/Tomakao/audiomaster). This repository is its
GitHub fork.

## License

Licensed under the [MIT License](LICENSE).

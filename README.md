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
- parallel processing with progress reporting

AudioMaster processes samples as 16-bit PCM and exports WAV files at that bit
depth.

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

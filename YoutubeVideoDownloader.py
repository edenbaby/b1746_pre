import shutil
import zipfile
from enum import Enum
from pathlib import Path
from datetime import date, datetime
from pytubefix import YouTube, Playlist, Channel
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, DownloadColumn, TransferSpeedColumn, TimeRemainingColumn


VALID_VIDEO_FILE_TYPES = 'mp4', 'mov', 'avi', 'mkv', 'wmv', 'webm'
VALID_AUDIO_FILE_TYPES = 'mp3', 'wav', 'aac', 'ogg', 'wma', 'flac', 'm4a'

console = Console()

def print_banner():
    banner = r"""
  __   __         _           _        _              _           
  \ \ / /__  _ __| |_ ___  __| |   ___| |_ ___   ___ | | ___  ___ 
   \ V / _ \| '__| __/ _ \/ _` |  / __| __/ _ \ / _ \| |/ _ \/ __|
    | | (_) | |  | ||  __/ (_| | | (__| || (_) | (_) | |  __/\__ \
    |_|\___/|_|   \__\___|\__,_|  \___|\__\___/ \___/|_|\___||___/
    """
    console.print(f"[bold cyan]{banner}[/]")

# Enum for different file types
class FileType(Enum):
    VIDEO = 1
    AUDIO = 2
    

# Change all files of incorrect type to the specified type
def filetypechange(dir_path: Path, file_extension: str):
    for file in dir_path.iterdir():
        if file.is_file():
            new_file = file.with_suffix(f".{file_extension}")
            file.rename(new_file)

# zips up all files within the download folder, and deletes the original directory
def filezip(dir_path: Path):
    zip_path = dir_path.with_suffix('.zip')
    files = [f for f in dir_path.rglob('*') if f.is_file()]
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), BarColumn(), TimeRemainingColumn(), transient=True) as progress:
        task = progress.add_task("Zipping files", total=len(files))
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for file in files:
                relative_path = file.relative_to(dir_path)
                zip_file.write(file, arcname=relative_path)
                progress.advance(task, 1)
    console.print(f"[green]{zip_path} created successfully.[/]")
    shutil.rmtree(dir_path)

# Getting the location of the py file and getting, or creating, the initial directory to store the downloads
def get_download_folder(base_path: Path) -> Path:
    try:
        download_dir = base_path / "Download"
        download_dir.mkdir(exist_ok=True)
        dir_path = download_dir / f"{date.today()}_{datetime.now().strftime('%H-%M-%S')}"
        dir_path.mkdir()
        return dir_path
    except Exception as e:
        console.print(f"ERROR! Couldn't make download folder. Aborting. {e}", style="red")
        exit(-1)

# Get a valid file extension from the user
def get_valid_file_extension(*extensions) -> str:
    extension_str = ', '.join(extensions)
    while True:
        extension = input(f"Enter the required file extension: ({extension_str}): ").lower()
        if extension in extensions:
            return extension
        else:
            print(f"Enter a valid extension from: ({extension_str})")

# Get a valid file type from the user
def get_file_type() -> FileType:
    while True:
        file_type = input("Enter 1 for video and 2 for only audio: ")
        if file_type == '1':
            return FileType.VIDEO
        elif file_type == '2':
            return FileType.AUDIO
        else:
            print("Enter a valid type")

# Get whether the user wants the files to be zipped up
def get_zip_bool() -> bool:
    return input("Enter 1 to zip the files, anything else to leave files in a folder: ") == '1'

# Get the highest quality audio stream available, of requested type if available
def get_audio_stream(yt, target_extension):
    stream = yt.streams.get_audio_only(target_extension)
    if stream:
        return stream
    else:
        console.print(f"No {target_extension} streams available. Choosing the next best option.", style="yellow")
        return yt.streams.get_audio_only()

# Get the highest quality video stream available that has embedded audio audio, of requested type if available
def get_video_stream(yt, target_extension):
    streams = yt.streams.filter(file_extension=target_extension, progressive=True)
    if streams:
        return streams.get_highest_resolution()
    else:
        console.print(f"No {target_extension} streams available. Choosing the next best option.", style="yellow")
        return yt.streams.filter(progressive=True).get_highest_resolution()

# Get the appropriate audio or video stream
def get_stream(yt, file_type, target_extension):
    stream = None
    if file_type == FileType.VIDEO:
        stream = get_video_stream(yt, target_extension)
    elif file_type == FileType.AUDIO:
        stream = get_audio_stream(yt, target_extension)
    return stream

# Download a single video from a specified url
def download_single(url, file_type, target_extension, dir_path: Path):
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TimeRemainingColumn(),
        transient=True,
    ) as progress:
        progress_task = None

        def on_progress(stream, chunk, bytes_remaining):
            nonlocal progress_task
            total = getattr(stream, "filesize", None) or getattr(stream, "filesize_approx", None)
            if total is None:
                return
            if progress_task is None:
                progress_task = progress.add_task(f"Downloading {yt.title}", total=total)
            downloaded = total - bytes_remaining
            progress.update(progress_task, completed=downloaded)

        yt = YouTube(url, on_progress_callback=on_progress)
        console.print(f"Downloading: [bold yellow]{yt.title}[/]")
        stream = get_stream(yt, file_type, target_extension)
        if stream is not None:
            try:
                stream.download(output_path=str(dir_path))
                console.print(f"[green]✓[/green] {yt.title} downloaded successfully")
            except Exception as e:
                console.print(f"[red]✖[/red] {yt.title} was not downloaded")
                console.print(f"[red]{e}[/]")
        else:
            console.print(f"[red]No suitable stream found for {yt.title}. Skipping download.[/]")

# Download all videos from a given playlist
def download_playlist(playlist_url, file_type, target_extension, dir_path: Path):
    playlist = Playlist(playlist_url)
    total = len(playlist.video_urls)
    console.print(f"[bold]Downloading videos from[/] [yellow]{playlist.title}[/] ([cyan]{total}[/])")
    for idx, url in enumerate(playlist.video_urls, start=1):
        console.print(f"[blue]{idx}/{total}[/] {url}")
        download_single(url, file_type, target_extension, dir_path)

# Download all videos from a given channel
def download_channel(url, file_type, target_extension, dir_path: Path):
    channel = Channel(url)
    console.print(f'Downloading videos by: [yellow]{channel.channel_name}[/]')
    urls = list(channel.video_urls)
    total = len(urls)
    for idx, url in enumerate(urls, start=1):
        console.print(f"[blue]{idx}/{total}[/] {url}")
        download_single(url, file_type, target_extension, dir_path)
    for item in channel.home:
        if isinstance(item, Playlist):
            download_playlist(item.playlist_url, file_type, target_extension, dir_path)

def main():
    print_banner()
    base_path = Path(__file__).resolve().parent
    dir_path = get_download_folder(base_path)

    url = input("Enter the playlist, channel, or video URL: ")
    file_type = get_file_type()

    if file_type == FileType.VIDEO:
        file_extension = get_valid_file_extension(*VALID_VIDEO_FILE_TYPES)
    else:
        file_extension = get_valid_file_extension(*VALID_AUDIO_FILE_TYPES)

    zip_bool = get_zip_bool()

    # Checks for difference between playlist, channel and video url
    if '/playlist?' in url:
        download_playlist(url, file_type, file_extension, dir_path)
    elif '/channel/' in url or '/@' in url:
        download_channel(url, file_type, file_extension, dir_path)
    else:
        download_single(url, file_type, file_extension, dir_path)

    # Changes all other file types to the specified file type
    filetypechange(dir_path, file_extension)

    if zip_bool:
        filezip(dir_path)

if __name__ == '__main__':
    main()

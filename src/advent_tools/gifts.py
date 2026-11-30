from collections import Counter
import json
from pathlib import Path, PureWindowsPath
import shutil
from tempfile import TemporaryDirectory
from typing import Annotated, Self

from pydantic import (
    AfterValidator, BaseModel, ConfigDict, HttpUrl, StrictInt, StringConstraints,
    TypeAdapter, ValidationError, model_validator,
)


MEDIA_FORMATS = {
    "photo": {".jpg", ".jpeg", ".png", ".webp"},
    "audio": {".mp3", ".m4a", ".wav"},
    "video": {".mp4"},
}
MAX_MEDIA_BYTES = 10 * 1024 * 1024
SIX_DAY_COUNT = 6
PRODUCTION_DAY_COUNT = 24
BUILD_DIRECTORIES = {"demo": "preview", "sample": "demo", "production": "production"}


class PackageError(ValueError):
    pass


def require_https_link(url: HttpUrl) -> HttpUrl:
    if url.scheme != "https" or url.username is not None or url.password is not None:
        raise ValueError("use an HTTPS link without login credentials")
    return url


HttpsLinkUrl = Annotated[HttpUrl, AfterValidator(require_https_link)]


class GiftLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: HttpsLinkUrl
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Gift(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    day: StrictInt
    note: str | None = None
    joke: str | None = None
    song: HttpsLinkUrl | None = None
    link: GiftLink | None = None
    photo: str | None = None
    audio: str | None = None
    video: str | None = None

    @model_validator(mode="after")
    def require_content(self) -> Self:
        if self.song is not None and self.link is not None:
            raise ValueError("use either song or link for a gift")
        if not any((self.note, self.joke, self.song, self.link, self.photo, self.audio, self.video)):
            raise ValueError("add at least one note, joke, link, photo, audio, or video file")
        return self


def load_gifts(content: Path, count: int, *, skip_later_days: bool = False) -> list[Gift]:
    data = (content / "gifts.json").read_bytes()
    entries = None
    try:
        adapter = TypeAdapter(list[Gift])
        if skip_later_days:
            entries = [
                (index, entry) for index, entry in enumerate(TypeAdapter(list).validate_json(data))
                if not (isinstance(entry, dict) and type(entry.get("day")) is int
                        and count < entry["day"] <= PRODUCTION_DAY_COUNT)
            ]
            gifts = adapter.validate_python([entry for _, entry in entries])
        else:
            gifts = adapter.validate_json(data)
    except ValidationError as error:
        messages = []
        for issue in error.errors(include_input=False):
            parts = issue["loc"]
            if entries is not None and parts and isinstance(parts[0], int):
                parts = (entries[parts[0]][0], *parts[1:])
            location = "".join(f"[{part + 1}]" if isinstance(part, int) else f".{part}" for part in parts)
            messages.append(f"gifts.json{location}: {issue['msg']}")
        raise PackageError("\n".join(messages)) from None

    days = Counter(gift.day for gift in gifts)
    expected = set(range(1, count + 1))
    errors = []
    for label, numbers in (
        ("missing days", expected - days.keys()),
        ("duplicate days", {day for day, occurrences in days.items() if occurrences > 1}),
        ("unexpected days", days.keys() - expected),
    ):
        if numbers:
            errors.append(f"{label}: {', '.join(map(str, sorted(numbers)))}")
    if errors:
        raise PackageError("; ".join(errors))
    return sorted(gifts, key=lambda gift: gift.day)


def media_path(content: Path, value: str, day: int, kind: str) -> Path:
    label = f"day {day} {kind}"
    relative = PureWindowsPath(value)
    if relative.anchor or ".." in relative.parts or ":" in value:
        raise PackageError(f"{label}: use a relative path inside the content folder")
    candidate = content.joinpath(*relative.parts).resolve()
    if not candidate.is_relative_to(content):
        raise PackageError(f"{label}: file must stay inside the content folder")
    if candidate.suffix.lower() not in MEDIA_FORMATS[kind]:
        raise PackageError(f"{label}: unsupported format, use {', '.join(sorted(MEDIA_FORMATS[kind]))}")
    if not candidate.is_file():
        raise PackageError(f"{label}: path must point to a regular file")
    if not 0 < candidate.stat().st_size <= MAX_MEDIA_BYTES:
        raise PackageError(f"{label}: file must be nonempty and at most 10 MiB")
    return candidate


def package_gifts(mode: str, project: Path, *, all_days: bool = False) -> Path:
    project = project.resolve()
    directory = BUILD_DIRECTORIES[mode]
    content = (Path(__file__).with_name("demo") if mode == "sample" else project / "content").resolve()
    six_day_preview = mode == "demo" and not all_days
    count = SIX_DAY_COUNT if mode == "sample" or six_day_preview else PRODUCTION_DAY_COUNT
    gifts = load_gifts(content, count, skip_later_days=six_day_preview)
    manifest = {}
    files = {}
    for gift in gifts:
        entry = gift.model_dump(mode="json", include={"note", "joke", "link"}, exclude_none=True)
        if gift.song is not None:
            entry["link"] = {"url": str(gift.song), "label": "Listen to the song"}
        for kind in MEDIA_FORMATS:
            value = getattr(gift, kind)
            if value:
                source = media_path(content, value, gift.day, kind)
                name = f"{kind}{source.suffix.lower()}"
                entry[kind] = name
                files[Path(str(gift.day), name)] = source
        manifest[str(gift.day)] = {key: value for key, value in entry.items() if value}

    dist = project / "dist"
    output = dist / directory / "_gifts"
    if output.resolve() != output:
        raise PackageError("bundle output must stay under dist without redirected directories")
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = dist / f".{directory}.build-lock"
    try:
        with lock.open("x", encoding="utf-8"):
            pass
    except FileExistsError:
        raise PackageError(f"a {mode} build is already in progress ({lock})") from None

    try:
        with TemporaryDirectory(prefix=f".{directory}-", dir=dist) as temporary:
            staged = Path(temporary) / "bundle"
            staged.mkdir()
            for relative, source in files.items():
                destination = staged / relative
                destination.parent.mkdir(exist_ok=True)
                shutil.copyfile(source, destination)
            (staged / "manifest.json").write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )

            previous = Path(temporary) / "previous"
            if output.exists():
                output.rename(previous)
            try:
                staged.rename(output)
            except OSError:
                if previous.exists():
                    previous.rename(output)
                raise
    finally:
        lock.unlink()
    return output

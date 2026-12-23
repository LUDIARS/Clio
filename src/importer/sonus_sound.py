"""How long a Sonus event or music state is, and whether it goes on until it is stopped.

Only what the project says for certain is given. Anything else is left out, and an attribute that is
left out never satisfies a constraint.
"""

from __future__ import annotations

from typing import Any

from src.common.fields import Fields
from src.common.paths import Root
from src.importer.sonus_objects import SonusObject, SonusObjects
from src.importer.wav_info import read_wav_info

_FOREVER = 0  # loopCount 0 is "without end", for a clip and for a playlist
_CLIP_LOOP_DEFAULT = 1
_PLAYLIST_LOOP_DEFAULT = 0
_CHANGES_LENGTH = ("pitchCents", "random", "startMs")


def event_attributes(event: SonusObject, objects: SonusObjects, root: Root) -> dict[str, Any]:
    clips = [
        clip for track in event.fields.objects("tracks", []) for clip in track.objects("clips", [])
    ]
    out: dict[str, Any] = {}
    counts = [clip.number("loopCount", _CLIP_LOOP_DEFAULT) for clip in clips]
    if _FOREVER in counts:
        out["loop"] = True
    elif clips and all(clip.has("asset") for clip in clips):
        # A nested event or a synth may go on by itself; that is not known here.
        out["loop"] = False
    if len(clips) == 1:
        seconds = _clip_seconds(clips[0], objects, root)
        if seconds is not None:
            out["seconds"] = round(seconds * max(counts[0], 1), 3)
    return out


def _clip_seconds(clip: Fields, objects: SonusObjects, root: Root) -> float | None:
    """One pass of a clip that plays one file as it is."""
    if not clip.has("asset") or any(clip.has(name) for name in _CHANGES_LENGTH):
        return None
    asset = objects.find("asset", clip.string("asset"), clip.where)
    if not asset.fields.has("file"):  # one file per language
        return None
    file = asset.fields.string("file")
    return read_wav_info(root.resolve(file, f"{asset.file}: file"), f"{asset.file}: {file}").seconds


def state_attributes(playlist: SonusObject) -> dict[str, Any]:
    return {"loop": playlist.fields.number("loopCount", _PLAYLIST_LOOP_DEFAULT) == _FOREVER}

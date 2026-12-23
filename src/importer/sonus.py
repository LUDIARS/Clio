"""Source type `sonus`: the events, music states, snapshots and buses of a Sonus project."""

from __future__ import annotations

from typing import Any, Callable, Iterator

from src.common.errors import ClioError, error
from src.common.fields import Fields
from src.common.json_io import content_hash
from src.common.paths import Root
from src.depot.item import Ref
from src.importer.base import Collected, Draft, importer
from src.importer.file_walk import source_folder
from src.importer.kind_rules import KindRules, read_kind_rules
from src.importer.sonus_objects import SonusObject, SonusObjects, read_objects
from src.importer.sonus_sound import event_attributes, state_attributes
from src.project.project import Project, Source

KIND_EVENT = "sound.sfx"
KIND_MUSIC_EVENT = "sound.music_event"
KIND_STATE = "sound.music"
KIND_SNAPSHOT = "sound.snapshot"
KIND_BUS = "sound.bus"


def _notes(fields: Fields) -> dict[str, str]:
    """`notes` may hold anything. Only text is a description."""
    notes = fields.raw.get("notes")
    return {"description": notes} if isinstance(notes, str) and notes.strip() else {}


def _named(item: SonusObject, prefix: str, kind: str, attributes: dict[str, Any]) -> Draft:
    ref = f"{prefix}:{item.name}"
    return Draft(
        key=ref,
        kind=kind,
        name=item.name,
        ref=Ref(name=ref),
        hash=content_hash(item.fields.raw),
        attributes={"guid": item.guid, **attributes, **_notes(item.fields)},
    )


def _event_facts(event: SonusObject, objects: SonusObjects) -> dict[str, str]:
    """What the kind rules can look at. References may be GUIDs, so give the names."""
    facts = {"name": event.name}
    for member in ("bus", "category"):
        if event.fields.has(member):
            facts[member] = objects.find(member, event.fields.string(member), event.file).name
    return facts


def _states(event: SonusObject, objects: SonusObjects) -> Iterator[Draft]:
    seen = set()
    for state in event.fields.object("music").objects("states", []):
        name = state.string("name")
        if name in seen:
            raise state.fail("name", f"'{name}' is used twice in this event")
        seen.add(name)
        playlist = objects.find("playlist", state.string("playlist"), state.where)
        yield Draft(
            # Two events may each have a state of this name.
            key=f"state:{event.name}/{name}",
            kind=KIND_STATE,
            name=name,
            ref=Ref(name=f"state:{name}"),
            hash=content_hash([state.raw, playlist.fields.raw]),
            attributes={"event": event.name, **state_attributes(playlist), **_notes(state)},
        )


def _event_drafts(
    event: SonusObject, objects: SonusObjects, root: Root, rules: KindRules
) -> list[Draft]:
    if event.fields.has("music"):
        return [_named(event, "event", KIND_MUSIC_EVENT, {}), *_states(event, objects)]
    kind = rules.kind_of(_event_facts(event, objects)) or KIND_EVENT
    return [_named(event, "event", kind, event_attributes(event, objects, root))]


@importer("sonus")
def collect(source: Source, project: Project) -> Collected:
    source.only("exclude", "kind", "kinds")
    rules = read_kind_rules(
        source, project.kinds, keys=("name", "bus", "category"), default=KIND_EVENT
    )
    root = Root(source_folder(source, project))
    objects, findings = read_objects(root, source.fields.strings("exclude", ()))
    out = Collected(findings=findings)

    makers: tuple[tuple[str, Callable[[SonusObject], list[Draft]]], ...] = (
        ("event", lambda item: _event_drafts(item, objects, root, rules)),
        ("snapshot", lambda item: [_named(item, "snapshot", KIND_SNAPSHOT, {})]),
        ("bus", lambda item: [_named(item, "bus", KIND_BUS, {})]),
    )
    for object_type, make in makers:
        for item in objects.of_type(object_type):
            try:
                out.drafts.extend(make(item))
            except ClioError as problem:
                out.findings.append(error("sonus-object", problem.where, problem.message))
    return out

"""One deterministic, brand-bound procedural still per image-plan request."""
import json
import shutil

from PIL import Image, ImageDraw

from asset_manifest import file_sha256
from collage_cutouts import process_cutout
from demo_art import BLUEPRINTS, continuous_variants, prop, recede_material
from compositor.backgrounds import background_plane

SEED = 61027
VARIANTS = continuous_variants()


def render_prop(profile, number, role):
    """Render one requested asset. The caller saves and credits each result."""
    if (number, role) == (0, "backdrop"):
        return background_plane((2048, 1152), profile, SEED).convert("RGB")
    if not 1 <= number <= len(BLUEPRINTS) or role not in ("hero", "context"):
        raise ValueError("Expected an authored hero, context or backdrop")
    kind = BLUEPRINTS[number-1][1 if role == "hero" else 2]
    image = prop(kind, profile, variant=VARIANTS[number-1, role],
                 size=(900, 620), cutout=True)
    return recede_material(image, profile, .68) if role == "context" else image


def _market_photo(profile, directory):
    """Photograph the fictional miniature on one emulsion before separating it."""
    directory.mkdir()
    cyclists = render_prop(profile, 8, "hero")
    stalls = render_prop(profile, 8, "context")
    photo = background_plane(cyclists.size, profile, SEED).convert("RGBA")
    # Recess the depot above the axles. Its roofline survives even when the
    # foreground bicycles move clear of the hand-painted road beneath them.
    photo.alpha_composite(stalls.resize((470, 306), Image.Resampling.LANCZOS), (395, -33))
    draw = ImageDraw.Draw(photo)
    draw.rectangle((6, 6, 893, 613), outline=profile["palette"]["secondary_accent"], width=3)
    photo.alpha_composite(cyclists)
    assets = []
    for identity, kind, image in (("market", "photo", photo.convert("RGB")),
                                  ("cycles", "mask", cyclists.getchannel("A"))):
        path = directory / (identity + ".png")
        image.save(path)
        assets.append(dict(id=identity, kind=kind, path=path.name, sha256=file_sha256(path),
            source=dict(kind="procedural", creator="Aster Relay demo", locator="collage_props.py / _market_photo"),
            rights=dict(status="owned", license="Original project procedural artwork",
                        allows_derivatives=True, allows_commercial=True, attribution="",
                        owned_declaration="Original fictional market miniature and matching bicycle coverage.")))
    manifest = dict(schema="mental-world-assets/1", project_use="commercial", assets=assets)
    (directory / "assets.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")


def _depth_plane(profile, role, target):
    """Retain the shared photo, matte and reconstruction for either request order."""
    directory = target.parent / "s08-market"
    manifest = directory / "assets.json"
    layers = directory / "split25d"
    evidence = layers / "provenance.json"
    if not directory.exists():
        _market_photo(profile, directory)
    if not layers.exists():
        process_cutout(dict(manifest=manifest, asset_id="market"), layers,
                       profile["_runtime"]["profile_path"], mode="split25d", mask="cycles",
                       erode_px=0, feather_px=0, seed=SEED)
    report = json.loads(evidence.read_text(encoding="utf8"))
    if (report["mode"] != "split25d" or report["profile"]["profile_sha256"] != profile["_runtime"]["sha256"]
            or report["manifest_sha256"] != file_sha256(manifest)):
        raise ValueError("The market split no longer matches the brand or source manifest")
    for row in json.loads(manifest.read_text(encoding="utf8"))["assets"]:
        if file_sha256(directory / row["path"]) != row["sha256"]:
            raise ValueError("The registered market photograph or bicycle mask changed")
    name = {"hero": "hero_cutout.png", "context": "bg_clean_inpainted.png"}[role]
    if file_sha256(layers / name) != report["outputs"][name]["sha256"]:
        raise ValueError("The requested depth layer changed after separation")
    # Keep the studio's PNG grade marker so the image provider verifies the
    # transform instead of applying it twice.
    shutil.copyfile(layers / name, target)
    fill = report["details"]["inpaint"]
    return dict(path=str(target), seed=SEED, interpretation="S08 split25d / " + name,
                disclosure=f"Fictional miniature. Hidden background reconstructed by {fill['method']} ({fill['quality']}).",
                rights=dict(license="Original project procedural artwork",
                            attribution="Aster Relay market diorama and bicycle mask. Original procedural illustration.",
                            rights_evidence=dict(path=str(evidence), sha256=file_sha256(evidence))))


def save_prop(request, profile, target):
    """Write a plan asset and identify the exact derivative for the source ledger."""
    spec = request["procedural_recipe"]
    if spec["number"] == 8:
        return _depth_plane(profile, spec["role"], target)
    render_prop(profile, spec["number"], spec["role"]).save(target)
    return {"path": str(target), "seed": SEED if not spec["number"] else None,
            "interpretation": spec["description"]}

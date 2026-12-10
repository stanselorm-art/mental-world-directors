"""One deterministic, brand-bound procedural still per image-plan request."""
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


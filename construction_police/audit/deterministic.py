from construction_police.domain import SceneContext, SceneElement


def find_elements(scene: SceneContext, canonical_class: str) -> list[SceneElement]:
    """Return scene elements aligned to the requested canonical class."""

    return [
        element
        for element in scene.elements
        if element.canonical_class == canonical_class
    ]


def count_elements(scene: SceneContext, canonical_class: str) -> int:
    """Count scene elements aligned to the requested canonical class."""

    return len(find_elements(scene, canonical_class))


def element_exists(scene: SceneContext, canonical_class: str) -> bool:
    """Report whether the scene contains an aligned element of the requested class."""

    return any(
        element.canonical_class == canonical_class
        for element in scene.elements
    )

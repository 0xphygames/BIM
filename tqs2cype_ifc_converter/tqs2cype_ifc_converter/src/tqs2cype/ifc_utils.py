from __future__ import annotations

from collections import Counter
from typing import Any


def class_counts(model: Any) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for product in model.by_type("IfcProduct"):
        counts[product.is_a()] += 1
    return dict(sorted(counts.items()))


def get_body_context(model: Any) -> Any:
    import ifcopenshell.api
    import ifcopenshell.util.representation

    context = ifcopenshell.util.representation.get_context(model, "Model", "Body", "MODEL_VIEW")
    if context:
        return context
    model_context = ifcopenshell.util.representation.get_context(model, "Model")
    if not model_context:
        model_context = ifcopenshell.api.context.add_context(model, context_type="Model")
    return ifcopenshell.api.context.add_context(
        model,
        context_type="Model",
        context_identifier="Body",
        target_view="MODEL_VIEW",
        parent=model_context,
    )


def body_representations(product: Any) -> list[Any]:
    product_rep = getattr(product, "Representation", None)
    if not product_rep:
        return []
    return [
        rep for rep in (getattr(product_rep, "Representations", None) or ())
        if (getattr(rep, "RepresentationIdentifier", None) or "").casefold() == "body"
    ]


def remove_body_representations(model: Any, product: Any) -> None:
    import ifcopenshell.api
    for representation in list(body_representations(product)):
        ifcopenshell.api.geometry.unassign_representation(
            model, product=product, representation=representation
        )
        # Remove the representation graph only after it has been detached from the product.
        try:
            inverse_users = model.get_inverse(representation)
        except Exception:
            inverse_users = set()
        if not inverse_users:
            ifcopenshell.api.geometry.remove_representation(model, representation=representation)


def has_extruded_area_solid(product: Any) -> bool:
    def walk(item: Any, seen: set[int]) -> bool:
        try:
            eid = item.id()
        except Exception:
            eid = id(item)
        if eid in seen:
            return False
        seen.add(eid)
        try:
            if item.is_a("IfcExtrudedAreaSolid"):
                return True
        except Exception:
            return False
        for attr in ("Items", "MappingSource", "MappedRepresentation", "FirstOperand", "SecondOperand"):
            child = getattr(item, attr, None)
            if child is None:
                continue
            if isinstance(child, (tuple, list)):
                if any(walk(x, seen) for x in child):
                    return True
            elif walk(child, seen):
                return True
        return False

    rep = getattr(product, "Representation", None)
    if not rep:
        return False
    return any(walk(item, set()) for shape in (rep.Representations or ()) for item in (shape.Items or ()))

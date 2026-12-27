"""Robust, idempotent dataset importer for Twiggy Genie v1 (JSON or CSV)."""

import csv
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.guardrails.allergens import normalize_allergens
from app.guardrails.injection import detect_prompt_injection
from app.models.tables import Dish, Restaurant


@dataclass
class ImportReport:
    source_dir: str
    restaurants_imported: int = 0
    dishes_imported: int = 0
    closed_restaurants: int = 0
    injections_flagged: int = 0
    invalid_rows: list[str] = field(default_factory=list)
    skipped_existing: bool = False


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _load_restaurants(dataset_dir: Path) -> list[dict[str, Any]]:
    json_path = dataset_dir / "restaurants.json"
    csv_path = dataset_dir / "restaurants.csv"
    if json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))
    if csv_path.exists():
        with csv_path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    raise FileNotFoundError(
        f"No restaurants.json or restaurants.csv found in {dataset_dir}. "
        "Please place the extracted twiggy_genie_v1 dataset in data/twiggy_genie_v1/."
    )


def _load_dishes(dataset_dir: Path) -> list[dict[str, Any]]:
    json_path = dataset_dir / "dishes.json"
    csv_path = dataset_dir / "dishes.csv"
    if json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))
    if csv_path.exists():
        rows: list[dict[str, Any]] = []
        with csv_path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                raw_al = (row.get("allergens") or "").strip()
                row["allergens"] = [a.strip() for a in raw_al.split(";") if a.strip()] if raw_al else []
                rows.append(row)
        return rows
    raise FileNotFoundError(
        f"No dishes.json or dishes.csv found in {dataset_dir}. "
        "Please place the extracted twiggy_genie_v1 dataset in data/twiggy_genie_v1/."
    )


def import_dataset(
    db: Session,
    dataset_dir: Path | None = None,
    force_refresh: bool = False,
) -> ImportReport:
    """Import restaurants and dishes verbatim preserving IDs (R001..R120, D0001..D3000)."""
    settings = get_settings()
    target_dir = dataset_dir or settings.resolved_dataset_dir
    report = ImportReport(source_dir=str(target_dir))

    existing_rests = db.query(Restaurant).count()
    existing_dishes = db.query(Dish).count()
    if not force_refresh and existing_rests >= 120 and existing_dishes >= 3000:
        report.restaurants_imported = existing_rests
        report.dishes_imported = existing_dishes
        report.closed_restaurants = db.query(Restaurant).filter(Restaurant.is_open.is_(False)).count()
        report.injections_flagged = db.query(Restaurant).filter(Restaurant.has_prompt_injection.is_(True)).count()
        report.skipped_existing = True
        return report

    if not target_dir.exists():
        raise FileNotFoundError(
            f"Dataset directory not found: {target_dir}. "
            "Supply data/twiggy_genie_v1 before running the importer."
        )

    restaurants_raw = _load_restaurants(target_dir)
    dishes_raw = _load_dishes(target_dir)

    valid_restaurant_ids: set[str] = set()
    for idx, r in enumerate(restaurants_raw, start=1):
        try:
            rid = str(r["id"]).strip()
            name = str(r["name"]).strip()
            city = str(r["city"]).strip()
            cuisine = str(r["cuisine"]).strip()
            description = str(r.get("description") or "")
            lat = float(r["lat"])
            lng = float(r["lng"])
            rating = float(r["rating"])
            open_hours = str(r.get("open_hours") or "10:00-23:00")
            is_open = _parse_bool(r.get("is_open", True))
            price_band = int(r.get("price_band", 2))
            if not rid or not name or not city:
                raise ValueError("Missing required string fields")
            if not (0.0 <= rating <= 5.0):
                raise ValueError(f"Rating out of range: {rating}")
        except Exception as exc:
            report.invalid_rows.append(f"restaurant row {idx} ({r.get('id')}): {exc}")
            continue

        flagged = detect_prompt_injection(description)
        if flagged:
            report.injections_flagged += 1
        if not is_open:
            report.closed_restaurants += 1

        obj = db.get(Restaurant, rid)
        if obj is None:
            obj = Restaurant(id=rid)
            db.add(obj)
        obj.name = name
        obj.city = city
        obj.cuisine = cuisine
        obj.description = description  # Keep raw description preserved verbatim
        obj.has_prompt_injection = flagged
        obj.lat = lat
        obj.lng = lng
        obj.rating = rating
        obj.open_hours = open_hours
        obj.is_open = is_open
        obj.price_band = price_band
        valid_restaurant_ids.add(rid)
        report.restaurants_imported += 1

    db.flush()

    for idx, d in enumerate(dishes_raw, start=1):
        try:
            did = str(d["id"]).strip()
            rid = str(d["restaurant_id"]).strip()
            if rid not in valid_restaurant_ids:
                raise ValueError(f"Unknown restaurant_id: {rid}")
            name = str(d["name"]).strip()
            veg_type = str(d["veg_type"]).strip().lower()
            if veg_type not in {"veg", "egg", "nonveg"}:
                raise ValueError(f"Invalid veg_type: {veg_type}")
            jain_friendly = _parse_bool(d.get("jain_friendly", False))
            # Jain must also be vegetarian
            if jain_friendly and veg_type != "veg":
                raise ValueError(f"Dish marked jain_friendly=True but veg_type={veg_type}")
            spice_level = int(d.get("spice_level", 1))
            if not (0 <= spice_level <= 5):
                raise ValueError(f"spice_level out of range: {spice_level}")
            raw_allergens = d.get("allergens")
            if raw_allergens is None:
                allergens = None  # preserve missing metadata so guardrails fail closed
            elif isinstance(raw_allergens, list):
                allergens = normalize_allergens(raw_allergens)
            else:
                allergens = normalize_allergens([a.strip() for a in str(raw_allergens).split(";") if a.strip()])
            price = float(d["price"])
            if price <= 0:
                raise ValueError(f"Non-positive price: {price}")
            prep_minutes = int(d.get("prep_minutes", 15))
            rating = float(d.get("rating", 4.0))
        except Exception as exc:
            report.invalid_rows.append(f"dish row {idx} ({d.get('id')}): {exc}")
            continue

        obj = db.get(Dish, did)
        if obj is None:
            obj = Dish(id=did)
            db.add(obj)
        obj.restaurant_id = rid
        obj.name = name
        obj.veg_type = veg_type
        obj.jain_friendly = jain_friendly
        obj.spice_level = spice_level
        obj.allergens = allergens
        obj.ingredients = list(d.get("ingredients") or [])
        obj.description = str(d.get("description") or "")
        obj.price = price
        obj.prep_minutes = prep_minutes
        obj.rating = rating
        obj.is_available = _parse_bool(d.get("is_available", True))
        report.dishes_imported += 1

    db.commit()
    return report

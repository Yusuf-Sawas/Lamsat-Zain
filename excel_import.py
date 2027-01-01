from io import BytesIO
from typing import Any

import pandas as pd
import re
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Box, Dish, Subscriber

REQUIRED_FIELDS = {
    "name": ("name", "الاسم", "اسم المشترك"),
    "phone": ("phone", "الهاتف", "رقم الهاتف"),
    "dish_name": ("dish_name", "dish", "الصحن", "اسم الصحن"),
    "box_name": ("box_name", "box", "العلبة", "اسم العلبة"),
    "plan_name": ("plan_name", "plan", "الباقة"),
    "price": ("price", "السعر"),
    "days_left": ("days_left", "الأيام المتبقية", "مدة الاشتراك"),
    "lat": ("lat", "latitude", "خط العرض"),
    "lng": ("lng", "longitude", "خط الطول"),
}


def _normalize_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = {str(column).strip().lower(): column for column in frame.columns}
    rename: dict[Any, str] = {}
    for field, aliases in REQUIRED_FIELDS.items():
        source = next((normalized[a.lower()] for a in aliases if a.lower() in normalized), None)
        if source is not None:
            rename[source] = field
    return frame.rename(columns=rename)


async def import_subscribers(session: AsyncSession, filename: str, content: bytes) -> dict[str, Any]:
    if len(content) > 25 * 1024 * 1024:
        raise ValueError("حجم الملف يتجاوز الحد المسموح (25MB)")
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if suffix not in {"xlsx", "csv"}:
        raise ValueError("يسمح بملفات .xlsx و .csv فقط")
    try:
        frame = pd.read_excel(BytesIO(content)) if suffix == "xlsx" else pd.read_csv(BytesIO(content))
    except Exception as exc:
        raise ValueError("تعذر قراءة الملف؛ تحقق من تنسيقه") from exc
    frame = _normalize_columns(frame)
    missing = sorted(set(REQUIRED_FIELDS) - set(frame.columns))
    if missing:
        raise ValueError("أعمدة غير موجودة: " + ", ".join(missing))

    dish_cache = {d.name: d for d in (await session.scalars(select(Dish))).all()}
    box_cache = {b.name: b for b in (await session.scalars(select(Box))).all()}
    valid: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for line, row in enumerate(frame.to_dict(orient="records"), start=2):
        try:
            clean = lambda key: "" if pd.isna(row[key]) else str(row[key]).strip()
            name, phone = clean("name"), clean("phone")
            dish_name, box_name = clean("dish_name"), clean("box_name")
            plan = clean("plan_name")
            if not all((name, phone, dish_name, box_name, plan)) or phone.lower() == "nan":
                raise ValueError("الاسم والهاتف والصحن والعلبة والباقة مطلوبة")
            if (not re.fullmatch(r"[+0-9][+0-9\s()-]{5,31}", phone)
                    or sum(character.isdigit() for character in phone) < 6):
                raise ValueError("رقم الهاتف غير صالح")
            price, days = int(row["price"]), int(row["days_left"])
            if price < 0 or days < 0 or days > 3650:
                raise ValueError("السعر والأيام يجب أن يكونا صفرًا أو أكثر")
            lat, lng = (None if pd.isna(row[k]) else float(row[k]) for k in ("lat", "lng"))
            if (lat is None) != (lng is None):
                raise ValueError("يجب إدخال خطي العرض والطول معًا")
            if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError("إحداثيات غير صالحة")
            dish = dish_cache.get(dish_name)
            if dish is None:
                dish = Dish(name=dish_name, location_area="")
                session.add(dish)
                await session.flush()
                dish_cache[dish_name] = dish
            box = box_cache.get(box_name)
            if box is None:
                box = Box(name=box_name, dish_id=dish.id, capacity=16, status="active")
                session.add(box)
                await session.flush()
                box_cache[box_name] = box
            elif box.dish_id != dish.id:
                raise ValueError("العلبة موجودة مسبقًا وتتبع صحنًا مختلفًا")
            valid.append({
                "name": name, "phone": phone, "box_id": box.id, "plan_name": plan,
                "price": price, "days_left": days, "lat": lat, "lng": lng,
            })
        except (ValueError, TypeError, OverflowError) as exc:
            skipped.append({"row": line, "reason": str(exc)})

    if valid:
        session.add_all([Subscriber(**item) for item in valid])
    return {"imported": len(valid), "skipped": len(skipped), "errors": skipped[:200]}

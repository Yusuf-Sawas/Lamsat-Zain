import logging
import math
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import database
from database import close_database, get_session, initialize_database
from excel_import import import_subscribers
from models import AuditLog, Base, Box, Dish, Plan, Router, Subscriber
from security import (
    AdminRequired,
    COOKIE_NAME,
    COOKIE_SECURE,
    SESSION_MAX_AGE,
    check_password_attempt,
    configuration_error,
    create_session_token,
    is_authenticated,
)

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory="templates")

ENTITY_MODELS = {
    "subscribers": Subscriber,
    "boxes": Box,
    "dishes": Dish,
    "plans": Plan,
    "routers": Router,
}
ENTITY_FIELDS = {
    "subscribers": {"name", "phone", "box_id", "router_model", "plan_name", "price", "days_left", "lat", "lng", "notes"},
    "boxes": {"name", "dish_id", "capacity", "lat", "lng", "status"},
    "dishes": {"name", "location_area", "lat", "lng", "notes"},
    "plans": {"name", "speed", "price", "description", "badge", "is_active"},
    "routers": {"name", "specs", "price", "tag", "in_stock"},
}
ENTITY_REQUIRED = {
    "subscribers": {"name", "phone", "box_id"},
    "boxes": {"name", "dish_id"},
    "dishes": {"name"},
    "plans": {"name"},
    "routers": {"name"},
}
ENTITY_INTEGER_FIELDS = {
    "subscribers": {"box_id", "price", "days_left"},
    "boxes": {"dish_id", "capacity"},
    "plans": {"price"},
    "routers": {"price"},
    "dishes": set(),
}
ENTITY_STRING_LIMITS = {
    "name": 160, "phone": 32, "router_model": 120, "plan_name": 120,
    "location_area": 120, "status": 24, "speed": 80, "badge": 80, "tag": 80,
}


async def audit(session: AsyncSession, action: str, details: str) -> None:
    session.add(AuditLog(action=action, details=details[:2000]))


def serialize(row: Any) -> dict[str, Any]:
    result = {}
    for column in row.__table__.columns:
        value = getattr(row, column.name)
        if isinstance(value, datetime):
            value = value.isoformat()
        result[column.name] = value
    return result


def validate_entity_data(entity: str, data: dict[str, Any], existing: dict[str, Any] | None = None) -> None:
    merged = {**(existing or {}), **data}
    missing = ENTITY_REQUIRED[entity] - merged.keys()
    if missing:
        raise HTTPException(422, "الحقول المطلوبة غير مكتملة")
    if any(merged.get(key) is None or (isinstance(merged.get(key), str) and not merged[key].strip())
           for key in ENTITY_REQUIRED[entity]):
        raise HTTPException(422, "الحقول المطلوبة لا يمكن أن تكون فارغة")
    for key, value in data.items():
        if key in ENTITY_INTEGER_FIELDS[entity] and value is not None:
            if isinstance(value, bool) or not isinstance(value, int):
                raise HTTPException(422, f"القيمة غير صالحة: {key}")
            if key != "box_id" and key != "dish_id" and value < 0:
                raise HTTPException(422, "القيمة العددية يجب ألا تكون سالبة")
        elif key in ENTITY_INTEGER_FIELDS[entity]:
            raise HTTPException(422, f"القيمة مطلوبة: {key}")
        if key in {"lat", "lng"} and value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise HTTPException(422, "الإحداثيات غير صالحة")
            bounds = (-90, 90) if key == "lat" else (-180, 180)
            if not bounds[0] <= value <= bounds[1]:
                raise HTTPException(422, "الإحداثيات خارج النطاق")
        if key in ENTITY_STRING_LIMITS and value is not None:
            if not isinstance(value, str) or len(value) > ENTITY_STRING_LIMITS[key]:
                raise HTTPException(422, f"النص غير صالح أو أطول من المسموح: {key}")
            if key == "phone" and (
                not re.fullmatch(r"[+0-9][+0-9\s()-]{5,31}", value)
                or sum(character.isdigit() for character in value) < 6
            ):
                raise HTTPException(422, "رقم الهاتف غير صالح")
        if key in {"notes", "description", "specs"} and value is not None:
            if not isinstance(value, str) or len(value) > 10000:
                raise HTTPException(422, f"النص غير صالح: {key}")
        if key in {"is_active", "in_stock"} and not isinstance(value, bool):
            raise HTTPException(422, f"قيمة منطقية مطلوبة: {key}")
    if merged.get("capacity", 16) < 1 or merged.get("capacity", 16) > 512:
        raise HTTPException(422, "سعة العلبة يجب أن تكون بين 1 و512")
    if merged.get("days_left", 0) > 3650:
        raise HTTPException(422, "عدد الأيام يتجاوز الحد المسموح")
    if merged.get("status", "active") not in {"active", "maintenance"}:
        raise HTTPException(422, "حالة العلبة غير صالحة")
    if (merged.get("lat") is None) != (merged.get("lng") is None):
        raise HTTPException(422, "يجب إدخال خطي العرض والطول معاً")


async def seed_data(session: AsyncSession) -> None:
    if await session.scalar(select(func.count(Dish.id))):
        return
    dish_rows = [
        ("صحن صلاح الدين الرئيسي", "صلاح الدين", 36.1855, 37.1450),
        ("صحن المشهد", "المشهد", 36.1730, 37.1455),
        ("صحن الأعظمية", "الأعظمية", 36.1900, 37.1120),
        ("صحن الفرقان", "الفرقان", 36.2050, 37.1050),
    ]
    dishes = [Dish(name=n, location_area=a, lat=lat, lng=lng) for n, a, lat, lng in dish_rows]
    session.add_all(dishes)
    await session.flush()
    box_rows = [
        ("علبة صلاح الدين 01", dishes[0]), ("علبة صلاح الدين 04", dishes[0]),
        ("علبة صلاح الدين 07", dishes[0]), ("علبة المشهد 02", dishes[1]),
        ("علبة المشهد 05", dishes[1]), ("علبة الأعظمية 03", dishes[2]),
        ("علبة الأعظمية 06", dishes[2]), ("علبة الفرقان 01", dishes[3]),
    ]
    boxes = [Box(name=n, dish_id=d.id, capacity=16, status="active") for n, d in box_rows]
    session.add_all(boxes)
    await session.flush()
    for index, box in enumerate(boxes):
        box.lat = (box_rows[index][1].lat or 36.19) + ((index % 3) - 1) * 0.002
        box.lng = (box_rows[index][1].lng or 37.13) + ((index % 2) - 0.5) * 0.003
    plans = [
        Plan(name="الأساسية", speed="2 Mbps", price=50000, description="تصفح واستخدام يومي", badge="", is_active=True),
        Plan(name="العائلية", speed="4 Mbps", price=75000, description="سرعة مناسبة للعائلة", badge="الأكثر طلباً", is_active=True),
        Plan(name="السريعة", speed="8 Mbps", price=120000, description="للعمل والترفيه", badge="", is_active=True),
        Plan(name="المميزة", speed="12 Mbps", price=170000, description="أداء أعلى للأجهزة المتعددة", badge="مميزة", is_active=True),
    ]
    session.add_all(plans)
    session.add_all([
        Router(name="MikroTik hAP lite", specs="لاسلكي 2.4GHz، مناسب للمنازل", price=650000, tag="موثوق", in_stock=True),
        Router(name="TP-Link Archer C6", specs="ثنائي النطاق AC1200، تغطية منزلية", price=950000, tag="الأكثر طلباً", in_stock=True),
        Router(name="NanoStation loco M2", specs="جهاز استقبال خارجي 2.4GHz", price=1200000, tag="خارجي", in_stock=True),
    ])
    names = [
        ("أحمد", "0933000001", 1), ("محمد", "0933000002", 1), ("سارة", "0933000003", 0),
        ("خالد", "0933000004", 2), ("نور", "0933000005", 2), ("ليلى", "0933000006", 3),
        ("عمر", "0933000007", 3), ("محمود", "0933000008", 4), ("ريم", "0933000009", 5),
        ("ياسر", "0933000010", 5), ("هبة", "0933000011", 6), ("فادي", "0933000012", 7),
    ]
    for index, (name, phone, box_index) in enumerate(names):
        box = boxes[box_index]
        session.add(Subscriber(
            name=name, phone=phone, box_id=box.id, router_model="TP-Link",
            plan_name=plans[index % len(plans)].name, price=plans[index % len(plans)].price,
            days_left=(index % 4) * 3 + 1,
            lat=box.lat + 0.0007, lng=box.lng - 0.0006,
        ))
    await session.commit()
    logger.info("Seeded initial Aleppo dishes, boxes, subscribers, plans, and routers")


@asynccontextmanager
async def lifespan(_: FastAPI):
    await initialize_database()
    async with database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with database.SessionLocal() as session:
        await seed_data(session)
    yield
    await close_database()


app = FastAPI(title="لمسة زين لخدمات الإنترنت", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def storefront(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api/public/summary")
async def public_summary(session: AsyncSession = Depends(get_session)):
    subscribers = await session.scalar(select(func.count(Subscriber.id)).where(Subscriber.days_left > 0)) or 0
    boxes = await session.scalar(select(func.count(Box.id)).where(Box.status == "active")) or 0
    dishes = await session.scalar(select(func.count(Dish.id))) or 0
    plans = (await session.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.price))).all()
    routers = (await session.scalars(select(Router).where(Router.in_stock.is_(True)).order_by(Router.id))).all()
    return {
        "trust_count": subscribers + 2140,
        "active_boxes": boxes,
        "dish_count": dishes,
        "plans": [serialize(p) for p in plans],
        "routers": [serialize(r) for r in routers],
    }


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse(
        request, "admin.html", {"authenticated": is_authenticated(request), "config_error": configuration_error()}
    )


@app.post("/admin/login")
async def admin_login(request: Request, password: str = Form(...)):
    if configuration_error():
        return templates.TemplateResponse(
            request, "admin.html", {"authenticated": False, "config_error": configuration_error()}, status_code=503
        )
    client_ip = request.client.host if request.client else "unknown"
    if not check_password_attempt(client_ip, password):
        return templates.TemplateResponse(
            request, "admin.html", {"authenticated": False, "login_error": "بيانات الدخول غير صحيحة أو تم إيقاف المحاولة مؤقتاً"},
            status_code=401,
        )
    response = RedirectResponse("/admin", status_code=303)
    response.set_cookie(
        COOKIE_NAME, create_session_token(), max_age=SESSION_MAX_AGE, httponly=True,
        secure=COOKIE_SECURE, samesite="strict", path="/",
    )
    return response


@app.post("/admin/logout")
async def admin_logout():
    response = RedirectResponse("/admin", status_code=303)
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=COOKIE_SECURE, samesite="strict")
    return response


@app.get("/api/admin/audit")
async def audit_log(_: AdminRequired, session: AsyncSession = Depends(get_session)):
    rows = (await session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(300))).all()
    return [serialize(row) for row in rows]


@app.get("/api/admin/records/{entity}")
async def list_entities(entity: str, _: AdminRequired, session: AsyncSession = Depends(get_session)):
    model = ENTITY_MODELS.get(entity)
    if model is None:
        raise HTTPException(404, "نوع البيانات غير موجود")
    query = select(model).order_by(model.id.desc())
    if entity == "subscribers":
        query = query.options(selectinload(Subscriber.box).selectinload(Box.dish))
        rows = (await session.scalars(query.limit(5000))).all()
        output = []
        for item in rows:
            data = serialize(item)
            box = item.box
            dish = box.dish if box else None
            data.update({"box_name": box.name if box else "", "dish_id": dish.id if dish else None,
                         "dish_name": dish.name if dish else ""})
            output.append(data)
        return output
    rows = (await session.scalars(query.limit(5000))).all()
    output = [serialize(row) for row in rows]
    if entity == "boxes":
        counts = dict((await session.execute(
            select(Subscriber.box_id, func.count(Subscriber.id)).group_by(Subscriber.box_id)
        )).all())
        for item in output:
            item["subscriber_count"] = counts.get(item["id"], 0)
    elif entity == "dishes":
        counts = dict((await session.execute(
            select(Box.dish_id, func.count(Subscriber.id))
            .join(Subscriber, Subscriber.box_id == Box.id).group_by(Box.dish_id)
        )).all())
        for item in output:
            item["subscriber_count"] = counts.get(item["id"], 0)
    return output


@app.post("/api/admin/records/{entity}")
async def create_entity(entity: str, body: dict[str, Any], _: AdminRequired, session: AsyncSession = Depends(get_session)):
    model = ENTITY_MODELS.get(entity)
    if model is None:
        raise HTTPException(404, "نوع البيانات غير موجود")
    data = {key: value for key, value in body.items() if key in ENTITY_FIELDS[entity]}
    if not data:
        raise HTTPException(422, "لا توجد بيانات صالحة")
    validate_entity_data(entity, data)
    try:
        row = model(**data)
        session.add(row)
        await session.flush()
        await audit(session, "ADD_" + entity.upper(), f"id={row.id}; name={getattr(row, 'name', '')}")
        await session.commit()
        return serialize(row)
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, "تعذر الحفظ: تحقق من الاسم الفريد والعلاقات المطلوبة") from exc
    except (TypeError, ValueError) as exc:
        await session.rollback()
        raise HTTPException(422, "قيمة أو حقل غير صالح") from exc


@app.put("/api/admin/records/{entity}/{row_id}")
async def update_entity(entity: str, row_id: int, body: dict[str, Any], _: AdminRequired,
                        session: AsyncSession = Depends(get_session)):
    model = ENTITY_MODELS.get(entity)
    if model is None:
        raise HTTPException(404, "نوع البيانات غير موجود")
    row = await session.get(model, row_id)
    if row is None:
        raise HTTPException(404, "السجل غير موجود")
    try:
        changes = {key: value for key, value in body.items() if key in ENTITY_FIELDS[entity]}
        if not changes:
            raise HTTPException(422, "لا توجد بيانات صالحة للتعديل")
        current = {key: getattr(row, key) for key in ENTITY_FIELDS[entity]}
        validate_entity_data(entity, changes, current)
        for key, value in changes.items():
            setattr(row, key, value)
        await session.flush()
        await audit(session, "EDIT_" + entity.upper(), f"id={row_id}; fields={','.join(changes)}")
        await session.commit()
        return serialize(row)
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, "تعذر التعديل: تحقق من الاسم الفريد والعلاقات المطلوبة") from exc
    except (TypeError, ValueError) as exc:
        await session.rollback()
        raise HTTPException(422, "قيمة أو حقل غير صالح") from exc


@app.delete("/api/admin/records/{entity}/{row_id}")
async def delete_entity(entity: str, row_id: int, _: AdminRequired, session: AsyncSession = Depends(get_session)):
    model = ENTITY_MODELS.get(entity)
    if model is None:
        raise HTTPException(404, "نوع البيانات غير موجود")
    row = await session.get(model, row_id)
    if row is None:
        raise HTTPException(404, "السجل غير موجود")
    try:
        await session.delete(row)
        await session.flush()
        await audit(session, "DELETE_" + entity.upper(), f"id={row_id}")
        await session.commit()
        return {"deleted": True}
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(409, "لا يمكن حذف هذا السجل لارتباطه بسجلات أخرى") from exc


@app.post("/api/admin/subscribers/{subscriber_id}/renew")
async def renew_subscriber(subscriber_id: int, _: AdminRequired, session: AsyncSession = Depends(get_session)):
    subscriber = await session.get(Subscriber, subscriber_id)
    if subscriber is None:
        raise HTTPException(404, "المشترك غير موجود")
    subscriber.days_left = max(0, subscriber.days_left) + 30
    subscriber.updated_at = datetime.now(timezone.utc)
    await audit(session, "RENEW_SUBSCRIBER", f"id={subscriber_id}; days_left={subscriber.days_left}")
    await session.commit()
    return serialize(subscriber)


@app.post("/api/admin/import-excel")
async def upload_excel(_: AdminRequired, file: UploadFile = File(...), session: AsyncSession = Depends(get_session)):
    try:
        content = bytearray()
        while chunk := await file.read(1024 * 1024):
            content.extend(chunk)
            if len(content) > 25 * 1024 * 1024:
                raise ValueError("حجم الملف يتجاوز الحد المسموح (25MB)")
        report = await import_subscribers(session, file.filename or "", bytes(content))
        await audit(session, "EXCEL_IMPORT", f"file={file.filename}; imported={report['imported']}; skipped={report['skipped']}")
        await session.commit()
        return report
    except ValueError as exc:
        await session.rollback()
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        await session.rollback()
        logger.exception("Excel import transaction failed")
        raise HTTPException(409, "فشل استيراد البيانات بسبب تعارض في السجلات") from exc


@app.get("/api/admin/export-backup")
async def export_backup(_: AdminRequired, session: AsyncSession = Depends(get_session)):
    tables = [("Subscribers", Subscriber), ("Boxes", Box), ("Dishes", Dish), ("Plans", Plan), ("Routers", Router)]
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for sheet, model in tables:
            rows = (await session.scalars(select(model).order_by(model.id))).all()
            frame = pd.DataFrame([serialize(row) for row in rows])
            for column in frame.select_dtypes(include=["object"]).columns:
                frame[column] = frame[column].map(
                    lambda value: "'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
                )
            frame.to_excel(writer, sheet_name=sheet, index=False)
    output.seek(0)
    return StreamingResponse(
        output, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="lamsat_zain_backup.xlsx"'},
    )


@app.get("/api/admin/map-data")
async def map_data(_: AdminRequired, session: AsyncSession = Depends(get_session)):
    dishes = (await session.scalars(select(Dish))).all()
    boxes = (await session.scalars(select(Box).options(selectinload(Box.subscribers)))).all()
    subscribers = (await session.scalars(
        select(Subscriber).options(selectinload(Subscriber.box).selectinload(Box.dish))
    )).all()
    return {
        "dishes": [serialize(dish) for dish in dishes],
        "boxes": [{"id": b.id, "name": b.name, "dish_id": b.dish_id, "lat": b.lat, "lng": b.lng,
                   "status": b.status, "capacity": b.capacity, "subscriber_count": len(b.subscribers)} for b in boxes],
        "subscribers": [{
            **serialize(s), "box_name": s.box.name, "dish_name": s.box.dish.name,
        } for s in subscribers],
    }

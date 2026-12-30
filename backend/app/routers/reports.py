"""What people see on the ground: reports with an optional photo, and advice on each one."""

import logging
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.limiter import limiter
from app.models.db_models import AdviceORM, ReportORM
from app.models.schemas import (
    AdviceSubmission, CommunityReport, ReportAdvice, ReportEdit, ReportStatus, ReportSubmission,
)
from app.paths import UPLOADS

logger = logging.getLogger(__name__)
router = APIRouter()

PHOTOS = UPLOADS / "reports"
PHOTOS.mkdir(parents=True, exist_ok=True)
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".heif"}


def photo_extension(filename: str) -> str:
    """The ending to store a photo under. A web page sent as a photo must not be served as one."""
    extension = Path(filename).suffix.lower()
    return extension if extension in PHOTO_TYPES else ".jpg"


def photo_file(photo_url: str) -> Path:
    """Where a report's photo is stored. Anyone can post any address, so only its last part counts."""
    return PHOTOS / Path(photo_url).name


def _as_schema(row: ReportORM) -> CommunityReport:
    return CommunityReport(
        id=row.id,
        basin_id=row.basin_id,
        status=ReportStatus(row.status),
        latitude=row.latitude,
        longitude=row.longitude,
        description=row.description,
        reporter_name=row.reporter_name,
        photo_url=row.photo_url,
        submitted_at=row.submitted_at,
        advice=[
            ReportAdvice(
                id=a.id,
                message=a.message,
                author_name=a.author_name,
                author_role=a.author_role,
                created_at=a.created_at,
            )
            for a in row.advice
        ],
    )


async def _report_or_404(session: AsyncSession, report_id: int) -> ReportORM:
    row = await session.get(ReportORM, report_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"Report #{report_id} not found")
    return row


async def _saved(session: AsyncSession, row: ReportORM) -> CommunityReport:
    await session.commit()
    await session.refresh(row)
    return _as_schema(row)


@router.post("/reports", response_model=CommunityReport)
@limiter.limit("5/minute")
async def submit_report(
    request: Request,
    report: ReportSubmission,
    session: AsyncSession = Depends(get_session),
):
    """
    Submit a community report from the field.

    Community members can report ground conditions via the app or SMS reply.
    Reports appear as pins on the map and serve as ground truth
    for model validation. Persisted to the shared database.
    """
    row = ReportORM(
        basin_id=report.basin_id,
        status=report.status.value,
        latitude=report.latitude,
        longitude=report.longitude,
        description=report.description,
        reporter_name=report.reporter_name,
        photo_url=report.photo_url,
    )
    session.add(row)
    saved = await _saved(session, row)
    logger.info(f"Community report #{row.id} submitted for {row.basin_id}")
    return saved


@router.post("/reports/upload", response_model=CommunityReport)
@limiter.limit("5/minute")
async def submit_report_with_photo(
    request: Request,
    basin_id: str = Form(...),
    status: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    description: Optional[str] = Form(None),
    reporter_name: Optional[str] = Form(None),
    photo: Optional[UploadFile] = File(None),
    session: AsyncSession = Depends(get_session),
):
    """
    Submit a community report with an optional photo upload.

    Accepts multipart/form-data so the mobile app can send the compressed
    JPEG binary alongside the report fields in a single request.
    """
    try:
        checked_status = ReportStatus(status)
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status '{status}'. Must be one of: {[s.value for s in ReportStatus]}",
        )

    row = ReportORM(
        basin_id=basin_id,
        status=checked_status.value,
        latitude=latitude,
        longitude=longitude,
        description=description,
        reporter_name=reporter_name,
    )
    session.add(row)
    saved = await _saved(session, row)
    logger.info(f"Community report #{row.id} submitted for {row.basin_id}")
    if not (photo and photo.filename):
        return saved

    # Saved first, because the name of the file starts with the id of the report.
    filename = f"{row.id}_{uuid.uuid4().hex[:8]}{photo_extension(photo.filename)}"
    (PHOTOS / filename).write_bytes(await photo.read())
    row.photo_url = f"/uploads/reports/{filename}"
    return await _saved(session, row)


@router.get("/reports", response_model=list[CommunityReport])
async def get_reports(
    basin_id: str = Query(None, description="Filter by basin ID"),
    limit: int = Query(50, description="Max number of records"),
    session: AsyncSession = Depends(get_session),
):
    """Get community reports (most recent last), optionally filtered by basin."""
    query = select(ReportORM)
    if basin_id:
        query = query.where(ReportORM.basin_id == basin_id)
    newest_first = (await session.scalars(query.order_by(ReportORM.id.desc()).limit(limit))).all()
    return [_as_schema(row) for row in reversed(newest_first)]


@router.patch("/reports/{report_id}", response_model=CommunityReport)
@limiter.limit("10/minute")
async def edit_report(
    request: Request,
    report_id: int,
    edit: ReportEdit,
    session: AsyncSession = Depends(get_session),
):
    """
    Edit a community report's status, description, or reporter name.

    Open to anyone using the app or the mobile app — Tayari is a shared,
    community-owned board, so a reporter can correct their own report and a
    coordinator can update a stale status (e.g. from `water_rising` to
    `all_clear`). Only the fields provided in the request are changed.
    """
    row = await _report_or_404(session, report_id)
    if edit.status is not None:
        row.status = edit.status.value
    if edit.description is not None:
        row.description = edit.description
    if edit.reporter_name is not None:
        row.reporter_name = edit.reporter_name
    return await _saved(session, row)


@router.delete("/reports/{report_id}", status_code=204)
@limiter.limit("10/minute")
async def delete_report(
    request: Request,
    report_id: int,
    session: AsyncSession = Depends(get_session),
):
    """
    Delete a community report and its advice thread.

    Also removes the uploaded photo from disk if present. Cascade on the advice
    relationship clears the thread automatically.
    """
    row = await _report_or_404(session, report_id)
    if row.photo_url:
        try:
            photo_file(row.photo_url).unlink(missing_ok=True)
        except OSError:
            logger.warning(f"Could not delete photo for report #{report_id}")
    await session.delete(row)
    await session.commit()
    logger.info(f"Report #{report_id} deleted")


@router.delete("/reports/{report_id}/advice/{advice_id}", response_model=CommunityReport)
@limiter.limit("10/minute")
async def delete_report_advice(
    request: Request,
    report_id: int,
    advice_id: int,
    session: AsyncSession = Depends(get_session),
):
    """Delete a single piece of advice from a report's thread."""
    advice = await session.get(AdviceORM, advice_id)
    if advice is None or advice.report_id != report_id:
        raise HTTPException(
            status_code=404,
            detail=f"Advice #{advice_id} not found on report #{report_id}",
        )
    await session.delete(advice)
    await session.commit()
    return _as_schema(await session.get(ReportORM, report_id))


@router.post("/reports/{report_id}/advice", response_model=CommunityReport)
@limiter.limit("10/minute")
async def add_report_advice(
    request: Request,
    report_id: int,
    advice: AdviceSubmission,
    session: AsyncSession = Depends(get_session),
):
    """
    Attach advice or guidance to a community report.

    Coordinators, responders, and fellow community members can respond to a
    field report with concrete guidance — where to evacuate, which road is
    passable, who to contact. The advice thread is returned with the report.
    """
    row = await _report_or_404(session, report_id)
    session.add(AdviceORM(
        report_id=report_id,
        message=advice.message.strip(),
        author_name=advice.author_name,
        author_role=advice.author_role,
    ))
    return await _saved(session, row)

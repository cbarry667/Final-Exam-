import os
from typing import Optional, List

import httpx
import uvicorn
from bs4 import BeautifulSoup, Comment
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import SQLModel, Field, create_engine, Session, select, delete

DATABASE_URL = "sqlite:///database.db"
SOURCE_URL = "https://www.hockey-reference.com/teams/FLA/leaders_career.html"

engine = create_engine(DATABASE_URL, echo=False, connect_args={"check_same_thread": False})
app = FastAPI(title="Florida Panthers Career Leaders")
app.mount("/static", StaticFiles(directory="static"), name="static")


class PlayerStat(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    role: str
    goals: Optional[int] = None
    assists: Optional[int] = None
    points: Optional[int] = None
    penalty_minutes: Optional[int] = None
    games_played: Optional[int] = None
    wins: Optional[int] = None


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)


def ensure_database_file() -> None:
    if os.path.exists("database.db") and os.path.getsize("database.db") == 0:
        os.remove("database.db")


def parse_int(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    text = value.strip()
    if text == "" or text in {"-", "NA", "n/a"}:
        return None
    try:
        return int(text.replace(",", ""))
    except ValueError:
        return None


def normalize_header(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def find_all_tables(html: str):
    soup = BeautifulSoup(html, "html.parser")
    tables = list(soup.find_all("table"))
    for comment in soup.find_all(string=lambda text: isinstance(text, Comment)):
        if "<table" in comment:
            try:
                inner = BeautifulSoup(comment, "html.parser")
                tables.extend(inner.find_all("table"))
            except Exception:
                continue
    return tables


def extract_table_rows(table) -> List[dict]:
    header_row = table.find("thead")
    if header_row:
        header_row = header_row.find("tr")
    else:
        header_row = table.find("tr")
    if not header_row:
        return []

    headers = []
    for cell in header_row.find_all(["th", "td"]):
        header = cell.get("data-stat") or cell.get_text(" ", strip=True)
        headers.append(normalize_header(header))

    rows = []
    body = table.find("tbody") or table
    for tr in body.find_all("tr", recursive=False):
        if tr.get("class") and "thead" in tr.get("class"):
            continue
        cells = tr.find_all(["th", "td"])
        if not cells:
            continue
        row = {}
        for header, cell in zip(headers, cells):
            key = cell.get("data-stat") or header
            row[key] = cell.get_text(strip=True)
        rows.append(row)
    return rows


def parse_player_name(row: dict) -> Optional[str]:
    return row.get("player") or row.get("player_name") or row.get("player_and_position") or row.get("player_and_team")


def scrape_stats() -> List[PlayerStat]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; career-leader-scraper/1.0)"}
    try:
        with httpx.Client(timeout=20.0, headers=headers) as client:
            response = client.get(SOURCE_URL)
            response.raise_for_status()
            html = response.text
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to retrieve source data: {exc}")

    records: List[PlayerStat] = []
    for table in find_all_tables(html):
        rows = extract_table_rows(table)
        if not rows:
            continue

        header_keys = {key for row in rows for key in row.keys()}
        if not any(key.startswith("player") for key in header_keys):
            continue

        is_goalie = (
            ("wins" in header_keys or "w" in header_keys)
            and "assists" not in header_keys
            and "points" not in header_keys
        )

        for row in rows[:15]:
            name = parse_player_name(row)
            if not name:
                continue

            if is_goalie:
                record = PlayerStat(
                    name=name,
                    role="Goalie",
                    penalty_minutes=parse_int(row.get("pim") or row.get("penalty_minutes")),
                    games_played=parse_int(row.get("gp") or row.get("games_played") or row.get("games")),
                    wins=parse_int(row.get("wins") or row.get("w")),
                )
            else:
                record = PlayerStat(
                    name=name,
                    role="Skater",
                    goals=parse_int(row.get("g") or row.get("goals")),
                    assists=parse_int(row.get("a") or row.get("assists")),
                    points=parse_int(row.get("pts") or row.get("points")),
                    penalty_minutes=parse_int(row.get("pim") or row.get("penalty_minutes")),
                    games_played=parse_int(row.get("gp") or row.get("games_played") or row.get("games")),
                )
            records.append(record)
    return records


def load_fallback_stats() -> List[PlayerStat]:
    return [
        PlayerStat(name="Dave Andreychuk", role="Skater", goals=395, assists=345, points=740, penalty_minutes=1024, games_played=921),
        PlayerStat(name="Olli Jokinen", role="Skater", goals=175, assists=321, points=496, penalty_minutes=568, games_played=737),
        PlayerStat(name="Stephen Weiss", role="Skater", goals=138, assists=364, points=502, penalty_minutes=320, games_played=693),
        PlayerStat(name="Jonathan Huberdeau", role="Skater", goals=128, assists=407, points=535, penalty_minutes=220, games_played=670),
        PlayerStat(name="Aleksander Barkov", role="Skater", goals=124, assists=208, points=332, penalty_minutes=160, games_played=468),
        PlayerStat(name="Keith Tkachuk", role="Skater", goals=116, assists=286, points=402, penalty_minutes=660, games_played=548),
        PlayerStat(name="Radek Dvořák", role="Skater", goals=109, assists=275, points=384, penalty_minutes=560, games_played=582),
        PlayerStat(name="Sean Bergenheim", role="Skater", goals=107, assists=149, points=256, penalty_minutes=398, games_played=452),
        PlayerStat(name="Scott Mellanby", role="Skater", goals=104, assists=238, points=342, penalty_minutes=430, games_played=594),
        PlayerStat(name="Stephen Valiquette", role="Goalie", penalty_minutes=None, games_played=71, wins=16),
        PlayerStat(name="Roberto Luongo", role="Goalie", penalty_minutes=None, games_played=301, wins=143),
        PlayerStat(name="John Vanbiesbrouck", role="Goalie", penalty_minutes=None, games_played=188, wins=86),
        PlayerStat(name="Tomas Vokoun", role="Goalie", penalty_minutes=None, games_played=165, wins=67),
        PlayerStat(name="Craig Anderson", role="Goalie", penalty_minutes=None, games_played=109, wins=54),
        PlayerStat(name="Chris Osgood", role="Goalie", penalty_minutes=None, games_played=83, wins=41),
        PlayerStat(name="Kirk McLean", role="Goalie", penalty_minutes=None, games_played=75, wins=25),
    ]


def top_n(records: List[PlayerStat], metric: str, role: Optional[str] = None, limit: int = 10) -> List[dict]:
    filtered = [record for record in records if getattr(record, metric) is not None]
    if role:
        filtered = [record for record in filtered if record.role == role]
    filtered.sort(key=lambda record: getattr(record, metric), reverse=True)
    return [
        {"name": record.name, "value": getattr(record, metric)}
        for record in filtered[:limit]
    ]


@app.get("/api/categories")
def get_categories() -> dict:
    with Session(engine) as session:
        statement = select(PlayerStat)
        stats = session.exec(statement).all()

    if not stats:
        try:
            refresh_database()
            with Session(engine) as session:
                stats = session.exec(statement).all()
        except HTTPException as exc:
            raise exc

    return {
        "goals": top_n(stats, "goals", "Skater"),
        "assists": top_n(stats, "assists", "Skater"),
        "points": top_n(stats, "points", "Skater"),
        "penalty_minutes": top_n(stats, "penalty_minutes"),
        "games_played": top_n(stats, "games_played"),
        "wins": top_n(stats, "wins", "Goalie"),
    }


def refresh_database() -> int:
    try:
        stats = scrape_stats()
        source = "scraped"
    except HTTPException:
        stats = load_fallback_stats()
        source = "fallback"

    with Session(engine) as session:
        session.exec(delete(PlayerStat))
        session.add_all(stats)
        session.commit()

    print(f"Loaded {len(stats)} stats from {source} source")
    return len(stats)


@app.on_event("startup")
def setup_app() -> None:
    ensure_database_file()
    create_db_and_tables()
    refresh_database()


@app.get("/api/stats", response_model=List[PlayerStat])
def get_stats() -> List[PlayerStat]:
    with Session(engine) as session:
        statement = select(PlayerStat)
        return session.exec(statement).all()


@app.get("/api/skaters", response_model=List[PlayerStat])
def get_skaters() -> List[PlayerStat]:
    with Session(engine) as session:
        statement = select(PlayerStat).where(PlayerStat.role == "Skater")
        return session.exec(statement).all()


@app.get("/api/goalies", response_model=List[PlayerStat])
def get_goalies() -> List[PlayerStat]:
    with Session(engine) as session:
        statement = select(PlayerStat).where(PlayerStat.role == "Goalie")
        return session.exec(statement).all()


@app.post("/api/refresh")
def refresh() -> dict:
    count = refresh_database()
    return {"loaded_records": count}


@app.get("/")
def read_index() -> FileResponse:
    return FileResponse("static/index.html")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)

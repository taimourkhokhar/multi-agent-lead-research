"""Where everything is saved. SQLite on a laptop, Postgres online.

LangGraph saves the notebook after every step (the "checkpointer"). So a run can stop, wait for a person, and go on later.
Two small tables of our own stand beside it: the runs, and the companies that a person has approved.
"""
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from psycopg.rows import dict_row
from sqlalchemy import JSON, Column, DateTime, Integer, MetaData, String, Table, create_engine, delete, event, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool

meta = MetaData()
runs = Table("runs", meta,
             Column("id", String(40), primary_key=True), Column("visitor", String(40), index=True), Column("began", DateTime, index=True),
             Column("goal", String(200)), Column("want", Integer), Column("web", String(10), default="demo"), Column("sells", String(120), default=""), Column("requests", Integer, default=0), Column("busy_until", DateTime))
companies = Table("companies", meta,  # the first two columns together are unique: one run saves a shop only once
                  Column("run", String(40), primary_key=True), Column("shop", String(80), primary_key=True), Column("saved", DateTime), Column("content", JSON))
KEEP = timedelta(days=2)


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Store:
    def __init__(self, url: str):
        if address := re.search(r"postgres(ql)?://[^\s'\"]+", url):  # Neon also offers a whole command around the address
            url = address[0]
        self.url, self.postgres = url, url.startswith("postgres")
        if self.postgres:
            self.engine = create_engine("postgresql+psycopg://" + url.split("://", 1)[1], poolclass=NullPool, connect_args={"prepare_threshold": None, "connect_timeout": 15})
            self.prepare()
        else:
            self.file = url.removeprefix("sqlite:///")
            Path(self.file).parent.mkdir(parents=True, exist_ok=True)
            self.engine = create_engine(f"sqlite:///{self.file}", connect_args={"timeout": 60, "check_same_thread": False})

            @event.listens_for(self.engine, "connect")
            def prepare(connection, _):
                connection.execute("PRAGMA journal_mode=WAL")
            meta.create_all(self.engine)
            with self.engine.begin() as db:  # a file from an earlier version has two columns less
                there = {row[1] for row in db.exec_driver_sql("PRAGMA table_info(runs)")}
                for name in {"web", "sells"} - there:
                    db.exec_driver_sql(f"ALTER TABLE runs ADD COLUMN {name} VARCHAR(120)")

    def prepare(self) -> None:
        """Online, two copies of the app can start in the same second. Then one of them has to try again."""
        for wait in (1, 2, 4, None):
            try:
                with self.checkpoints() as saver:
                    saver.setup()
                return meta.create_all(self.engine)
            except psycopg.OperationalError:
                raise
            except Exception:
                if wait is None:
                    raise
                time.sleep(wait)

    @contextmanager
    def checkpoints(self):
        """LangGraph's own memory, open for one step."""
        if self.postgres:
            with psycopg.connect(self.url, autocommit=True, prepare_threshold=None, row_factory=dict_row, connect_timeout=15) as connection:
                yield PostgresSaver(connection)
        else:
            connection = sqlite3.connect(self.file, check_same_thread=False, timeout=60)
            try:
                yield SqliteSaver(connection)
            finally:
                connection.close()

    def add_run(self, run: str, visitor: str, goal: str, want: int, web: str = "demo", sells: str = "") -> None:
        with self.engine.begin() as db:
            db.execute(runs.insert().values(id=run, visitor=visitor, began=now(), goal=goal, want=want, web=web, sells=sells, requests=0, busy_until=now()))

    def run(self, run: str, visitor: str):
        with self.engine.connect() as db:
            return db.execute(select(runs).where(runs.c.id == run, runs.c.visitor == visitor)).mappings().first()

    def count_today(self, visitor: str | None = None, web: str = "") -> int:
        question = select(func.count()).select_from(runs).where(runs.c.began > now() - timedelta(hours=24))
        if web:
            question = question.where(runs.c.web == web)
        with self.engine.connect() as db:
            return db.scalar(question.where(runs.c.visitor == visitor) if visitor else question)

    def take(self, run: str, seconds: int = 120) -> bool:
        """Only one step at a time. Two windows can't move the same run twice."""
        with self.engine.begin() as db:
            return db.execute(update(runs).where(runs.c.id == run, runs.c.busy_until <= now()).values(busy_until=now() + timedelta(seconds=seconds))).rowcount == 1

    def give_back(self, run: str, requests: int) -> None:
        with self.engine.begin() as db:
            db.execute(update(runs).where(runs.c.id == run).values(busy_until=now(), requests=runs.c.requests + requests))

    def save_company(self, run: str, shop: str, content: dict) -> bool:
        try:
            with self.engine.begin() as db:
                db.execute(companies.insert().values(run=run, shop=shop, saved=now(), content=content))
            return True
        except IntegrityError:
            return False  # it is already there

    def saved_companies(self, run: str) -> list[dict]:
        with self.engine.connect() as db:
            return [{"shop": r.shop, **r.content} for r in db.execute(select(companies).where(companies.c.run == run).order_by(companies.c.saved))]

    def tidy_up(self) -> None:
        """Old runs are deleted when somebody starts a new one."""
        with self.engine.begin() as db:
            old = [r.id for r in db.execute(select(runs.c.id).where(runs.c.began < now() - KEEP).limit(20))]
            if old:
                db.execute(delete(companies).where(companies.c.run.in_(old)))
                db.execute(delete(runs).where(runs.c.id.in_(old)))
        with self.checkpoints() as saver:
            for run in old:
                saver.delete_thread(run)

"""SQLite integration tests for the SQLAlchemy project persistence schema."""

import pytest
from aegislps_domain.db_models import (
    Base,
    ConductorNodeDB,
    ProjectDB,
    SeparationPointDB,
)
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


@pytest.fixture
def db_engine():
    engine = create_engine("sqlite+pysqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(connection, _connection_record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_project_defaults_timestamps_and_child_relationships(db_engine):
    with Session(db_engine) as session:
        project = ProjectDB(id="p-1", name="Substation")
        project.nodes.append(ConductorNodeDB(id="n-1", x=1.0, y=2.0, z=3.0))
        project.separation_points.append(
            SeparationPointDB(
                id="s-1",
                name="HVAC clearance",
                x=4.0,
                y=5.0,
                z=6.0,
                associated_node_id="n-1",
                physical_distance_m=0.8,
            )
        )
        session.add(project)
        session.commit()
        session.expire_all()

        loaded = session.get(ProjectDB, "p-1")
        assert loaded is not None
        assert loaded.lps_class == "I"
        assert loaded.building_length == pytest.approx(20.0)
        assert loaded.building_width == pytest.approx(10.0)
        assert loaded.building_height == pytest.approx(15.0)
        assert loaded.roof_type == "flat"
        assert loaded.created_at is not None
        assert loaded.updated_at is not None
        assert len(loaded.nodes) == 1
        assert loaded.nodes[0].node_type == "air_termination"
        assert len(loaded.separation_points) == 1
        assert loaded.separation_points[0].insulation_medium == "air"


def test_project_delete_cascades_to_owned_children(db_engine):
    with Session(db_engine) as session:
        project = ProjectDB(id="p-cascade", name="Cascade Project")
        project.nodes.append(ConductorNodeDB(id="n-cascade", x=0.0, y=0.0, z=10.0))
        project.separation_points.append(
            SeparationPointDB(
                id="s-cascade",
                name="Touch point",
                x=1.0,
                y=1.0,
                z=0.0,
                associated_node_id="n-cascade",
                physical_distance_m=1.0,
            )
        )
        session.add(project)
        session.commit()

        session.delete(project)
        session.commit()

        assert session.get(ProjectDB, "p-cascade") is None
        assert session.get(ConductorNodeDB, "n-cascade") is None
        assert session.get(SeparationPointDB, "s-cascade") is None


def test_child_rows_enforce_project_foreign_key(db_engine):
    with Session(db_engine) as session:
        session.add(ConductorNodeDB(id="orphan", project_id="missing", x=0, y=0, z=0))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()


def test_required_columns_and_primary_keys_are_enforced(db_engine):
    with Session(db_engine) as session:
        session.add(ProjectDB(id="p-required", name=None))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        session.add(ProjectDB(id="p-unique", name="First"))
        session.commit()
        session.add(ProjectDB(id="p-unique", name="Duplicate"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

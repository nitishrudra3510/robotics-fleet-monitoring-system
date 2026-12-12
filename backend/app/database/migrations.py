from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def migrate_robot_simulation_fields(engine: Engine) -> None:
    with engine.begin() as connection:
        columns = {
            column["name"] for column in inspect(connection).get_columns("robots")
        }
        if "current_task" not in columns:
            connection.execute(
                text("ALTER TABLE robots ADD COLUMN current_task VARCHAR(128)")
            )

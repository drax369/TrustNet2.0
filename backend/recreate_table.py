from app.db.database import engine
from app.db.models import ApplicationQueue, Base

ApplicationQueue.__table__.drop(engine, checkfirst=True)
Base.metadata.create_all(engine, tables=[ApplicationQueue.__table__])
print("application_queue table recreated with new schema")
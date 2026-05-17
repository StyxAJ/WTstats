from pathlib import Path
from ..database import SessionLocal, Base, engine
from ..models import Vehicle

import pandas as pd

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)

    df = pd.read_csv(Path(__file__).parent / "planes.csv")
    df = df.rename(columns={"type": "vehicle_type"})
    db = SessionLocal()
    for row in df.itertuples(index=False):
        vehicle = Vehicle(
            name=row.name,
            nation=row.nation,
            rank=row.rank,
            vehicle_type=row.vehicle_type,
            br_arb=row.br_arb,
            url=row.url,
        )

        db.add(vehicle)
    db.commit()
    db.close()

    print("Seeding complete!")

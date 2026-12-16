from sqlalchemy.orm import Session

from app.models.entities import Industry

DEFAULT_INDUSTRIES: list[tuple[str, str]] = [
    ("Industrial Machinery Maintenance", "Heavy machinery servicing, lubrication, alignment & preventive checks"),
    ("Electrical Maintenance", "Switchgear, panels, transformers, wiring & load safety verification"),
    ("Mechanical Maintenance", "Pumps, motors, gearboxes, bearings & mechanical assemblies"),
    ("Construction and Civil Engineering", "Structural checks, concrete curing, rebar & site safety inspections"),
    ("Manufacturing and Production", "Assembly line calibration, tooling QA & production equipment checks"),
    ("IT Infrastructure and Hardware Maintenance", "Server racks, UPS, structured cabling & data-center cooling"),
    ("Facility Management", "HVAC, building utilities, elevators & general facility upkeep"),
    ("Plumbing and Installation", "Piping, pressure manifolds, valves, drainage & fixture installation"),
    ("Automotive Service and Maintenance", "Fleet servicing, engine diagnostics, brakes & safety checks"),
    ("Agriculture Equipment Maintenance", "Tractors, harvesters, irrigation pumps & farm machinery"),
    ("Warehouse and Logistics Operations", "Forklifts, racking integrity, loading docks & cold storage"),
    ("Cleaning and Sanitation Services", "Industrial sanitation, cleanroom sterilization & hygiene audits"),
    ("Safety Inspections", "PPE, fire suppression, lockout/tagout & EHS compliance checks"),
    ("Quality Control", "Finished goods inspection, tolerance testing & defect verification"),
    ("Equipment Installation", "New equipment commissioning, anchoring & acceptance testing"),
    ("General Field Service Work", "On-site repairs, customer installations & field inspections"),
]


def ensure_default_industries(db: Session, company_id: int) -> None:
    existing = {
        row.name.lower()
        for row in db.query(Industry).filter(Industry.company_id == company_id).all()
    }
    for name, desc in DEFAULT_INDUSTRIES:
        if name.lower() not in existing:
            db.add(
                Industry(
                    company_id=company_id,
                    name=name,
                    description=desc,
                    is_default=True,
                )
            )
    db.flush()

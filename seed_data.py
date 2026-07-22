import json
from main import SessionLocal, LegalSectionDB

def seed_bulk_data():
    db = SessionLocal()
    
    # Load JSON file
    try:
        with open("sample_laws.json", "r", encoding="utf-8") as file:
            laws_data = json.load(file)
    except FileNotFoundError:
        print("Error: sample_laws.json file not found.")
        return

    added_count = 0
    skipped_count = 0

    for item in laws_data:
        # Check if the section already exists to avoid duplicates
        existing = db.query(LegalSectionDB).filter(
            LegalSectionDB.act_code == item["act_code"].lower(),
            LegalSectionDB.section_number == item["section_number"]
        ).first()

        if not existing:
            new_section = LegalSectionDB(
                act_code=item["act_code"].lower(),
                act_name=item["act_name"],
                section_number=item["section_number"],
                title=item["title"],
                description=item["description"],
                ipc_equivalent=item.get("ipc_equivalent")
            )
            db.add(new_section)
            added_count += 1
        else:
            skipped_count += 1

    db.commit()
    db.close()
    
    print(f"🎉 Success! Added {added_count} new sections to the database.")
    if skipped_count > 0:
        print(f"ℹ️ Skipped {skipped_count} sections (already existed).")

if __name__ == "__main__":
    seed_bulk_data()
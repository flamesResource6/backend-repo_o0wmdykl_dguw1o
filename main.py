import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="DVM Student Portal API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- Data Models ----------
class Resource(BaseModel):
    type: str = Field(..., description="Type of resource: pdf, notes, key_points, mcqs, short_qs, long_qs, past_papers, manual, diagrams")
    title: str
    url: Optional[str] = None
    description: Optional[str] = None

class Subject(BaseModel):
    code: Optional[str] = None
    name: str
    semester: int
    resources: List[Resource] = []

class Semester(BaseModel):
    number: int
    subjects: List[Subject]


# ---------- Helpers ----------
def sample_semester_data() -> List[Semester]:
    subjects_by_sem = {
        1: ["Anatomy I", "Physiology I", "Biochemistry I", "Islamiat / Pak Studies", "English"],
        2: ["Anatomy II", "Physiology II", "Biochemistry II", "Animal Husbandry", "Computer Skills"],
        3: ["Histology", "Embryology", "General Pathology", "Parasitology I", "Microbiology I"],
        4: ["Systemic Anatomy", "Systemic Physiology", "Immunology", "Parasitology II", "Microbiology II"],
        5: ["Pharmacology I", "Pathology I", "Animal Nutrition I", "Epidemiology", "Biostatistics"],
        6: ["Pharmacology II", "Pathology II", "Animal Nutrition II", "Toxicology", "Public Health"],
        7: ["Surgery I", "Theriogenology I", "Medicine I", "Poultry Production", "Wildlife"],
        8: ["Surgery II", "Theriogenology II", "Medicine II", "Clinical Pathology", "Diagnostics"],
        9: ["Ruminant Medicine", "Equine Medicine", "Small Animal Medicine", "Infectious Diseases", "Meat Inspection"],
        10: ["Farm Management", "Field Training", "Professional Ethics", "Research Project", "Elective"]
    }
    semesters: List[Semester] = []
    for num in range(1, 11):
        subs = []
        for s in subjects_by_sem.get(num, []):
            resources = [
                Resource(type="key_points", title=f"{s} – Key Concepts"),
                Resource(type="diagrams", title=f"{s} – Labeled Diagrams"),
                Resource(type="mcqs", title=f"{s} – Practice MCQs"),
                Resource(type="notes", title=f"{s} – Handwritten Notes"),
                Resource(type="pdf", title=f"{s} – Recommended Textbook"),
                Resource(type="short_qs", title=f"{s} – Important Short Questions"),
                Resource(type="long_qs", title=f"{s} – Important Long Questions"),
                Resource(type="manual", title=f"{s} – Practical Manual"),
            ]
            subs.append(Subject(name=s, semester=num, resources=resources))
        semesters.append(Semester(number=num, subjects=subs))
    return semesters


def get_db():
    try:
        from database import db
        return db
    except Exception:
        return None


# ---------- Routes ----------
@app.get("/", tags=["root"])
def read_root():
    return {"message": "DVM Student Portal Backend is running"}


@app.get("/api/semesters", response_model=List[Semester])
def list_semesters():
    db = get_db()
    if db is None:
        return sample_semester_data()

    semesters: List[Semester] = []
    try:
        sem_numbers = sorted(set([doc.get("semester") for doc in db.subject.find() if doc.get("semester")]))
        if not sem_numbers:
            return sample_semester_data()
        for n in sem_numbers:
            subjects_docs = list(db.subject.find({"semester": n}))
            subjects = []
            for sd in subjects_docs:
                res = [Resource(**r) for r in sd.get("resources", [])]
                subjects.append(Subject(name=sd.get("name"), semester=n, resources=res, code=sd.get("code")))
            semesters.append(Semester(number=n, subjects=subjects))
        return semesters
    except Exception:
        return sample_semester_data()


@app.get("/api/semesters/{number}", response_model=Semester)
def get_semester(number: int):
    db = get_db()
    if db is None:
        data = [s for s in sample_semester_data() if s.number == number]
        if not data:
            raise HTTPException(status_code=404, detail="Semester not found")
        return data[0]
    try:
        subjects_docs = list(db.subject.find({"semester": number}))
        if not subjects_docs:
            data = [s for s in sample_semester_data() if s.number == number]
            if not data:
                raise HTTPException(status_code=404, detail="Semester not found")
            return data[0]
        subjects = []
        for sd in subjects_docs:
            res = [Resource(**r) for r in sd.get("resources", [])]
            subjects.append(Subject(name=sd.get("name"), semester=number, resources=res, code=sd.get("code")))
        return Semester(number=number, subjects=subjects)
    except Exception:
        data = [s for s in sample_semester_data() if s.number == number]
        if not data:
            raise HTTPException(status_code=404, detail="Semester not found")
        return data[0]


class SubjectNotes(BaseModel):
    subject: str
    bullets: List[str]

@app.get("/api/subjects/quick-notes", response_model=List[SubjectNotes])
def quick_notes():
    notes = [
        SubjectNotes(subject="Anatomy", bullets=["Bones: axial vs appendicular", "Muscles: origin, insertion, action", "Circulation: systemic vs pulmonary"]),
        SubjectNotes(subject="Physiology", bullets=["Digestion: ruminant vs monogastric", "Respiration: compliance, volumes", "Hormones: endocrine axes"]),
        SubjectNotes(subject="Pathology", bullets=["Gross vs microscopic lesions", "Inflammation stages", "Common diseases"]),
        SubjectNotes(subject="Animal Nutrition", bullets=["Rations: maintenance vs production", "Energy systems: TDN, ME, NE", "Minerals & vitamins"]),
        SubjectNotes(subject="Pharmacology", bullets=["Dosage tables by species", "Antibiotic classes", "Withdrawal periods"]),
        SubjectNotes(subject="Surgery", bullets=["Instruments: forceps, retractors", "Asepsis steps", "Common sutures & knots"]),
        SubjectNotes(subject="Parasitology", bullets=["Life cycles diagrams", "Diagnostic stages", "Control strategies"]),
        SubjectNotes(subject="Microbiology", bullets=["Staining charts", "Culture media", "Zoonoses"]),
        SubjectNotes(subject="Medicine", bullets=["Treatment protocols by system", "Fluid therapy plans", "Vaccination schedules"]),
    ]
    return notes


class SearchResult(BaseModel):
    context: str
    title: str
    semester: Optional[int] = None
    subject: Optional[str] = None
    type: Optional[str] = None

@app.get("/api/search", response_model=List[SearchResult])
def search(q: str = Query("", min_length=1)):
    ql = q.lower()
    results: List[SearchResult] = []
    for sem in sample_semester_data():
        for subj in sem.subjects:
            if ql in subj.name.lower():
                results.append(SearchResult(context="subject", title=subj.name, semester=sem.number, subject=subj.name))
            for r in subj.resources:
                if ql in r.title.lower() or ql in r.type.lower():
                    results.append(SearchResult(context="resource", title=r.title, semester=sem.number, subject=subj.name, type=r.type))
    # De-duplicate by title
    seen = set()
    unique = []
    for r in results:
        if r.title not in seen:
            unique.append(r)
            seen.add(r.title)
    return unique[:50]


@app.get("/test")
def test_database():
    response = {
        "backend": "✅ Running",
        "database": "❌ Not Available",
        "database_url": None,
        "database_name": None,
        "connection_status": "Not Connected",
        "collections": []
    }

    try:
        from database import db
        if db is not None:
            response["database"] = "✅ Available"
            response["database_url"] = "✅ Configured"
            response["database_name"] = db.name if hasattr(db, 'name') else "✅ Connected"
            response["connection_status"] = "Connected"
            try:
                collections = db.list_collection_names()
                response["collections"] = collections[:10]
                response["database"] = "✅ Connected & Working"
            except Exception as e:
                response["database"] = f"⚠️  Connected but Error: {str(e)[:50]}"
        else:
            response["database"] = "⚠️  Available but not initialized"
    except ImportError:
        response["database"] = "❌ Database module not found"
    except Exception as e:
        response["database"] = f"❌ Error: {str(e)[:50]}"

    response["database_url"] = "✅ Set" if os.getenv("DATABASE_URL") else "❌ Not Set"
    response["database_name"] = "✅ Set" if os.getenv("DATABASE_NAME") else "❌ Not Set"
    return response


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)

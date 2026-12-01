from pathlib import Path
import hashlib,json
HERE=Path(__file__).resolve().parent
for meta in (HERE/"raw").glob("*.command.json"):
    info=json.loads(meta.read_text(encoding="utf-8"))
    target=HERE/"raw"/(info["name"]+".inputs")
    target.mkdir(exist_ok=True)
    for name,expected in info["sha256"].items():
        source=Path(name)
        if source.suffix==".jar": continue
        data=source.read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected and info["name"]=="core_smoke_v1":
            text=data.decode("utf-8")
            if source.suffix==".tla":
                text=text.replace("Kinds, Partitions, DetailedNetwork, Fault, Witness","Kinds, Partitions, Fault, Witness")
                text=text.replace("/\\ DetailedNetwork /\\ d \\in Dots", "/\\ d \\in Dots")
                text=text.replace("/\\ IF DetailedNetwork THEN <<r,d>> \\in flight ELSE\n       d \\in Dots /\\ r#d[1] /\\ d[2]>st[r].v[d[1]]\n  /\\ r \\in online /\\ d[1] \\in online", "/\\ <<r,d>> \\in flight /\\ r \\in online /\\ d[1] \\in online")
            if source.suffix==".cfg": text=text.replace(" DetailedNetwork = TRUE\n", "")
            data=text.encode("utf-8")
        assert hashlib.sha256(data).hexdigest()==expected,(info["name"],source)
        (target/source.name).write_bytes(data)
print("Archived hash-matching inputs for all existing runs.")

"""Single offline entry point. Run from this directory."""
import sys
sys.dont_write_bytecode=True
import hashlib,json,platform,time,unittest
from pathlib import Path
import audit,study,followup,figures,test_leasebench

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    start=time.monotonic()
    print("Python",platform.python_version(),platform.system(),platform.machine(),flush=True)
    Path("results").mkdir(exist_ok=True)
    tests=unittest.defaultTestLoader.loadTestsFromModule(test_leasebench)
    if not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful():
        raise RuntimeError("tests")
    report=audit.run()
    report.update(entrypoint="python3 reproduce.py",hardware="Apple M4 CPU, 16 GiB",
                  reference_environment="macOS 26.2 arm64, CPython 3.9.6",seeds=[],
                  runtime_reference="See logs/06-full.log for wall seconds",
                  extension=study.run(),exploratory=followup.run())
    figures.draw()
    sources=sorted([*Path("inputs").glob("*"),*Path(".").glob("*.py"),
                    *map(Path,["case.json","events.json","replay.json","PROTOCOL.md","FOLLOWUP.md"])])
    report["inputs_sha256"]={str(p):digest(p) for p in sources}
    Path("results.json").write_text(json.dumps(report,indent=2,sort_keys=True,default=str)+"\n")
    paths=[Path("results.json")]+sorted(Path("results").glob("*.*"))
    Path("OUTPUTS.sha256").write_text("".join(f"{digest(p)}  {p}\n" for p in paths))
    print("All checks passed. Elapsed seconds",round(time.monotonic()-start,3))

if __name__=="__main__":
    main()

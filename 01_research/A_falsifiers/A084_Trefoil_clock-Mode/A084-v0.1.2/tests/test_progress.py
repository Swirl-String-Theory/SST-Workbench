import json
from trefoil_clock.progress import Heartbeat

def test_heartbeat_writes_status_and_journal(tmp_path):
 h=Heartbeat(tmp_path,"cpu_fp64",every_seconds=999)
 h.emit(phase="initialization",fraction=0,force=True)
 h.emit(phase="execute",fraction=0.5,step=5,steps=10,cfl=0.12,force=True)
 h.emit(phase="complete",fraction=1,state="COMPLETED_EXPLORATORY",force=True)
 obj=json.loads((tmp_path/"HEARTBEAT.json").read_text())
 assert obj["state"]=="COMPLETED_EXPLORATORY" and obj["is_scientific_certification"] is False
 assert len((tmp_path/"PROGRESS.jsonl").read_text().splitlines())==3
 assert obj["fraction_completed"]==1.0

"""Insert a fictional 12-site demo dataset if the database is empty."""
from app import db, init_db, calculate
from contextlib import closing
from datetime import datetime, timezone

DEMO = [
("Govt. School A","Rural North",520,-88,7,3,240,12),
("Learning Centre B","Rural East",380,-72,15,8,120,5),
("Govt. School C","Hill Region",450,-92,4,2,280,18),
("School D","Rural South",610,-65,24,18,65,2),
("Learning Centre E","Remote West",290,-83,9,4,210,10),
("Govt. School F","Rural Central",720,-76,12,6,180,8),
("School G","Semi-urban",540,-58,27,35,35,1),
("Learning Centre H","Hill Region",260,-90,5,2,260,16),
("Govt. School I","Rural East",400,-70,18,12,90,4),
("School J","Remote North",350,-80,10,5,195,9),
("Learning Centre K","Rural South",170,-62,25,25,45,1),
("Govt. School L","Rural West",90,-86,8,3,230,13),
]
init_db()
with closing(db()) as con:
    if con.execute("SELECT COUNT(*) FROM sites").fetchone()[0] == 0:
        for name,area,students,rssi,snr,bw,lat,loss in DEMO:
            s={"name":name,"area":area,"students":students,"rssi":rssi,"snr":snr,"bandwidth":bw,"latency":lat,"packet_loss":loss}
            score,issue,rec,_=calculate(s)
            con.execute("""INSERT INTO sites(name,area,students,rssi,snr,bandwidth,latency,packet_loss,score,main_issue,recommendation,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(name,area,students,rssi,snr,bw,lat,loss,score,issue,rec,datetime.now(timezone.utc).isoformat()))
        con.commit()
        print("Inserted 12 fictional demo schools.")
    else:
        print("Database already contains records; no seed rows inserted.")

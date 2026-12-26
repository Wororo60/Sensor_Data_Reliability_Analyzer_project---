"""Basic smoke tests. Run: python test_project.py"""
from modules import raid_calculations as c
from modules.raid_simulation import strip_data_to_disks
assert round(c.rotational_latency_ms(15000),2) == 2.00
assert c.write_penalty("RAID 5") == 4
assert c.usable_capacity_gb(4,200,"RAID 5") == 600
mapping=strip_data_to_disks([b"a",b"b",b"c",b"d"],2,raid_level="RAID 0")
assert [len(x) for x in mapping] == [2,2]
print("All basic smoke tests passed.")

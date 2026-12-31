"""Damage good and bad files at random and see that every one ends with an answer or a plain refusal."""
import io, json, logging, random, sys, time, warnings
from collections import Counter
from printproof.proof import Unreadable, proof
logging.disable(50); warnings.simplefilter("ignore")
rnd = random.Random(int(sys.argv[1])); files = [x["path"] for x in json.load(open("data/index.json")) if x["part"] == "design"]
seen, slow = Counter(), (0, 0)
for i in range(int(sys.argv[2])):
    p = rnd.choice(files); b = bytearray(open(p, "rb").read())
    if len(b) > 300_000: continue
    kind = rnd.randrange(3)
    if kind == 0: b = b[:rnd.randrange(len(b))]
    elif kind == 1:
        for _ in range(rnd.randint(1, 30)): b[rnd.randrange(len(b))] = rnd.randrange(256)
    else:
        a = rnd.randrange(len(b)); del b[a:a + rnd.randint(1, 400)]
    t = time.time()
    try: r = proof(io.BytesIO(bytes(b))); seen["answer"] += 1; seen["part not checked"] += bool(r.skipped)
    except Unreadable: seen["refused"] += 1
    except Exception as e: seen["CRASH " + repr(e)[:90]] += 1; open(f"{sys.argv[3]}/crash{i}.pdf", "wb").write(b)
    slow = max(slow, (round(time.time() - t, 2), i))
print(dict(seen), "slowest", slow)

"""Persian neural voice for one stand-alone video: fa/<id>/lines.json -> fa/<id>/voice/NN.mp3 + words.json"""
import asyncio, json, sys, pathlib, edge_tts
d = pathlib.Path(__file__).parent / sys.argv[1]; o = d / "voice"; o.mkdir(exist_ok=True)
V = sys.argv[2] if len(sys.argv) > 2 else "fa-IR-FaridNeural"
async def one(i, t):
    for k in range(5):
        try:
            c = edge_tts.Communicate(t, V, rate="+4%", boundary="WordBoundary"); a = b""; w = []
            async for m in c.stream():
                if m["type"] == "audio": a += m["data"]
                elif m["type"] == "WordBoundary": w.append([m["offset"] / 1e7, m["duration"] / 1e7, m["text"]])
            assert len(a) > 3000
            (o / f"{i:02d}.mp3").write_bytes(a); return w
        except Exception as e:
            print(i, k, repr(e), flush=True); await asyncio.sleep(4)
    raise SystemExit(f"line {i} failed")
async def main():
    L = json.load(open(d / "lines.json")); W = [await one(i, x.get("say", x["text"])) for i, x in enumerate(L)]
    json.dump(W, open(o / "words.json", "w"), ensure_ascii=False)
asyncio.run(main())

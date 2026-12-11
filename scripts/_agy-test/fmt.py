import sys, json, datetime
log = open(sys.argv[1], "a", buffering=1)
for line in sys.stdin:
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    try:
        ev = json.loads(line)
    except Exception:
        log.write(f"- `{ts}` {line.rstrip()}\n"); continue
    log.write(f"- `{ts}` **{ev.get('type','?')}** {json.dumps(ev)[:1500]}\n")
